// Wave 3 独立复核：spike 页事件逻辑 stub 执行（不依赖微信运行时）
// 用法：node workspace/scripts/qa/w3_spike_page_logic.mjs
// 说明：只验证页面 handler 的状态迁移；不证明 vant 组件真的会 triggerEvent。
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import vm from 'node:vm'

const PAGE = resolve('workspace/pages/spike-vant/index.js')

function loadPage(source) {
  const captured = { config: null }
  const sandbox = {
    Page: cfg => { captured.config = cfg },
    console,
    Date,
    Object,
    Array,
    JSON
  }
  vm.createContext(sandbox)
  vm.runInContext(source, sandbox, { filename: PAGE })
  const cfg = captured.config
  if (!cfg) throw new Error('Page() 未被调用')
  // 最小 setData：浅合并 + 记录调用
  const instance = {
    ...cfg,
    data: JSON.parse(JSON.stringify(cfg.data)),
    setDataCalls: [],
    setData(patch) {
      this.setDataCalls.push(patch)
      Object.assign(this.data, patch)
    }
  }
  for (const [k, v] of Object.entries(cfg)) {
    if (typeof v === 'function') instance[k] = v.bind(instance)
  }
  return instance
}

const original = readFileSync(PAGE, 'utf8')
const results = []
const fail = msg => results.push({ ok: false, msg })
const pass = msg => results.push({ ok: true, msg })
const eq = (actual, expected, msg) =>
  JSON.stringify(actual) === JSON.stringify(expected)
    ? pass(msg)
    : fail(`${msg} — expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`)

// ---------- 正常路径 ----------
const p = loadPage(original)
eq(p.data.servings, 2, 'initial servings = 2')
eq(p.data.checkedSummary, '番茄', 'initial checkedSummary = 番茄')
eq(p.data.ingredients.map(i => i.name), ['番茄', '鸡蛋', '食盐'], 'initial ingredient names')

p.onLoad()
eq(p.data.lastEvent, 'page load', 'onLoad 写入 lastEvent')
eq(p.data.eventLog.length, 1, 'onLoad 后日志 1 条')

p.onServingsChange({ detail: 4 })
eq(p.data.servings, 4, 'stepper detail=4 → servings=4')
eq(p.data.lastEvent, 'stepper.change → 4 人份', 'stepper 日志文本正确')

p.onServingsChange({ detail: '3' })
eq(p.data.servings, '3', 'stepper 按 event.detail 原样写入（不做类型强转）')

const before = p.data.ingredients
p.onIngredientChange({ detail: true, currentTarget: { dataset: { name: '鸡蛋' } } })
eq(p.data.checkedSummary, '番茄、鸡蛋', '勾选鸡蛋后摘要 = 番茄、鸡蛋')
eq(p.data.ingredients !== before, true, 'ingredients 数组被替换（新引用），而非原地修改')
eq(before.find(i => i.name === '鸡蛋').checked, false, '原数组未被就地修改')

p.onIngredientChange({ detail: false, currentTarget: { dataset: { name: '番茄' } } })
eq(p.data.checkedSummary, '鸡蛋', '取消番茄后摘要 = 鸡蛋')

p.onIngredientChange({ detail: false, currentTarget: { dataset: { name: '鸡蛋' } } })
eq(p.data.checkedSummary, '无', '全部取消后摘要 = 无')

// 日志上限 5 条 + 最新在前
for (let i = 0; i < 8; i++) p.onServingsChange({ detail: i + 1 })
eq(p.data.eventLog.length, 5, '事件日志上限 5 条')
eq(p.data.lastEvent, 'stepper.change → 8 人份', '日志最新一条在 lastEvent')

// 未知食材不应崩溃，也不应改动摘要
const snapshot = JSON.stringify(p.data.ingredients)
p.onIngredientChange({ detail: true, currentTarget: { dataset: { name: '不存在的食材' } } })
eq(p.data.checkedSummary, '无', '未知食材不改变摘要')
eq(JSON.stringify(p.data.ingredients), snapshot, '未知食材不改变 ingredients')

// ---------- 反向验证：故意改坏期望，确认断言非空转 ----------
const mutated = original.replace('return names.length ? names.join(\'、\') : \'无\'', 'return names.length ? names.join(\'、\') : \'NONE\'')
if (mutated === original) fail('变异注入失败：未找到待替换文本')
else {
  const pm = loadPage(mutated)
  pm.onIngredientChange({ detail: false, currentTarget: { dataset: { name: '番茄' } } })
  eq(pm.data.checkedSummary, 'NONE', '变异副本：空摘要变为 NONE（证明断言确实读取实现输出）')
}

const failed = results.filter(r => !r.ok)
console.log(JSON.stringify({
  total: results.length,
  passed: results.length - failed.length,
  failed: failed.length,
  failures: failed.map(f => f.msg)
}, null, 2))
process.exit(failed.length ? 1 : 0)
