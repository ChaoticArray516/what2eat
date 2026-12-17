const { scaleIngredients } = require('./recipe_scale')

const AISLE_ORDER = ['蔬菜菌菇', '肉禽蛋奶', '干货调料', '主食其他']
const SOURCE_COLORS = ['#E85D3F', '#2E9E5B', '#D99A20', '#3B82F6']
const PANTRY_NAMES = new Set(['盐', '油', '食用油', '生抽', '老抽', '料酒', '白糖', '醋', '淀粉', '胡椒粉'])

function buildSourceLegend(menuItems) {
  return (Array.isArray(menuItems) ? menuItems : []).map((item, index) => ({
    candidateKey: item.candidateKey || (item.recipeId ? `recipe:${item.recipeId}` : item.dishId ? `dish:${item.dishId}` : ''),
    recipeId: item.recipeId || '',
    dishId: item.dishId || '',
    name: item.name,
    color: SOURCE_COLORS[index % SOURCE_COLORS.length]
  }))
}

function unitName(value) {
  if (value === 'g') return '克'
  if (value === 'ml') return '毫升'
  return String(value || '')
}

function formatNumber(value) {
  const rounded = Math.round((value + Number.EPSILON) * 10) / 10
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1)
}

function sourceFor(recipe, options) {
  const menuItems = (options && options.menuItems) || []
  const legend = buildSourceLegend(menuItems)
  const found = legend.find(item =>
    (item.recipeId && item.recipeId === recipe.recipeId) ||
    (item.dishId && item.dishId === recipe.recipeId) ||
    (item.candidateKey && item.candidateKey === recipe.candidateKey)
  )
  return found || {
    candidateKey: recipe.candidateKey || `recipe:${recipe.recipeId}`,
    recipeId: recipe.recipeId,
    name: recipe.name,
    color: SOURCE_COLORS[0]
  }
}

function mergeIngredients(recipes, servingsMap, options) {
  const opts = options || {}
  const ownedIds = new Set(opts.ownedIds || [])
  const byIngredient = new Map()
  const seenRecipes = new Set()

  for (const recipe of Array.isArray(recipes) ? recipes : []) {
    if (!recipe || !recipe.recipeId || seenRecipes.has(recipe.recipeId)) continue
    seenRecipes.add(recipe.recipeId)
    const source = sourceFor(recipe, opts)
    const target = Number(servingsMap && servingsMap[recipe.recipeId]) || recipe.servingsBase || 1
    const ingredients = scaleIngredients(recipe.ingredients, recipe.servingsBase, target)

    for (const ingredient of ingredients) {
      const normName = String(ingredient.normName || ingredient.name || '').trim()
      if (!normName) continue
      if (!byIngredient.has(normName)) byIngredient.set(normName, {
        key: `ingredient:${normName}`,
        normName,
        displayName: normName,
        aisle: ingredient.aisle || '主食其他',
        aisleUnknown: false,
        numeric: new Map(),
        fuzzy: new Map(),
        recipeIds: [],
        sources: []
      })
      const group = byIngredient.get(normName)
      group.aisleUnknown = group.aisleUnknown || Boolean(ingredient.aisleUnknown)
      if (!group.recipeIds.includes(recipe.recipeId)) group.recipeIds.push(recipe.recipeId)
      if (!group.sources.some(item => item.candidateKey === source.candidateKey)) group.sources.push(source)

      const amount = Number(ingredient.amount)
      if (ingredient.amount !== null && Number.isFinite(amount)) {
        const unit = unitName(ingredient.unit)
        const key = unit || '__without_unit__'
        group.numeric.set(key, (group.numeric.get(key) || 0) + amount)
      } else {
        const text = String(ingredient.amountRaw || ingredient.note || '用量待核')
        if (!group.fuzzy.has(text)) group.fuzzy.set(text, new Set())
        group.fuzzy.get(text).add(recipe.recipeId)
      }
    }
  }

  const groups = AISLE_ORDER.map(aisle => {
    const items = [...byIngredient.values()].filter(item => item.aisle === aisle).map(item => {
      const amountParts = []
      for (const [unit, amount] of item.numeric) {
        amountParts.push(`${formatNumber(amount)}${unit && unit !== '__without_unit__' ? ` ${unit}` : ''}`.trim())
      }
      for (const [text, recipeIds] of item.fuzzy) {
        amountParts.push(recipeIds.size > 1 ? `${text}（${recipeIds.size} 道菜共用）` : text)
      }
      return {
        key: item.key,
        normName: item.normName,
        displayName: item.displayName,
        aisle: item.aisle,
        aisleUnknown: item.aisleUnknown,
        pantry: PANTRY_NAMES.has(item.normName),
        amountText: amountParts.join(' + ') || '用量待核',
        recipeIds: item.recipeIds,
        sources: item.sources,
        owned: ownedIds.has(item.key)
      }
    })
    items.sort((a, b) => Number(a.owned) - Number(b.owned) || a.displayName.localeCompare(b.displayName, 'zh-CN'))
    return { aisle, items }
  }).filter(group => group.items.length)

  return groups
}

function formatShoppingText(groups, ownedIds) {
  const owned = new Set(ownedIds || [])
  const lines = []
  for (const group of Array.isArray(groups) ? groups : []) {
    const pending = group.items.filter(item => !item.owned && !owned.has(item.key))
    if (!pending.length) continue
    lines.push(`【${group.aisle}】`)
    pending.forEach(item => {
      const sources = item.sources.map(source => source.name).filter(Boolean).join('、')
      lines.push(`- ${item.displayName} ${item.amountText}${sources ? `（${sources}）` : ''}`)
    })
  }
  return lines.join('\n')
}

module.exports = { AISLE_ORDER, SOURCE_COLORS, buildSourceLegend, mergeIngredients, formatShoppingText }
