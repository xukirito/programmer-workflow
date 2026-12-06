import fs from 'node:fs'
import path from 'node:path'

const CACHE_VERSION = 1
const READ_BATCH = 1000
const PASS_INTERVAL_MS = 15_000

export function dayKey(timestamp) {
  const date = new Date(timestamp)
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

export function emptyUsage() {
  return { requests: 0, input: 0, output: 0, total: 0 }
}

function addCounters(target, source) {
  for (const key of ['requests', 'input', 'output', 'total']) target[key] += Number(source[key]) || 0
}

function foldEvent(entry, event) {
  if (!event || event.type !== 'assistant/message') return false
  const data = event.data || {}
  const usage = data.usage
  if (!usage || typeof usage !== 'object') return false
  const timestamp = typeof event.time === 'number' ? event.time : Date.now()
  const day = dayKey(timestamp)
  const bucket = entry.days[day] || (entry.days[day] = emptyUsage())
  const input = Number(usage.inputTokens) || 0
  const output = Number(usage.outputTokens) || 0
  const reported = Number(usage.totalTokens) || 0
  bucket.requests += 1
  bucket.input += input
  bucket.output += output
  bucket.total += reported > 0 ? reported : input + output
  return true
}

export function foldEvents(entry, events, inherited) {
  let count = 0
  for (const event of events || []) {
    if (typeof event.seq === 'number' && event.seq < inherited) continue
    if (foldEvent(entry, event)) count += 1
  }
  return count
}

function errorMessage(error) {
  return error instanceof Error ? error.message : String(error || 'unknown-error')
}

function yieldToLoop() {
  return new Promise((resolve) => setTimeout(resolve, 0))
}

export class UsageAggregator {
  constructor(ctx, cacheFile) {
    this.ctx = ctx
    this.cacheFile = cacheFile
    this.loaded = false
    this.sessions = new Map()
    this.scan = { running: false, done: 0, total: 0, error: '', startedAt: 0, finishedAt: 0 }
    this.lastPassAt = 0
    this.pass = null
    this.save = null
  }

  persistence() {
    try { return this.ctx.get('sessionPersistence') } catch { return undefined }
  }

  async loadCache() {
    if (this.loaded) return
    this.loaded = true
    try {
      const raw = JSON.parse(await fs.promises.readFile(this.cacheFile, 'utf8'))
      if (!raw || raw.version !== CACHE_VERSION || typeof raw.sessions !== 'object') return
      for (const [id, entry] of Object.entries(raw.sessions)) {
        if (!entry || typeof entry !== 'object') continue
        this.sessions.set(id, {
          count: Number(entry.count) || 0,
          inherited: Number(entry.inherited) || 0,
          days: entry.days && typeof entry.days === 'object' ? entry.days : {},
        })
      }
    } catch {}
  }

  async saveCache() {
    if (this.save) return this.save
    this.save = (async () => {
      const sessions = {}
      for (const [id, entry] of this.sessions) {
        sessions[id] = { count: entry.count, inherited: entry.inherited, days: entry.days }
      }
      try {
        await fs.promises.mkdir(path.dirname(this.cacheFile), { recursive: true })
        const temporary = `${this.cacheFile}.${process.pid}.tmp`
        await fs.promises.writeFile(temporary, JSON.stringify({ version: CACHE_VERSION, updatedAt: Date.now(), sessions }), 'utf8')
        await fs.promises.rename(temporary, this.cacheFile)
      } catch {}
    })().finally(() => { this.save = null })
    return this.save
  }

  resetEntry(entry) {
    entry.count = 0
    entry.days = {}
  }

  async foldSession(record) {
    const service = this.persistence()
    const id = record && record.header && record.header.id
    if (!service || !id) return
    const expected = typeof record.eventCount === 'number' ? record.eventCount : undefined
    let entry = this.sessions.get(id)
    if (!entry) {
      entry = { count: 0, inherited: 0, days: {} }
      this.sessions.set(id, entry)
    }
    if (expected !== undefined && entry.count > expected) this.resetEntry(entry)
    if (expected !== undefined && entry.count === expected) return
    const handle = await service.open(id, 'read')
    try {
      const inherited = typeof handle.inheritedEventCount === 'number' ? handle.inheritedEventCount : 0
      if (entry.count > 0 && inherited !== entry.inherited) this.resetEntry(entry)
      entry.inherited = inherited
      let offset = entry.count
      for (;;) {
        const result = await handle.read(offset, READ_BATCH)
        const events = result && Array.isArray(result.events) ? result.events : []
        if (!events.length) break
        foldEvents(entry, events, inherited)
        offset += events.length
        entry.count = offset
        if (events.length < READ_BATCH) break
        await yieldToLoop()
      }
    } finally {
      try { await handle.close() } catch {}
    }
  }

  async runPass() {
    if (this.scan.running) return
    this.scan = { running: true, done: 0, total: 0, error: '', startedAt: Date.now(), finishedAt: 0 }
    try {
      await this.loadCache()
      const service = this.persistence()
      if (!service || typeof service.list !== 'function') {
        this.scan.error = 'session-persistence-unavailable'
        return
      }
      const records = await service.list()
      this.scan.total = records.length
      const seen = new Set()
      for (const record of records) {
        const id = record && record.header && record.header.id
        if (!id) continue
        seen.add(id)
        try { await this.foldSession(record) } catch (error) { this.scan.error = errorMessage(error) }
        this.scan.done += 1
        if (this.scan.done % 25 === 0) await this.saveCache()
        await yieldToLoop()
      }
      for (const id of [...this.sessions.keys()]) if (!seen.has(id)) this.sessions.delete(id)
      await this.saveCache()
    } catch (error) {
      this.scan.error = errorMessage(error)
    } finally {
      this.scan.finishedAt = Date.now()
      this.scan.running = false
      this.lastPassAt = Date.now()
    }
  }

  ensurePass() {
    if (this.pass) return this.pass
    if (this.scan.running) return Promise.resolve()
    if (this.lastPassAt && Date.now() - this.lastPassAt < PASS_INTERVAL_MS) return Promise.resolve()
    this.pass = this.runPass().finally(() => { this.pass = null })
    return this.pass
  }

  snapshot() {
    this.ensurePass().catch(() => {})
    const today = dayKey(Date.now())
    const weekDays = new Set(Array.from({ length: 7 }, (_, index) => dayKey(Date.now() - index * 86_400_000)))
    const buckets = { today: emptyUsage(), last7: emptyUsage(), total: emptyUsage() }
    for (const entry of this.sessions.values()) {
      for (const [day, usage] of Object.entries(entry.days)) {
        addCounters(buckets.total, usage)
        if (day === today) addCounters(buckets.today, usage)
        if (weekDays.has(day)) addCounters(buckets.last7, usage)
      }
    }
    return {
      available: this.scan.error !== 'session-persistence-unavailable',
      partial: Boolean(this.scan.error && this.scan.error !== 'session-persistence-unavailable'),
      buckets,
      scan: { ...this.scan },
      at: new Date().toISOString(),
      source: 'session-usage',
    }
  }
}
