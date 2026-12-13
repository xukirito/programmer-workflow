import fs from 'node:fs'
import path from 'node:path'
import { spawnSync } from 'node:child_process'
import assert from 'node:assert/strict'
import { pathToFileURL } from 'node:url'

// ------------------------------------------------------------------ sandbox
const root = path.resolve('.tmp-tests')
fs.mkdirSync(root, { recursive: true })
const base = fs.mkdtempSync(path.join(root, 'pwf-host-'))
const dshHome = path.join(base, 'dsh')
const kimiHome = path.join(base, 'kimi')
const codebuddyHome = path.join(base, 'codebuddy')
process.env.DSH_HOME = dshHome
process.env.KIMI_HOME = kimiHome
process.env.CODEBUDDY_HOME = codebuddyHome
// Keep legacy discovery inside the sandbox: never read the developer's real home.
process.env.PROGRAMMER_WORKFLOW_LEGACY_HOME = path.join(base, 'legacy-home')
// "System drive" defaults to the volume the temp sandbox sits on, so a normal
// temp path is NOT considered relocated; tests that need a moved landing set a
// different drive explicitly.
const baseDrive = path.parse(base).root.replace(/[\\/]+$/, '').toUpperCase()
process.env.PROGRAMMER_WORKFLOW_SYSTEM_DRIVE = baseDrive
for (const name of [
  'PROGRAMMER_WORKFLOW_GLOBAL', 'PROGRAMMER_WORKFLOW_HOME', 'PROGRAMMER_WORKFLOW_CLI',
  'KIMI_MIGRATION_TOOLS', 'PROGRAMMER_WORKFLOW_DSH_TOOLS', 'DSH_MIGRATION_TOOLS',
]) {
  delete process.env[name]
}

const handlers = {}
const eventHandlers = {}
const child = {
  effect(fn) { fn() },
  webServer: { register(entry) { handlers[entry.path] = entry.handler } },
}
const ctx = {
  inject(_names, fn) { fn(child) },
  on(name, fn) { eventHandlers[name] = fn },
  get() { return undefined },
}
const mod = await import(pathToFileURL(path.resolve('dsh-plugin/index.js')).href)
mod.apply(ctx)
assert.ok(handlers['/programmer-workflow/config'])
assert.ok(handlers['/programmer-workflow/status'])
assert.ok(handlers['/programmer-workflow/migration/prepare'])
assert.ok(handlers['/programmer-workflow/model-guide'])
assert.ok(handlers['/model-guide'])
assert.ok(handlers['/model-guide.css'])
assert.ok(handlers['/model-guide.js'])

function makeReq(method, url, body) {
  return {
    method,
    url,
    async *[Symbol.asyncIterator]() {
      if (body !== undefined) yield Buffer.from(JSON.stringify(body))
    },
  }
}
function makeRes() {
  return {
    statusCode: 0,
    body: '',
    writeHead(code) { this.statusCode = code },
    end(value) { this.body = String(value) },
  }
}
async function call(pathname, method, url, body) {
  const res = makeRes()
  await handlers[pathname](makeReq(method, url, body), res)
  return { status: res.statusCode, data: JSON.parse(res.body) }
}
async function callText(pathname, method, url) {
  const res = makeRes()
  await handlers[pathname](makeReq(method, url), res)
  return { status: res.statusCode, text: res.body }
}
const guideResponse = await callText('/programmer-workflow/model-guide', 'GET', '/programmer-workflow/model-guide?host=dsh')
assert.equal(guideResponse.status, 200)
assert.match(guideResponse.text, /deepseek-official/)
assert.match(guideResponse.text, /deepseek-flash/)
assert.match(guideResponse.text, /kimi-code\/k3\.1-pro/)
const aliasGuideResponse = await callText('/model-guide', 'GET', '/model-guide?host=dsh')
assert.equal(aliasGuideResponse.status, 200)
assert.match(aliasGuideResponse.text, /deepseek-account/)
const guideCss = await callText('/model-guide.css', 'GET', '/model-guide.css')
assert.equal(guideCss.status, 200)
const guideJs = await callText('/model-guide.js', 'GET', '/model-guide.js')
assert.equal(guideJs.status, 200)

function writeJson(file, value) {
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, JSON.stringify(value, null, 2))
}
function controlDir(home) {
  return path.join(home, '.programmer-workflow-migration')
}
function makeJunction(source, target) {
  fs.mkdirSync(target, { recursive: true })
  fs.mkdirSync(path.dirname(source), { recursive: true })
  if (fs.existsSync(source)) fs.rmSync(source, { recursive: true, force: true })
  fs.symlinkSync(target, source, 'junction')
}
function writeCompletedStage1(home, host, target, targetRoot) {
  writeJson(path.join(controlDir(home), 'plugin-state.json'), {
    host,
    status: 'completed',
    source: path.join(home, 'programmer-workflow'),
    target,
    targetRoot,
    verifiedAt: new Date().toISOString(),
    backup: path.join(controlDir(home), 'backups', 'x', 'plugin'),
    inventory: { counts: { active: 0, proposed: 0, rejected: 0, total: 0 }, ids: [] },
  })
}
const ROLE_NAMES = ['lead', 'code', 'docs', 'reviewer', 'escalation']
function rolesWith(current, name, route) {
  const roles = { ...(current.agentOrchestrationRoles || {}) }
  for (const role of ROLE_NAMES) {
    roles[role] = { provider: '', model: '', effort: '', skill: '', ...(roles[role] || {}) }
  }
  roles[name] = { ...roles[name], ...route }
  return roles
}

