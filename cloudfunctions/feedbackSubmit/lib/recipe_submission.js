function text(value, limit) {
  return String(value === undefined || value === null ? '' : value)
    .trim()
    .slice(0, limit)
}

function textList(value, limit, itemLimit) {
  if (!Array.isArray(value)) return []
  return value.slice(0, limit).map(item => text(item, itemLimit || 40)).filter(Boolean)
}

function objects(value, fields, limit) {
  if (!Array.isArray(value)) return []
  return value.slice(0, limit).map(item => {
    const source = item && typeof item === 'object' && !Array.isArray(item) ? item : {}
    const result = {}
    fields.forEach(field => {
      if (source[field] !== undefined) result[field] = typeof source[field] === 'string' ? text(source[field], 200) : source[field]
    })
    if (result.name !== undefined) result.name = text(result.name, 80)
    if (result.text !== undefined) result.text = text(result.text, 500)
    return result
  })
}

function buildRecipeSubmission(event) {
  const source = event && event.submission
  if (!source || typeof source !== 'object' || Array.isArray(source)) throw new Error('投稿内容不完整')
  const name = text(source.name, 40)
  if (!name) throw new Error('菜品名称不能为空')
  const attribution = event.attribution && typeof event.attribution === 'object' ? event.attribution : {}
  const mode = attribution.mode === 'named' ? 'named' : 'anonymous'
  const remark = text(source.remark, 200)
  const submission = {
    dishId: text(source.dishId || source.id, 80),
    name,
    emoji: text(source.emoji, 16),
    categories: textList(source.categories, 8, 20),
    category: text(source.category, 20),
    tags: textList(source.tags, 20, 30),
    mealTypes: textList(source.mealTypes, 8, 20),
    eatTypes: textList(source.eatTypes, 8, 20),
    price: text(source.price, 20),
    remark
  }
  if (Array.isArray(source.ingredients)) {
    submission.ingredients = objects(
      source.ingredients,
      ['name', 'normName', 'amount', 'unit', 'aisle', 'amountRaw', 'note', 'scaledByServings'],
      100
    )
  }
  if (Array.isArray(source.prepSteps)) submission.prepSteps = textList(source.prepSteps, 50, 300)
  if (Array.isArray(source.cookSteps)) {
    submission.cookSteps = objects(source.cookSteps, ['text', 'heatLevel', 'durationMin', 'durationRaw'], 100)
  }
  return {
    type: 'recipe_submission',
    content: text([name, remark].filter(Boolean).join('\n'), 500),
    submission,
    attribution: {
      mode,
      nickname: mode === 'named' ? text(attribution.nickname, 20) || '微信用户' : ''
    },
    moderationStatus: 'pending'
  }
}

module.exports = { buildRecipeSubmission }
