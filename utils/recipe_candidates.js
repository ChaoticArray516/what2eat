const { recipeIconPath } = require('./recipe_visuals')

const EAT_MODE_BY_TYPE = { 自己做: 'home_cook', 外卖: 'takeout', 堂食: 'dine_in' }
const EAT_TYPE_BY_MODE = { home_cook: '自己做', takeout: '外卖', dine_in: '堂食' }
const SOURCE_PRIORITY = { personal: 3, public: 2, recommend: 1 }

function eatModeOf(item, fallback) {
  if (['home_cook', 'takeout', 'dine_in'].includes(item && item.eatMode)) return item.eatMode
  const types = (item && item.eatTypes) || []
  const found = types.find(type => EAT_MODE_BY_TYPE[type])
  return found ? EAT_MODE_BY_TYPE[found] : fallback
}

function normalize(item, fields) {
  const sourceType = fields.sourceType
  const eatMode = eatModeOf(item, sourceType === 'public' ? 'home_cook' : 'home_cook')
  return {
    id: fields.id,
    candidateKey: fields.candidateKey,
    name: String((item && item.name) || '').trim(),
    sourceType,
    recipeId: fields.recipeId,
    dishId: fields.dishId,
    eatMode,
    eatTypes: item && Array.isArray(item.eatTypes) && item.eatTypes.length ? item.eatTypes.slice() : [EAT_TYPE_BY_MODE[eatMode]],
    category: (item && item.category) || '',
    cookTimeMin: item && Number.isFinite(Number(item.cookTimeMin)) ? Number(item.cookTimeMin) : null,
    difficulty: item && item.difficulty,
    tags: item && Array.isArray(item.tags) ? [...new Set(item.tags)] : [],
    mealTypes: item && Array.isArray(item.mealTypes) ? item.mealTypes.slice() : [],
    price: item && item.price,
    score: Number(item && item.score) || 0,
    eatCount: Number(item && item.eatCount) || 0,
    lastEatDate: (item && item.lastEatDate) || '',
    enableRandom: !item || item.enableRandom !== false,
    emoji: (item && item.emoji) || '🍳',
    __recommend: sourceType === 'recommend'
  }
}

function normalizePublicRecipe(item) {
  const recipeId = String((item && (item.recipeId || item.id)) || '').trim()
  return { ...normalize(item, { id: recipeId, candidateKey: `recipe:${recipeId}`, sourceType: 'public', recipeId }), iconPath: recipeIconPath(item) }
}

function normalizeDish(item) {
  const dishId = String((item && item.id) || '').trim()
  return normalize(item, { id: dishId, candidateKey: `dish:${dishId}`, sourceType: 'personal', dishId })
}

function normalizeRecommendation(item) {
  const id = String((item && item.id) || '').trim()
  return normalize(item, { id, candidateKey: `recommend:${id}`, sourceType: 'recommend' })
}

function nameKey(item) {
  return String((item && item.name) || '').replace(/\s+/g, '').toLowerCase()
}

function dedupeCandidates(items) {
  const byId = new Map()
  const byName = new Map()
  for (const item of Array.isArray(items) ? items : []) {
    if (!item || !item.candidateKey || !nameKey(item)) continue
    if (byId.has(item.candidateKey)) continue
    const key = nameKey(item)
    const existing = byName.get(key)
    if (existing && (SOURCE_PRIORITY[existing.sourceType] || 0) >= (SOURCE_PRIORITY[item.sourceType] || 0)) continue
    if (existing) {
      byId.delete(existing.candidateKey)
      byName.delete(key)
    }
    byId.set(item.candidateKey, item)
    byName.set(key, item)
  }
  return [...byId.values()]
}

function filterCandidates(items, options) {
  const opts = options || {}
  const quickTags = Array.isArray(opts.quickTags) ? opts.quickTags : []
  const avoidTags = Array.isArray(opts.avoidTags) ? opts.avoidTags : []
  const maxTime = Number(opts.maxCookTimeMin) || 0
  return dedupeCandidates(items).filter(item => {
    if (item.enableRandom === false) return false
    if (opts.eatMode && item.eatMode !== opts.eatMode) return false
    if (quickTags.some(tag => !item.tags.includes(tag))) return false
    if (avoidTags.some(tag => item.tags.includes(tag))) return false
    if (maxTime > 0 && (!(item.cookTimeMin > 0) || item.cookTimeMin > maxTime)) return false
    if (opts.meal && item.mealTypes.length && !item.mealTypes.includes(opts.meal)) return false
    if (opts.category && item.category !== opts.category) return false
    if (opts.price && item.price !== opts.price) return false
    return true
  })
}

function detailUrl(item) {
  if (!item) return ''
  if (item.sourceType === 'public' && item.recipeId) return `/pages/dish-detail/dish-detail?recipeId=${encodeURIComponent(item.recipeId)}`
  if (item.sourceType === 'personal' && item.dishId) return `/pages/dish-detail/dish-detail?id=${encodeURIComponent(item.dishId)}`
  return ''
}

module.exports = {
  normalizePublicRecipe,
  normalizeDish,
  normalizeRecommendation,
  dedupeCandidates,
  filterCandidates,
  detailUrl
}