// ------------------------------------------------------- strict host handling
const beforeDsh = await call('/programmer-workflow/config', 'GET', '/programmer-workflow/config?host=dsh')
for (const bad of ['not-a-host', 'kimi-typo', 'deepseek-x']) {
  const response = await call('/programmer-workflow/config', 'POST', `/programmer-workflow/config?host=${bad}`, { workflowMode: 'plan' })
  assert.equal(response.status, 400, `unknown host ${bad} must fail`)
  assert.match(response.data.error, /unknown host/)
  const statusResponse = await call('/programmer-workflow/status', 'GET', `/programmer-workflow/status?host=${bad}`)
  assert.equal(statusResponse.status, 400)
}
const afterDsh = await call('/programmer-workflow/config', 'GET', '/programmer-workflow/config?host=dsh')
assert.deepEqual(afterDsh.data.config, beforeDsh.data.config, 'a misspelled host must never write DSH data')

// -------------------------------------------------------------- config rules
const badMode = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=kimi', { host: 'kimi', workflowMode: 'bogus' })
assert.equal(badMode.status, 400)
assert.match(badMode.data.error, /workflowMode/)

const good = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=kimi', { host: 'kimi', workflowMode: 'full-authority', planFormat: 'html' })
assert.equal(good.status, 200)
assert.equal(good.data.config.workflowMode, 'full-authority')
assert.equal(good.data.config.planFormat, 'html')
assert.ok(good.data.status.paths.config.includes('kimi'))
assert.deepEqual(Object.keys(good.data.config.agentOrchestrationRoles).sort(), ['complex', 'lead', 'routine'])
assert.equal(good.data.config.agentOrchestrationSkills.reviewer, 'programmer-reviewer')

// ------------------------------------------- integer ranges (same as Python)
const tooManyWorkers = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh', agentOrchestrationMaxWorkers: 99,
})
assert.equal(tooManyWorkers.status, 400, 'out-of-range integers must be a field error, not a silent clamp')
assert.match(tooManyWorkers.data.error, /agentOrchestrationMaxWorkers/)
assert.match(tooManyWorkers.data.error, /1–8/, 'the error must carry the allowed range')
const unchangedWorkers = await call('/programmer-workflow/config', 'GET', '/programmer-workflow/config?host=dsh')
assert.notEqual(unchangedWorkers.data.config.agentOrchestrationMaxWorkers, 99)
for (const value of [1, 8]) {
  const saved = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
    host: 'dsh', agentOrchestrationMaxWorkers: value,
  })
  assert.equal(saved.status, 200, JSON.stringify(saved.data))
  assert.equal(saved.data.config.agentOrchestrationMaxWorkers, value)
}
const zeroRework = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh', agentOrchestrationMaxReworkRounds: 0,
})
assert.equal(zeroRework.status, 200)
assert.equal(zeroRework.data.config.agentOrchestrationMaxReworkRounds, 0)
const tooMuchRework = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh', agentOrchestrationMaxReworkRounds: 99,
})
assert.equal(tooMuchRework.status, 400)
assert.match(tooMuchRework.data.error, /agentOrchestrationMaxReworkRounds/)
assert.match(tooMuchRework.data.error, /0–3/)
const maxRework = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh', agentOrchestrationMaxReworkRounds: 3,
})
assert.equal(maxRework.status, 200)

// ------------------------------------------------ Legacy Lead fields are inert
const dshBeforeLead = await call('/programmer-workflow/config', 'GET', '/programmer-workflow/config?host=dsh')
const unpairedLead = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh',
  agentOrchestrationRoles: rolesWith(dshBeforeLead.data.config, 'lead', { provider: '', model: 'lead-model' }),
})
assert.equal(unpairedLead.status, 200, 'legacy Lead pairing never blocks an unrelated settings save')
const pairedLead = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh',
  agentOrchestrationRoles: rolesWith(dshBeforeLead.data.config, 'lead', { provider: 'pref-provider', model: 'lead-model' }),
})
assert.equal(pairedLead.status, 200, JSON.stringify(pairedLead.data))
assert.equal(pairedLead.data.config.agentOrchestrationRoles.lead.provider, 'pref-provider')
const kimiBeforeLead = await call('/programmer-workflow/config', 'GET', '/programmer-workflow/config?host=kimi')
const kimiLeadAlias = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=kimi', {
  host: 'kimi',
  agentOrchestrationRoles: rolesWith(kimiBeforeLead.data.config, 'lead', { provider: '', model: 'kimi-alias' }),
})
assert.equal(kimiLeadAlias.status, 200, 'Kimi Lead uses a secondary_model alias, not a provider')
assert.equal(kimiLeadAlias.data.config.agentOrchestrationRoles.lead.model, 'kimi-alias')
await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh',
  agentOrchestrationRoles: rolesWith(pairedLead.data.config, 'lead', { provider: '', model: '' }),
})

