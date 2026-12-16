const candidatesLib = require('./recipe_candidates')
const pick = require('./pick')

const MAIN_CATEGORIES = ['荤菜', '水产']
const SIDE_CATEGORIES = ['素菜', '汤羹']
const MEALS = [{ mealType: '午餐', mealKey: 'lunch' }, { mealType: '晚餐', mealKey: 'dinner' }]
const REQUIRED_PER_ROLE = 14

function isDateText(value) {
  const text = String(value || '')
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return false
  const [year, month, day] = text.split('-').map(Number)
  const stamp = Date.UTC(year, month - 1, day)
  const date = new Date(stamp)
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day
}

function addDays(dateText, amount) {
  if (!isDateText(dateText)) return ''
  const [year, month, day] = dateText.split('-').map(Number)
  const date = new Date(Date.UTC(year, month - 1, day + Number(amount || 0)))
  return `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1).padStart(2, '0')}-${String(date.getUTCDate()).padStart(2, '0')}`
}

function candidateSummary(item) {
  const summary = {
    candidateKey: String(item.candidateKey || ''),
    name: String(item.name || '').trim(),
    sourceType: item.sourceType || 'public',
    category: String(item.category || ''),
    cookTimeMin: Number.isFinite(Number(item.cookTimeMin)) ? Number(item.cookTimeMin) : null,
    tags: Array.isArray(item.tags) ? item.tags.slice() : [],
    emoji: item.emoji || '🍳'
  }
  if (item.recipeId) summary.recipeId = String(item.recipeId)
  if (item.dishId) summary.dishId = String(item.dishId)
  return summary
}

function normalizePlan(input) {
  if (!input || input.version !== 1 || !isDateText(input.startDate) || !Array.isArray(input.slots) || input.slots.length !== 28) return null
  const slotIds = new Set()
  const slots = []
  for (const slot of input.slots) {
    const slotId = String((slot && slot.slotId) || '')
    const meal = MEALS.find(item => item.mealType === (slot && slot.mealType))
    const candidate = slot && slot.candidate
    if (!slotId || slotIds.has(slotId) || !meal || !isDateText(slot.date) || !['main', 'side'].includes(slot.role)) return null
    if (!candidate || !candidate.candidateKey || !String(candidate.name || '').trim()) return null
    slotIds.add(slotId)
    slots.push({
      slotId,
      date: slot.date,
      mealType: slot.mealType,
      mealKey: meal.mealKey,
      role: slot.role,
      candidate: candidateSummary(candidate)
    })
  }
  return { version: 1, startDate: input.startDate, slots }
}

function filteredCandidates(items, rules) {
  const opts = rules || {}
  const normalized = (Array.isArray(items) ? items : []).map(candidatesLib.normalizePublicRecipe)
  return candidatesLib.filterCandidates(normalized, {
    eatMode: 'home_cook',
    avoidTags: Array.isArray(opts.avoidTags) ? opts.avoidTags : [],
    maxCookTimeMin: Number(opts.maxCookTimeMin) || 0
  })
}

function poolsFor(items, rules) {
  const list = filteredCandidates(items, rules)
  return {
    main: list.filter(item => MAIN_CATEGORIES.includes(item.category)),
    side: list.filter(item => SIDE_CATEGORIES.includes(item.category))
  }
}

function selectCandidate(pool, used, options) {
  const available = pool.filter(item => !used.has(item.candidateKey))
  if (!available.length) return null
  return pick.pickWeighted(available, options.startDate, {
    random: options.random,
    recentDays: options.rules && options.rules.allowRepeat ? options.rules.recentDays : 0
  })
}

function insufficient(main, side) {
  return {
    ok: false,
    code: 'INSUFFICIENT_CANDIDATES',
    missing: {
      main: Math.max(0, REQUIRED_PER_ROLE - main),
      side: Math.max(0, REQUIRED_PER_ROLE - side)
    }
  }
}

function generateWeeklyPlan(items, options) {
  const opts = options || {}
  if (!isDateText(opts.startDate)) return { ok: false, code: 'INVALID_DATE' }
  const pools = poolsFor(items, opts.rules)
  if (pools.main.length < REQUIRED_PER_ROLE || pools.side.length < REQUIRED_PER_ROLE) return insufficient(pools.main.length, pools.side.length)

  const used = new Set()
  const slots = []
  for (let day = 0; day < 7; day += 1) {
    const date = addDays(opts.startDate, day)
    for (const meal of MEALS) {
      for (const role of ['main', 'side']) {
        const selected = selectCandidate(pools[role], used, opts)
        if (!selected) return insufficient(pools.main.length, pools.side.length)
        used.add(selected.candidateKey)
        slots.push({
          slotId: `${date}:${meal.mealKey}:${role}`,
          date,
          mealType: meal.mealType,
          mealKey: meal.mealKey,
          role,
          candidate: candidateSummary(selected)
        })
      }
    }
  }
  return { ok: true, plan: { version: 1, startDate: opts.startDate, slots } }
}

function replaceMeal(input, targetSlotId, items, options) {
  const plan = normalizePlan(input)
  if (!plan) return { ok: false, code: 'INVALID_PLAN', plan: input }
  const target = plan.slots.find(slot => slot.slotId === targetSlotId)
  if (!target) return { ok: false, code: 'NOT_FOUND', plan }

  const targetSlots = plan.slots.filter(slot => slot.date === target.date && slot.mealType === target.mealType)
  const oldKeys = new Set(targetSlots.map(slot => slot.candidate.candidateKey))
  const used = new Set(plan.slots.filter(slot => !oldKeys.has(slot.candidate.candidateKey)).map(slot => slot.candidate.candidateKey))
  const opts = { ...(options || {}), startDate: target.date }
  const pools = poolsFor(items, opts.rules)
  const replacements = {}

  for (const role of ['main', 'side']) {
    const unavailable = new Set([...used, ...oldKeys])
    const selected = selectCandidate(pools[role], unavailable, opts)
    if (!selected) return { ok: false, code: 'EXHAUSTED', plan }
    replacements[role] = candidateSummary(selected)
    used.add(selected.candidateKey)
  }

  const changedSlotIds = targetSlots.map(slot => slot.slotId)
  const nextSlots = plan.slots.map(slot => changedSlotIds.includes(slot.slotId)
    ? { ...slot, candidate: replacements[slot.role] }
    : slot)
  return { ok: true, plan: { ...plan, slots: nextSlots }, changedSlotIds }
}

module.exports = {
  MAIN_CATEGORIES,
  SIDE_CATEGORIES,
  isDateText,
  addDays,
  candidateSummary,
  normalizePlan,
  generateWeeklyPlan,
  replaceMeal
}
