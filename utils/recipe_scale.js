function clampServings(value, fallback) {
  const number = Number(value)
  const safe = Number.isFinite(number) ? Math.round(number) : Number(fallback) || 1
  return Math.min(12, Math.max(1, safe))
}

function formatNumber(value) {
  const rounded = Math.round((value + Number.EPSILON) * 10) / 10
  return Number.isInteger(rounded) ? String(rounded) : rounded.toFixed(1)
}

function originalAmountText(item) {
  if (item.amountRaw) return String(item.amountRaw)
  if (item.note) return String(item.note)
  if (Number.isFinite(Number(item.amount)) && item.amount !== null) {
    return `${formatNumber(Number(item.amount))}${item.unit ? ` ${item.unit}` : ''}`
  }
  return ''
}

function scaleIngredients(ingredients, baseServings, targetServings) {
  const base = Number(baseServings)
  const target = clampServings(targetServings)
  return (Array.isArray(ingredients) ? ingredients : []).map(item => {
    const next = { ...item }
    const amount = Number(item && item.amount)
    const canScale = Boolean(
      item &&
      item.scaledByServings === true &&
      item.amount !== null &&
      Number.isFinite(amount) &&
      Number.isFinite(base) &&
      base > 0
    )
    if (canScale) {
      next.amount = Number(formatNumber((amount * target) / base))
      next.amountText = `${formatNumber(next.amount)}${next.unit ? ` ${next.unit}` : ''}`
    } else {
      next.amountText = originalAmountText(next)
    }
    return next
  })
}

module.exports = { clampServings, scaleIngredients }