// ------------------------------------------------- reset only affects one host
const dshSaved = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh', workflowMode: 'full-authority', migrationActionEnabled: true,
})
assert.equal(dshSaved.status, 200)
assert.equal(dshSaved.data.config.workflowMode, 'full-authority')
const resetKimi = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=kimi', { host: 'kimi', reset: true })
assert.equal(resetKimi.status, 200)
assert.equal(resetKimi.data.config.workflowMode, 'plan', 'reset restores the defaults for the selected host')
assert.equal(resetKimi.data.config.planFormat, 'md')
const dshAfterReset = await call('/programmer-workflow/config', 'GET', '/programmer-workflow/config?host=dsh')
assert.equal(dshAfterReset.data.config.workflowMode, 'full-authority', 'reset must not touch another host')
assert.ok(fs.existsSync(path.join(kimiHome, 'programmer-workflow', 'memory')), 'reset must not delete memory data')

// --------------------------------------------------- per-host CLI capability
const codebuddyStatus = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=codebuddy')
assert.equal(codebuddyStatus.status, 200)
assert.equal(codebuddyStatus.data.pluginMigration.supported, true)
assert.equal(codebuddyStatus.data.pluginMigration.ready, false, 'CodeBuddy without a CLI is not ready')
assert.match(codebuddyStatus.data.pluginMigration.unavailableReason, /companion\.py|PROGRAMMER_WORKFLOW_CLI/i)
const blockedPrepare = await call('/programmer-workflow/plugin-migration/prepare', 'POST', '/programmer-workflow/plugin-migration/prepare', {
  host: 'codebuddy', targetRoot: path.join(base, 'codebuddy-target'),
})
assert.equal(blockedPrepare.status, 400)
assert.match(blockedPrepare.data.error, /CLI|companion\.py/i)

// Preparing becomes possible once the host really has a CLI.
writeJson(path.join(codebuddyHome, 'skills', 'programmer-workflow', 'scripts', 'companion.py'), { stub: true })
const readyCodebuddy = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=codebuddy')
assert.equal(readyCodebuddy.data.pluginMigration.ready, true)
assert.ok(readyCodebuddy.data.pluginMigration.cliPath.includes('companion.py'))

// ------------------------------- cross-host DSH memory is never importable
// A custom DSH_HOME (not ~/.dsh) must still be guarded.
const dshPrivateMemory = path.join(dshHome, 'private-dsh-memory')
writeJson(path.join(dshPrivateMemory, 'memory.json'), {
  schema: 1, scope: 'user', entries: [{ id: 'dsh-only', status: 'active', kind: 'habit', text: 'dsh' }],
})
const foreignImport = await call('/programmer-workflow/plugin-migration/legacy-import', 'POST',
  '/programmer-workflow/plugin-migration/legacy-import', { host: 'kimi', source: dshPrivateMemory })
assert.equal(foreignImport.status, 400, JSON.stringify(foreignImport.data))
assert.match(foreignImport.data.error, /禁止跨宿主导入 DSH/)
assert.equal(
  fs.existsSync(path.join(kimiHome, 'programmer-workflow', 'memory', 'memory.json')), false,
  'a rejected cross-host import must not write target memory',
)
assert.equal(
  fs.existsSync(path.join(kimiHome, 'programmer-workflow', 'legacy-import.json')), false,
  'a rejected cross-host import must not leave an import marker',
)
const legacyDshMemory = path.join(base, 'legacy-home', '.dsh', 'programmer-workflow')
writeJson(path.join(legacyDshMemory, 'memory.json'), { schema: 1, scope: 'user', entries: [] })
const foreignLegacyImport = await call('/programmer-workflow/plugin-migration/legacy-import', 'POST',
  '/programmer-workflow/plugin-migration/legacy-import', { host: 'kimi', source: legacyDshMemory })
assert.equal(foreignLegacyImport.status, 400)
assert.match(foreignLegacyImport.data.error, /禁止跨宿主导入 DSH/)
const kimiLegacyState = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=kimi')
const kimiLegacy = kimiLegacyState.data.pluginData.legacy
assert.equal(kimiLegacy.hasMemory, false)
assert.ok(
  kimiLegacy.candidates.every((candidate) => !candidate.toLowerCase().includes(`${path.sep}.dsh`)),
  'the Kimi settings page must not offer a DSH memory source',
)
// DSH's own legal legacy migration is not affected by the cross-host guard.
const ownDshHome = path.join(base, 'dsh-own-home')
const savedDshHome = process.env.DSH_HOME
process.env.DSH_HOME = ownDshHome
const ownLegacySource = path.join(ownDshHome, 'legacy-shared')
writeJson(path.join(ownLegacySource, 'memory.json'), {
  schema: 1, scope: 'user', entries: [{ id: 'own-legacy', status: 'active', kind: 'habit', text: 'own' }],
})
const ownImport = await call('/programmer-workflow/plugin-migration/legacy-import', 'POST',
  '/programmer-workflow/plugin-migration/legacy-import', { host: 'dsh', source: ownLegacySource })
