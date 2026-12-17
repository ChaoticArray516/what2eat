const RECIPE_ICON_KEYS = new Set(['meat', 'seafood', 'vegetable', 'soup', 'staple', 'breakfast', 'dessert', 'drink', 'general'])
const CATEGORY_ICONS = {
  荤菜: 'meat',
  水产: 'seafood',
  素菜: 'vegetable',
  汤羹: 'soup',
  主食: 'staple',
  早餐: 'breakfast',
  甜品: 'dessert',
  饮品: 'drink'
}

function recipeIconKey(recipe) {
  const item = recipe && typeof recipe === 'object' ? recipe : {}
  const explicit = String(item.iconKey || '').trim()
  if (RECIPE_ICON_KEYS.has(explicit)) return explicit
  if (/鱼|虾|蟹|贝|鱿|鳝|鳕|鲈|海鲜/.test(String(item.name || ''))) return 'seafood'
  return CATEGORY_ICONS[String(item.category || '').trim()] || 'general'
}

function recipeIconPath(recipe) {
  return `/images/recipes/${recipeIconKey(recipe)}.svg`
}

function cookwareIconPath(hint) {
  const text = String(hint || '')
  if (/空气炸锅/.test(text)) return '/images/cookware/air-fryer.svg'
  if (/电饭煲|电饭锅/.test(text)) return '/images/cookware/rice-cooker.svg'
  if (/蒸锅|蒸笼/.test(text)) return '/images/cookware/steamer.svg'
  if (/平底锅|不粘锅|煎锅/.test(text)) return '/images/cookware/pan.svg'
  if (/炒锅|铁锅/.test(text)) return '/images/cookware/wok.svg'
  return '/images/cookware/pot.svg'
}

module.exports = { recipeIconKey, recipeIconPath, cookwareIconPath }
