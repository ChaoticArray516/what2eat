// Wave 3 独立复核：小程序静态资源/组件闭合检查（只读工程，不修改生产文件）
// 用法：node workspace/scripts/qa/w3_ui_closure_check.mjs [workspaceRoot]
// 扫描口径 = 打包口径：跳过 packOptions.ignore 的目录（.workbuddy、preview、docs、scripts、artifacts）
import { readFileSync, existsSync, readdirSync, statSync } from 'node:fs'
import { join, dirname, resolve, relative, sep } from 'node:path'

const root = resolve(process.argv[2] ?? 'workspace')
const SKIP_DIRS = new Set(['.git', 'node_modules', '.workbuddy', 'preview', 'docs', 'scripts', 'artifacts'])
const errors = []
const warnings = []
const stats = { json: 0, wxml: 0, wxss: 0, js: 0, componentsResolved: 0 }

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    if (SKIP_DIRS.has(name)) continue
    const p = join(dir, name)
    const st = statSync(p)
    if (st.isDirectory()) walk(p, out)
    else out.push(p)
  }
  return out
}

const files = walk(root)
const rel = p => relative(root, p).split(sep).join('/')
const fromRoot = spec => (spec.startsWith('/') ? join(root, spec.slice(1)) : null)

// 1. JSON 解析
const jsonCache = new Map()
for (const f of files.filter(f => f.endsWith('.json'))) {
  try {
    jsonCache.set(f, JSON.parse(readFileSync(f, 'utf8')))
    stats.json++
  } catch (e) {
    errors.push(`JSON_PARSE ${rel(f)}: ${e.message}`)
  }
}

// 2. app.json 页面四件套 / tabBar / renderer
const app = jsonCache.get(join(root, 'app.json'))
if (!app) errors.push('APP_JSON missing')
const pageSet = new Set(app?.pages ?? [])
for (const page of pageSet) {
  for (const ext of ['.js', '.json', '.wxml', '.wxss']) {
    if (!existsSync(join(root, page + ext))) errors.push(`PAGE_FILE_MISSING ${page}${ext}`)
  }
}
const tabBar = app?.tabBar ?? {}
if (tabBar.custom !== true) errors.push('TABBAR custom != true')
const tabList = tabBar.list ?? []
if (tabList.length !== 4) errors.push(`TABBAR list length ${tabList.length} != 4`)
for (const item of tabList) {
  if (!pageSet.has(item.pagePath)) errors.push(`TABBAR_PAGE_NOT_ROUTED ${item.pagePath}`)
  for (const key of ['iconPath', 'selectedIconPath']) {
    if (item[key] && !existsSync(join(root, item[key]))) errors.push(`TABBAR_ICON_MISSING ${item[key]}`)
  }
}
if (app?.renderer !== 'skyline') errors.push(`RENDERER ${app?.renderer} != skyline`)
if (app?.componentFramework !== 'glass-easel') errors.push(`COMPONENT_FRAMEWORK ${app?.componentFramework} != glass-easel`)

// 3. usingComponents 递归解析（支持根绝对路径 /... 与相对路径 ../x）
function resolveComponent(fromJson, spec) {
  const base = spec.startsWith('/') ? join(root, spec.slice(1)) : resolve(dirname(fromJson), spec)
  for (const c of [base, base + '.json']) {
    if (existsSync(c) && statSync(c).isFile()) return c
  }
  return null
}

const visitedComponents = new Set()
function walkComponents(jsonPath) {
  if (visitedComponents.has(jsonPath)) return
  visitedComponents.add(jsonPath)
  const data = jsonCache.get(jsonPath)
  if (!data) return
  for (const [tag, spec] of Object.entries(data.usingComponents ?? {})) {
    const target = resolveComponent(jsonPath, spec)
    if (!target) {
      errors.push(`COMPONENT_MISSING ${rel(jsonPath)} -> ${tag}:${spec}`)
      continue
    }
    stats.componentsResolved++
    const targetJson = target.endsWith('.json') ? target : target + '.json'
    for (const ext of ['.js', '.json', '.wxml', '.wxss']) {
      if (!existsSync(targetJson.slice(0, -5) + ext)) {
        warnings.push(`COMPONENT_FILE_ABSENT ${rel(jsonPath)} -> ${tag} (${ext})`)
      }
    }
    if (existsSync(targetJson)) walkComponents(targetJson)
  }
}