assert.equal(ownImport.status, 200, JSON.stringify(ownImport.data))
assert.ok(fs.existsSync(path.join(ownDshHome, 'programmer-workflow', 'memory', 'memory.json')))
process.env.DSH_HOME = savedDshHome

// ------------------------------------------------------------- stage 1 (DSH)
writeJson(path.join(dshHome, 'skills', 'programmer-workflow', 'scripts', 'companion.py'), { stub: true })
fs.mkdirSync(path.join(dshHome, 'programmer-workflow', 'memory'), { recursive: true })
writeJson(path.join(dshHome, 'programmer-workflow', 'memory', 'memory.json'), {
  schema: 1, scope: 'user', entries: [{ id: 'dsh-active', status: 'active', kind: 'habit', text: 'x' }],
})
const stage1Root = path.join(base, 'stage1-target')
const stage1 = await call('/programmer-workflow/plugin-migration/prepare', 'POST', '/programmer-workflow/plugin-migration/prepare', {
  host: 'dsh', targetRoot: stage1Root,
})
assert.equal(stage1.status, 200, JSON.stringify(stage1.data))
assert.equal(stage1.data.target, path.join(stage1Root, '.dsh', 'programmer-workflow'))
assert.ok(fs.existsSync(stage1.data.launcher))
assert.ok(fs.existsSync(stage1.data.rollbackLauncher))
assert.ok(fs.readFileSync(stage1.data.launcher, 'utf8').includes(`--target-root "${stage1Root}"`))
assert.match(fs.readFileSync(stage1.data.rollbackLauncher, 'utf8'), /migrate-plugin rollback/)

// Prepared is not completed: a generated launcher never means "migrated".
const stagedStatus = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=dsh')
assert.equal(stagedStatus.data.pluginMigration.status, 'prepared')
assert.equal(stagedStatus.data.pluginMigration.prepared, true)
assert.equal(stagedStatus.data.pluginMigration.completed, false, 'a prepared script must not count as completed')

// -------------------------------------------------- verified stage 1 (DSH)
const stage1Target = path.join(stage1Root, '.dsh', 'programmer-workflow')
makeJunction(path.join(dshHome, 'programmer-workflow'), stage1Target)
writeCompletedStage1(dshHome, 'dsh', stage1Target, stage1Root)
const verifiedStatus = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=dsh')
assert.equal(verifiedStatus.data.pluginMigration.completed, true)
assert.equal(verifiedStatus.data.pluginMigration.status, 'completed')
assert.equal(verifiedStatus.data.pluginMigration.stale, false)
assert.equal(verifiedStatus.data.pluginMigration.linkStatus, 'junction')
assert.equal(verifiedStatus.data.pluginMigration.actualTarget, stage1Target)
assert.equal(verifiedStatus.data.pluginMigration.targetChanged, false)

// A state file alone is not enough: removing the link makes it stale, not done.
fs.unlinkSync(path.join(controlDir(dshHome), 'plugin-state.json'))
const externalStatus = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=dsh')
assert.equal(externalStatus.data.pluginMigration.external, true)
assert.equal(externalStatus.data.pluginMigration.completed, false, 'an unrecorded link is not plugin-verified')
writeCompletedStage1(dshHome, 'dsh', stage1Target, stage1Root)

// A real landing on another drive is a completed move even without a record
// (the C: path is only a junction) — the page must stop prompting.
const savedPluginState = fs.readFileSync(path.join(controlDir(dshHome), 'plugin-state.json'), 'utf8')
fs.unlinkSync(path.join(controlDir(dshHome), 'plugin-state.json'))
process.env.PROGRAMMER_WORKFLOW_SYSTEM_DRIVE = 'Q:'
const relocatedStatus = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=dsh')
assert.equal(relocatedStatus.data.pluginMigration.completed, true)
assert.equal(relocatedStatus.data.pluginMigration.completedVia, 'relocated')
assert.equal(relocatedStatus.data.pluginMigration.relocated, true)
assert.equal(relocatedStatus.data.pluginMigration.verified, false, 'relocated is not faked as plugin-verified')
assert.equal(relocatedStatus.data.pluginMigration.status, 'completed')
process.env.PROGRAMMER_WORKFLOW_SYSTEM_DRIVE = baseDrive
fs.writeFileSync(path.join(controlDir(dshHome), 'plugin-state.json'), savedPluginState)

// A different configured target root is reported as "move to a new address".
const movedRoot = path.join(base, 'new-address')
const savedRoot = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh', pluginMigrationTargetRoot: movedRoot,
})
assert.equal(savedRoot.status, 200, JSON.stringify(savedRoot.data))
const changedStatus = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=dsh')
assert.equal(changedStatus.data.pluginMigration.targetChanged, true)
assert.equal(changedStatus.data.pluginMigration.desiredTarget, path.join(movedRoot, '.dsh', 'programmer-workflow'))
await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh', pluginMigrationTargetRoot: stage1Root,
})

