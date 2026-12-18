const { RECIPE_DATA_VERSION, RECIPE_INDEX } = require('../data/recipes_index.js')

const CACHE_PREFIX = 'wte_recipe_detail_v1_'
const CACHE_TTL_MS = 7 * 24 * 60 * 60 * 1000
const DEFAULT_PAGE_SIZE = 20
const MAX_PAGE_SIZE = 30

function recipeError(code, message, cause) {
  const error = new Error(message)
  error.code = code
  if (cause) error.cause = cause
  return error
}

function getRecipeIndexPage(options) {
  const opts = options || {}
  const total = RECIPE_INDEX.length
  const offset = Math.min(total, Math.max(0, Math.floor(Number(opts.offset) || 0)))
  const requestedLimit = Math.floor(Number(opts.limit) || DEFAULT_PAGE_SIZE)
  const limit = Math.min(MAX_PAGE_SIZE, Math.max(1, requestedLimit))
  return { items: RECIPE_INDEX.slice(offset, offset + limit), total, offset, limit }
}

function cleanRecipe(raw, recipeId) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null
  if (raw.recipeId !== recipeId || typeof raw.name !== 'string' || !raw.name.trim()) return null
  if (!Array.isArray(raw.ingredients) || !Array.isArray(raw.cookSteps) || !raw.cookSteps.length) return null
  if (raw.ingredients.some(item => !item || typeof item !== 'object' || typeof item.name !== 'string' || !item.name.trim())) return null
  if (raw.cookSteps.some(item => !item || typeof item !== 'object' || typeof item.text !== 'string' || !item.text.trim())) return null
  const data = {
    ...raw,
    tags: Array.isArray(raw.tags) ? raw.tags : [],
    prepSteps: Array.isArray(raw.prepSteps) ? raw.prepSteps : [],
    pitfallTips: Array.isArray(raw.pitfallTips) ? raw.pitfallTips : [],
    images: []
  }
  delete data._id
  delete data._openid
  return data
}

function createRepository(dependencies) {
  const deps = dependencies || {}
  const now = typeof deps.now === 'function' ? deps.now : Date.now

  function readValidCache(recipeId) {
    const key = `${CACHE_PREFIX}${recipeId}`
    try {
      const entry = deps.wx && deps.wx.getStorageSync(key)
      if (!entry || typeof entry !== 'object') return null
      const age = now() - Number(entry.cachedAt)
      if (entry.dataVersion !== RECIPE_DATA_VERSION || !Number.isFinite(age) || age < 0 || age >= CACHE_TTL_MS) {
        if (typeof deps.wx.removeStorageSync === 'function') deps.wx.removeStorageSync(key)
        return null
      }
      const data = cleanRecipe(entry.data, recipeId)
      if (!data) {
        if (typeof deps.wx.removeStorageSync === 'function') deps.wx.removeStorageSync(key)
        return null
      }
      return data
    } catch (error) {
      console.warn('读取菜谱缓存失败', error)
      return null
    }
  }

  async function getRecipeDetail(inputId, options) {
    const recipeId = String(inputId || '').trim()
    if (!recipeId) throw recipeError('INVALID_ID', '缺少菜谱 ID')
    if (!RECIPE_INDEX.some(item => item.id === recipeId)) throw recipeError('NOT_FOUND', '没有找到这道菜谱')
    const cached = readValidCache(recipeId)
    if (cached && !(options && options.forceRefresh)) return { recipe: cached, source: 'cache' }

    let result
    try {
      if (!deps.wx || !deps.wx.cloud || typeof deps.wx.cloud.database !== 'function') {
        throw new Error('wx.cloud.database 不可用')
      }
      result = await deps.wx.cloud.database().collection('recipes').where({ recipeId }).limit(1).get()
    } catch (error) {
      if (cached) return { recipe: cached, source: 'cache' }
      throw recipeError('CLOUD_ERROR', '菜谱加载失败，请检查网络后重试', error)
    }

    const rows = result && Array.isArray(result.data) ? result.data : []
    if (!rows.length) throw recipeError('NOT_FOUND', '公共菜谱里暂时没有这道菜')
    const recipe = cleanRecipe(rows[0], recipeId)
    if (!recipe) throw recipeError('INVALID_DATA', '菜谱内容不完整，暂时无法展示')
    try {
      deps.wx.setStorageSync(`${CACHE_PREFIX}${recipeId}`, { dataVersion: RECIPE_DATA_VERSION, cachedAt: now(), data: recipe })
    } catch (error) {
      console.warn('写入菜谱缓存失败', error)
    }
    return { recipe, source: 'cloud' }
  }

  return { getRecipeDetail }
}

function defaultRepository() {
  return createRepository({ wx: typeof wx === 'undefined' ? null : wx })
}

module.exports = {
  CACHE_PREFIX,
  CACHE_TTL_MS,
  RECIPE_DATA_VERSION,
  RECIPE_INDEX,
  getRecipeIndexPage,
  createRepository,
  getRecipeDetail: (recipeId, options) => defaultRepository().getRecipeDetail(recipeId, options)
}
