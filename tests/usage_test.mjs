import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { UsageAggregator, emptyUsage, foldEvents } from '../dsh-plugin/usage.js'

const now = Date.now()
const entry = { days: {} }
foldEvents(entry, [
  { seq: 0, type: 'assistant/message', time: now, data: { usage: { inputTokens: 99, outputTokens: 99 } } },
  { seq: 1, type: 'assistant/message', time: now, data: { usage: { inputTokens: 100, outputTokens: 50, totalTokens: 150 } } },
  { seq: 2, type: 'user/message', time: now, data: { text: 'not counted' } },
], 1)
assert.deepEqual(Object.values(entry.days)[0], { requests: 1, input: 100, output: 50, total: 150 })
assert.deepEqual(emptyUsage(), { requests: 0, input: 0, output: 0, total: 0 })

const cacheFile = path.resolve('.tmp-tests', `usage-${process.pid}.json`)
fs.rmSync(cacheFile, { force: true })
const events = [
  { seq: 1, type: 'assistant/message', time: now, data: { usage: { inputTokens: 100, outputTokens: 50 }, text: 'secret prompt must not persist' } },
  { seq: 2, type: 'assistant/message', time: now, data: { usage: { inputTokens: 200, outputTokens: 100, totalTokens: 300 } } },
]
const offsets = []
const service = {
  async list() { return [{ header: { id: 'session-a' }, eventCount: events.length }] },
  async open(id, mode) {
    assert.equal(id, 'session-a')
    assert.equal(mode, 'read')
    return {
      inheritedEventCount: 0,
      async read(offset) {
        offsets.push(offset)
        return { events: events.slice(offset, offset + 1000) }
      },
      async close() {},
    }
  },
}
const ctx = { get(name) { return name === 'sessionPersistence' ? service : undefined } }
const first = new UsageAggregator(ctx, cacheFile)
await first.runPass()
const firstSnapshot = first.snapshot()
assert.equal(firstSnapshot.buckets.today.total, 450)
assert.equal(firstSnapshot.buckets.today.requests, 2)
assert.equal(firstSnapshot.partial, false)
assert.ok(fs.existsSync(cacheFile))
const cached = fs.readFileSync(cacheFile, 'utf8')
assert.ok(!cached.includes('secret prompt'))
assert.ok(!cached.includes('inputTokens'))

events.push({ seq: 3, type: 'assistant/message', time: now, data: { usage: { inputTokens: 50, outputTokens: 50, totalTokens: 100 } } })
const second = new UsageAggregator(ctx, cacheFile)
await second.runPass()
assert.equal(second.snapshot().buckets.today.total, 550)
assert.ok(offsets.includes(2), 'a warm cache reads only the new tail')

const brokenService = {
  async list() { return [{ header: { id: 'broken' }, eventCount: 1 }] },
  async open() { throw new Error('damaged log') },
}
const partial = new UsageAggregator({ get() { return brokenService } }, path.resolve('.tmp-tests', `usage-partial-${process.pid}.json`))
await partial.runPass()
assert.equal(partial.snapshot().partial, true)
assert.equal(partial.snapshot().scan.error, 'damaged log')

fs.rmSync(cacheFile, { force: true })
fs.rmSync(path.resolve('.tmp-tests', `usage-partial-${process.pid}.json`), { force: true })
console.log('usage aggregation tests ok')