// ----------------------------------------------------- stage 2 success (DSH)
// Both stages must share one target root: the plugin data lives inside the
// editor data dir, and cross-root rebuilding is deliberately unsupported.
const stage2Root = stage1Root
const stage2 = await call('/programmer-workflow/migration/prepare', 'POST', '/programmer-workflow/migration/prepare', {
  host: 'dsh', targetRoot: stage2Root,
})
assert.equal(stage2.status, 200, JSON.stringify(stage2.data))
assert.equal(stage2.data.target, path.join(stage2Root, '.dsh'), 'the reported target is <root>/.dsh')
const launched = fs.readFileSync(stage2.data.launcher, 'utf8')
assert.ok(launched.includes(`set "DSH_MIG_DEST=${stage2Root}"`), 'the launcher must pass the target ROOT')
assert.ok(!launched.includes(`set "DSH_MIG_DEST=${path.join(stage2Root, '.dsh')}"`), 'the data dir must not be double-spliced')
assert.ok(launched.includes(`set "DSH_MIG_SRC=${dshHome}"`), 'the launcher must pass the resolved DSH home')
assert.ok(launched.includes('migrate-dsh-data.bat'))
assert.ok(launched.includes('exit /b 1'), 'a failing adapter must end non-zero')
assert.match(launched, /runtime-completed\.txt/, 'success must be recorded for the status page')
const rolled = fs.readFileSync(stage2.data.rollbackLauncher, 'utf8')
assert.ok(rolled.includes(`set "DSH_MIG_DEST=${stage2Root}"`))
assert.ok(rolled.includes(`set "DSH_MIG_SRC=${dshHome}"`))
assert.ok(rolled.includes('rollback-dsh-data.bat'), 'stage 2 rollback must call the host rollback tool')
const runtimeState = JSON.parse(fs.readFileSync(path.join(controlDir(dshHome), 'runtime-state.json'), 'utf8'))
assert.equal(runtimeState.status, 'prepared')
assert.equal(runtimeState.launcher, stage2.data.launcher)
assert.equal(runtimeState.rollbackLauncher, stage2.data.rollbackLauncher)

const afterStage2 = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=dsh')
assert.equal(afterStage2.data.runtimeMigration.stage2Status, 'prepared')
assert.equal(afterStage2.data.runtimeMigration.stage2Completed, false, 'a generated stage 2 launcher is not completed')
assert.equal(afterStage2.data.runtimeMigration.launcher, stage2.data.launcher)
assert.equal(afterStage2.data.runtimeMigration.rollbackLauncher, stage2.data.rollbackLauncher)

// Cross-root targets are refused (partial nested-junction support, not a full rebuild).
const crossRoot = await call('/programmer-workflow/migration/prepare', 'POST', '/programmer-workflow/migration/prepare', {
  host: 'dsh', targetRoot: path.join(base, 'other-root'),
})
assert.equal(crossRoot.status, 400)
assert.match(crossRoot.data.error, /同一目标根|跨根/)

// `target` (the final dir) is never accepted as a root: only `targetRoot` is.
const targetAlias = await call('/programmer-workflow/migration/prepare', 'POST', '/programmer-workflow/migration/prepare', {
  host: 'dsh', target: path.join(stage2Root, '.dsh'),
})
assert.equal(targetAlias.status, 400, 'a final target must not be reused as a target root')

// ---------------------------------------------------- stage 2 success (Kimi)
const kimiTools = path.join(base, 'kimi-tools')
fs.mkdirSync(kimiTools, { recursive: true })
fs.writeFileSync(path.join(kimiTools, 'migrate-kimi-data.bat'), '@echo off\r\nREM KIMI_MIG_SRC is honored\r\n', 'utf8')
fs.writeFileSync(path.join(kimiTools, 'rollback-kimi-data.bat'), '@echo off\r\nREM KIMI_MIG_SRC is honored\r\n', 'utf8')
const kimiStage2Root = path.join(base, 'kimi-stage2')
const kimiPluginRoot = path.join(kimiHome, 'programmer-workflow')
const kimiPluginTarget = path.join(kimiStage2Root, '.kimi-code', 'programmer-workflow')
// The plugin config lives inside the plugin root, so it moves into the target
// before the link is created (the Host must read it through the junction).
fs.mkdirSync(kimiPluginTarget, { recursive: true })
writeJson(path.join(kimiPluginTarget, 'config.json'), { kimiMigrationTools: kimiTools })
makeJunction(kimiPluginRoot, kimiPluginTarget)
writeCompletedStage1(kimiHome, 'kimi', kimiPluginTarget, kimiStage2Root)
const kimiStage2 = await call('/programmer-workflow/migration/prepare', 'POST', '/programmer-workflow/migration/prepare', {
  host: 'kimi', targetRoot: kimiStage2Root,
})
assert.equal(kimiStage2.status, 200, JSON.stringify(kimiStage2.data))
assert.equal(kimiStage2.data.target, path.join(kimiStage2Root, '.kimi-code'))
const kimiLauncher = fs.readFileSync(kimiStage2.data.launcher, 'utf8')
assert.ok(kimiLauncher.includes(`set "KIMI_MIG_DEST=${kimiStage2Root}"`))
assert.ok(!kimiLauncher.includes(`set "KIMI_MIG_DEST=${path.join(kimiStage2Root, '.kimi-code')}"`))
assert.ok(kimiLauncher.includes(`set "KIMI_MIG_SRC=${kimiHome}"`), 'KIMI_HOME must reach the adapter')
assert.ok(kimiLauncher.includes('migrate-kimi-data.bat'))
assert.ok(fs.readFileSync(kimiStage2.data.rollbackLauncher, 'utf8').includes('rollback-kimi-data.bat'))