for (const page of pageSet) {
  const j = join(root, page + '.json')
  if (existsSync(j)) walkComponents(j)
}
for (const f of files.filter(f => f.endsWith('.json'))) {
  if (/component"?\s*:\s*true/.test(readFileSync(f, 'utf8'))) walkComponents(f)
}

// 4. WXML：标签闭合、自定义标签声明、wxs/import/include 引用
const BUILTIN = new Set(('view scroll-view text image button input textarea navigator swiper swiper-item icon rich-text progress ' +
  'checkbox checkbox-group radio radio-group switch slider picker picker-view picker-view-column form label video camera map canvas ' +
  'cover-view cover-image movable-area movable-view open-data ad official-account block template import include wxs slot page-meta ' +
  'navigation-bar root-portal grid-view list-view sticky-header sticky-section share-element match-media page-container ' +
  'functional-page-navigator live-player live-pusher editor audio voip-room channel-live channel-video keyboard-accessory').split(/\s+/))
// HTML 习惯标签：WXML 不支持，属基线遗留；作为 warning 记录，需 DevTools 编译确认
const HTMLISH = new Set(['br', 'hr', 'p', 'span', 'div', 'a', 'img', 'i', 'b', 'strong', 'em', 'ul', 'li', 'ol', 'h1', 'h2', 'h3'])

for (const f of files.filter(f => f.endsWith('.wxml'))) {
  stats.wxml++
  const src = readFileSync(f, 'utf8')
  const jsonPath = f.slice(0, -5) + '.json'
  const declared = new Set(Object.keys(jsonCache.get(jsonPath)?.usingComponents ?? {}))
  const cleaned = src.replace(/<!--[\s\S]*?-->/g, '')

  for (const m of cleaned.matchAll(/<([a-zA-Z][\w-]*)(\s[^>]*?)?(\/?)>/g)) {
    const tag = m[1]
    if (BUILTIN.has(tag) || declared.has(tag)) continue
    if (HTMLISH.has(tag)) warnings.push(`HTML_TAG ${rel(f)} <${tag}>`)
    else errors.push(`UNDECLARED_TAG ${rel(f)} <${tag}>`)
  }
  for (const m of cleaned.matchAll(/<(\/?)([a-zA-Z][\w-]*)([^>]*?)(\/?)>/g)) {
    const [, closing, tag, , selfClose] = m
    if (selfClose || closing) continue
    if (['wxs', 'import', 'include'].includes(tag)) continue
    if (!BUILTIN.has(tag) && !declared.has(tag)) continue
    if (HTMLISH.has(tag)) continue
    if (!new RegExp(`</${tag}\\s*>`).test(cleaned)) errors.push(`UNCLOSED_TAG ${rel(f)} <${tag}>`)
  }
  for (const m of cleaned.matchAll(/<wxs[^>]*\bsrc="([^"]+)"/g)) {
    const target = m[1].startsWith('/') ? join(root, m[1].slice(1)) : resolve(dirname(f), m[1])
    if (!existsSync(target)) errors.push(`WXS_MISSING ${rel(f)} -> ${m[1]}`)
  }
  for (const m of cleaned.matchAll(/<(?:import|include)[^>]*\bsrc="([^"]+)"/g)) {
    const target = m[1].startsWith('/') ? join(root, m[1].slice(1)) : resolve(dirname(f), m[1])
    if (!existsSync(target)) errors.push(`IMPORT_MISSING ${rel(f)} -> ${m[1]}`)
  }
}

// 5. WXSS：@import 与本地 url()
for (const f of files.filter(f => f.endsWith('.wxss'))) {
  stats.wxss++
  const src = readFileSync(f, 'utf8')
  for (const m of src.matchAll(/@import\s+(?:url\()?["']([^"']+)["']/g)) {
    const target = m[1].startsWith('/') ? join(root, m[1].slice(1)) : resolve(dirname(f), m[1])
    if (!existsSync(target)) errors.push(`WXSS_IMPORT_MISSING ${rel(f)} -> ${m[1]}`)
  }
  for (const m of src.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/g)) {
    const target = m[1].trim()
    if (/^(data:|https?:|\/\/|#|%23)/.test(target)) continue
    if (!existsSync(resolve(dirname(f), target))) errors.push(`WXSS_URL_MISSING ${rel(f)} -> ${target}`)
  }
}

stats.js = files.filter(f => f.endsWith('.js')).length

const result = {
  root: rel(root) || '.',
  scanScope: 'packOptions.ignore 之外的工程文件',
  stats,
  componentsVisited: [...visitedComponents].filter(f => f.endsWith('.json')).map(f => rel(f)).sort(),
  errorCount: errors.length,
  warningCount: warnings.length,
  errors,
  warnings
}
console.log(JSON.stringify(result, null, 2))
process.exit(errors.length ? 1 : 0)