// An adapter that ignores KIMI_MIG_SRC cannot follow a custom host home.
fs.writeFileSync(path.join(kimiTools, 'migrate-kimi-data.bat'), '@echo off\r\nREM fixed USERPROFILE path\r\n', 'utf8')
const kimiStatus = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=kimi')
assert.equal(kimiStatus.data.runtimeMigration.adapterReady, false)
assert.match(kimiStatus.data.runtimeMigration.reason, /KIMI_MIG_SRC/)
const refused = await call('/programmer-workflow/migration/prepare', 'POST', '/programmer-workflow/migration/prepare', {
  host: 'kimi', targetRoot: kimiStage2Root,
})
assert.equal(refused.status, 400)
assert.match(refused.data.error, /KIMI_MIG_SRC|KIMI_HOME/)

// A rollback that calls a missing label exits 0 without rolling back.
fs.writeFileSync(path.join(kimiTools, 'migrate-kimi-data.bat'), '@echo off\r\nREM KIMI_MIG_SRC is honored\r\n', 'utf8')
fs.writeFileSync(path.join(kimiTools, 'rollback-kimi-data.bat'), '@echo off\r\ncall :RollbackOne\r\nexit /b 0\r\n', 'utf8')
const brokenRollback = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=kimi')
assert.equal(brokenRollback.data.runtimeMigration.adapterReady, false)
assert.match(brokenRollback.data.runtimeMigration.reason, /RollbackOne/)
fs.writeFileSync(path.join(kimiTools, 'rollback-kimi-data.bat'), '@echo off\r\nREM KIMI_MIG_SRC is honored\r\n', 'utf8')

// ------------------------------------- verified vs stale stage 2 (fresh homes)
const previousDshHome = process.env.DSH_HOME
const runtimeRoot = path.join(base, 'dsh-runtime-root')
const runtimeTarget = path.join(runtimeRoot, '.dsh')
const completedHome = path.join(base, 'dsh-completed-home')
fs.mkdirSync(runtimeTarget, { recursive: true })
fs.symlinkSync(runtimeTarget, completedHome, 'junction')
process.env.DSH_HOME = completedHome
// After stage 2 wraps the host home, the plugin path is a plain directory
// inside the target; the home junction is what proves the move.
const completedPluginTarget = path.join(runtimeTarget, 'programmer-workflow')
fs.mkdirSync(completedPluginTarget, { recursive: true })
writeCompletedStage1(runtimeTarget, 'dsh', completedPluginTarget, runtimeRoot)
writeJson(path.join(runtimeTarget, '.programmer-workflow-migration', 'runtime-state.json'), {
  host: 'dsh', status: 'prepared', target: runtimeTarget, targetRoot: runtimeRoot, adapter: 'dsh',
})
fs.writeFileSync(path.join(runtimeTarget, '.programmer-workflow-migration', 'runtime-completed.txt'), 'completed', 'utf8')
const completedStage2 = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=dsh')
assert.equal(completedStage2.data.pluginMigration.completed, true, 'the home junction proves the plugin move after stage 2')
assert.equal(completedStage2.data.runtimeMigration.stage2Completed, true)
assert.equal(completedStage2.data.runtimeMigration.stage2Status, 'completed')
assert.equal(completedStage2.data.runtimeMigration.actualLocation, runtimeTarget)
assert.equal(completedStage2.data.runtimeMigration.verified, true)

// Stage 2 moved with the sample scripts leaves no marker; a real landing on
// another drive still counts as completed.
fs.unlinkSync(path.join(runtimeTarget, '.programmer-workflow-migration', 'runtime-completed.txt'))
fs.unlinkSync(path.join(runtimeTarget, '.programmer-workflow-migration', 'runtime-state.json'))
process.env.PROGRAMMER_WORKFLOW_SYSTEM_DRIVE = 'Q:'
const relocatedStage2 = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=dsh')
assert.equal(relocatedStage2.data.runtimeMigration.stage2Completed, true)
assert.equal(relocatedStage2.data.runtimeMigration.stage2CompletedVia, 'relocated')
assert.equal(relocatedStage2.data.runtimeMigration.stage2Relocated, true)
assert.equal(relocatedStage2.data.runtimeMigration.stage2Verified, false)
assert.equal(relocatedStage2.data.runtimeMigration.actualLocation, runtimeTarget)
process.env.PROGRAMMER_WORKFLOW_SYSTEM_DRIVE = baseDrive
writeJson(path.join(runtimeTarget, '.programmer-workflow-migration', 'runtime-state.json'), {
  host: 'dsh', status: 'prepared', target: runtimeTarget, targetRoot: runtimeRoot, adapter: 'dsh',
})
fs.writeFileSync(path.join(runtimeTarget, '.programmer-workflow-migration', 'runtime-completed.txt'), 'completed', 'utf8')

// Moving to a "new address" must actually be a different address.
const sameLocation = await call('/programmer-workflow/migration/prepare', 'POST', '/programmer-workflow/migration/prepare', {
  host: 'dsh', targetRoot: runtimeRoot,
})
assert.equal(sameLocation.status, 400, 'stage 2 must refuse the current location as a new address')
assert.match(sameLocation.data.error, /相同|无需/)

// A completion marker without a matching link is stale, never "completed".
const staleHome = path.join(base, 'dsh-stale-home')
const staleRoot = path.join(base, 'dsh-stale-root')
const stalePluginTarget = path.join(staleRoot, '.dsh', 'programmer-workflow')
fs.mkdirSync(stalePluginTarget, { recursive: true })
fs.mkdirSync(staleHome, { recursive: true })
makeJunction(path.join(staleHome, 'programmer-workflow'), stalePluginTarget)
writeCompletedStage1(staleHome, 'dsh', stalePluginTarget, staleRoot)
writeJson(path.join(controlDir(staleHome), 'runtime-state.json'), {
  host: 'dsh', status: 'prepared', target: path.join(staleRoot, '.dsh'), targetRoot: staleRoot, adapter: 'dsh',
})
fs.writeFileSync(path.join(controlDir(staleHome), 'runtime-completed.txt'), 'completed', 'utf8')
process.env.DSH_HOME = staleHome
const staleStage2 = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=dsh')
assert.equal(staleStage2.data.runtimeMigration.stage2Completed, false)
assert.equal(staleStage2.data.runtimeMigration.stage2Status, 'stale')
process.env.DSH_HOME = previousDshHome

// -------------------------------------------------- per-host path isolation
const status = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=codebuddy')
assert.equal(status.data.runtimeMigration.supported, false)
assert.ok(status.data.pluginData.globalRoot.includes('codebuddy'))
const dshStatus = await call('/programmer-workflow/status', 'GET', '/programmer-workflow/status?host=dsh')
assert.notEqual(status.data.pluginData.globalRoot, dshStatus.data.pluginData.globalRoot)

// ------------------------- real subprocess capability (spawn EPERM in some sandboxes)
function probeSubprocessSpawn() {
  if (process.env.WC_FORCE_NO_SPAWN === '1') {
    return { ok: false, reason: 'simulated spawn EPERM (WC_FORCE_NO_SPAWN=1)' }
  }
  try {
    const probe = spawnSync(process.execPath, ['-e', 'process.exit(0)'], {
      stdio: ['ignore', 'pipe', 'pipe'],
      timeout: 5000,
      windowsHide: true,
    })
    if (probe.error) {
      return { ok: false, reason: `subprocess spawn unavailable in this sandbox (${probe.error.code || probe.error.message})` }
    }
    if (probe.status !== 0) return { ok: false, reason: `node subprocess probe exited ${probe.status}` }
    return { ok: true, reason: '' }
  } catch (error) {
    return { ok: false, reason: `subprocess spawn unavailable in this sandbox (${error.code || error.message})` }
  }
}
const spawnCapability = probeSubprocessSpawn()
const skippedChecks = []
function skipCheck(name, reason) {
  skippedChecks.push(name)
  console.log(`SKIP: ${name} — ${reason}`)
}

// ------------------------------------------------------ native prompt coach
assert.equal(typeof eventHandlers['agent/pre-step'], 'function')
assert.equal(typeof mod.promptCoachPreStep, 'function', 'the coach decision must be injectable for sandboxed tests')
const originalMessage = {
  id: 'original', role: 'user', source: { kind: 'user' },
  content: [{ type: 'text', text: '请优化一下。'.repeat(100) }],
}
const mainAgent = { session: { header: { origin: 'user', delegationDepth: 0 } } }
const childAgent = { session: { header: { origin: 'subagent', delegationDepth: 1 } } }
let nextCalls = 0
const nextStep = async () => {
  nextCalls += 1
  return { kind: 'enter', messages: [originalMessage] }
}
let decision = await eventHandlers['agent/pre-step']({ agent: mainAgent, messages: [originalMessage], signal: new AbortController().signal }, nextStep)
assert.equal(decision.messages.length, 1, 'disabled coach stays transparent')
assert.equal(nextCalls, 1)
const enableCoach = await call('/programmer-workflow/config', 'POST', '/programmer-workflow/config?host=dsh', {
  host: 'dsh', promptCoachEnabled: true, promptCoachCharThreshold: 100,
})
assert.equal(enableCoach.status, 200, JSON.stringify(enableCoach.data))

// Decision coverage uses an injected runner: no child process, so it also runs
// where the sandbox forbids piped stdio. The real spawn is covered below when
// the capability probe succeeds.
const stubCalls = []
async function stubRunner(cli, args, timeoutMs, input, cwd) {
  stubCalls.push({ cli, args, timeoutMs, input, cwd })
  return {
    code: 0,
    stdout: JSON.stringify({ triggered: true, additional_context: 'PROMPT COACH\n- 补充目标' }),
    stderr: '',
  }
}
nextCalls = 0
decision = await mod.promptCoachPreStep(
  ctx, { agent: mainAgent, messages: [originalMessage], signal: new AbortController().signal }, nextStep, stubRunner,
)
assert.equal(decision.kind, 'enter')
assert.equal(decision.messages.length, 2)
assert.equal(decision.messages[1].source.kind, 'programmer-workflow-prompt-coach')
assert.match(decision.messages[1].content[0].text, /PROMPT COACH/)
assert.equal(nextCalls, 1, 'each pre-step delegates exactly once')
assert.equal(stubCalls.length, 1, 'the injected runner replaces the real subprocess')
assert.ok(stubCalls[0].args.includes('prompt-coach'))
assert.ok(stubCalls[0].args.includes('--host'))
assert.ok(stubCalls[0].args.includes('dsh'))
assert.equal(JSON.parse(stubCalls[0].input).prompt, originalMessage.content[0].text)
assert.equal(stubCalls[0].timeoutMs, 8000)

const shortMessage = { ...originalMessage, content: [{ type: 'text', text: 'short' }] }
nextCalls = 0
decision = await mod.promptCoachPreStep(
  ctx, { agent: mainAgent, messages: [shortMessage], signal: new AbortController().signal }, nextStep, stubRunner,
)
assert.equal(decision.messages.length, 1)
assert.equal(nextCalls, 1)
assert.equal(stubCalls.length, 1, 'a short prompt must not spawn the checker')
const historicalRemember = { ...originalMessage, id: 'history', content: [{ type: 'text', text: '记住：以后都使用现有测试' }] }
nextCalls = 0
decision = await mod.promptCoachPreStep(
  ctx, { agent: mainAgent, messages: [originalMessage, historicalRemember, shortMessage], signal: new AbortController().signal }, nextStep, stubRunner,
)
assert.equal(decision.messages.length, 1, 'historical long prompts and remember requests inject nothing into the current prompt')
assert.equal(nextCalls, 1)
assert.equal(stubCalls.length, 1, 'only the latest user message is inspected')
nextCalls = 0
decision = await mod.promptCoachPreStep(
  ctx, { agent: childAgent, messages: [originalMessage], signal: new AbortController().signal }, nextStep, stubRunner,
)
assert.equal(decision.messages.length, 1, 'subagent prompts never receive user prompt coaching')
assert.equal(nextCalls, 1, 'subagent skip delegates once without spawning Python')
assert.equal(stubCalls.length, 1)
const bypassMessage = { ...originalMessage, content: [{ type: 'text', text: originalMessage.content[0].text + '\n按原文继续' }] }
nextCalls = 0
decision = await mod.promptCoachPreStep(
  ctx, { agent: mainAgent, messages: [bypassMessage], signal: new AbortController().signal }, nextStep, stubRunner,
)
assert.equal(decision.messages.length, 1, '按原文继续 bypasses the coach')
assert.equal(stubCalls.length, 1)
nextCalls = 0
decision = await mod.promptCoachPreStep(
  ctx, { agent: mainAgent, messages: [originalMessage], signal: new AbortController().signal }, nextStep,
  async () => ({ code: 1, stdout: '', stderr: 'runner failed' }),
)
assert.equal(decision.messages.length, 1, 'a failing runner stays fail-open')
assert.equal(nextCalls, 1)

if (spawnCapability.ok) {
  // Real end-to-end: the registered handler spawns Python and decodes UTF-8.
  nextCalls = 0
  decision = await eventHandlers['agent/pre-step'](
    { agent: mainAgent, messages: [originalMessage], signal: new AbortController().signal }, nextStep,
  )
  assert.equal(decision.kind, 'enter')
  assert.equal(decision.messages.length, 2, 'the real prompt-coach injection adds one notice')
  assert.equal(decision.messages[1].source.kind, 'programmer-workflow-prompt-coach')
  assert.match(decision.messages[1].content[0].text, /PROMPT COACH/)
  assert.equal(nextCalls, 1)

  // UTF-8 output must be decoded as a stream, not as independent chunks: the
  // first write deliberately ends in the middle of a Chinese character.
  const encodingProbe = path.join(base, 'utf8-probe.py')
  fs.writeFileSync(encodingProbe, [
    "import os, time",
    "payload = '中文识别结果'.encode('utf-8')",
    "os.write(1, payload[:2])",
    "time.sleep(0.05)",
    "os.write(1, payload[2:])",
  ].join('\n'), 'utf8')
  const encodingResult = await mod.runCompanion(encodingProbe, [], 5000)
  assert.equal(encodingResult.code, 0, encodingResult.stderr)
  assert.equal(encodingResult.stdout, '中文识别结果')
} else {
  skipCheck('real prompt-coach subprocess', spawnCapability.reason)
  skipCheck('UTF-8 stream probe', spawnCapability.reason)
}

console.log(`host plugin tests ok (${skippedChecks.length} real-subprocess check(s) skipped)`)
fs.rmSync(base, { recursive: true, force: true })
