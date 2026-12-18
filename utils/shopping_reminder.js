const shopping = require('./shopping')
const reminderLib = require('./reminder')

const DRAFT_KEY = 'wte_shopping_reminder_draft_v1'
const SUMMARY_LIMIT = 500

function boundedSummary(value) {
  const text = String(value || '').trim()
  return text.length > SUMMARY_LIMIT ? `${text.slice(0, SUMMARY_LIMIT - 1)}…` : text
}

function saveDraft(input) {
  const items = Array.isArray(input && input.items) ? input.items : []
  const dishes = items.map(item => ({
    id: String(item.recipeId || item.dishId || '').trim(),
    name: String(item.name || '').trim(),
    sourceType: item.sourceType === 'personal' ? 'personal' : 'public'
  })).filter(item => item.id && item.name)
  if (!dishes.length) return null
  const ingredientsSummary = boundedSummary(shopping.formatShoppingText(input.groups || [], []))
  const draft = { dishes, ingredientsSummary }
  try {
    wx.setStorageSync(DRAFT_KEY, draft)
    return draft
  } catch (error) {
    console.error('保存买菜提醒草稿失败', error)
    return null
  }
}

function consumeDraft() {
  let value = null
  try {
    value = wx.getStorageSync(DRAFT_KEY) || null
    wx.removeStorageSync(DRAFT_KEY)
  } catch (error) {
    console.error('读取买菜提醒草稿失败', error)
  }
  if (!value || !Array.isArray(value.dishes) || !value.dishes.length) return null
  return { dishes: value.dishes, ingredientsSummary: boundedSummary(value.ingredientsSummary) }
}

function buildQuickPreset(value, cookingDate) {
  if (!reminderLib.isRealDate(cookingDate)) throw new Error('做饭日期无效')
  if (value === 'previousDay') return { solarDate: cookingDate, advanceDays: [1], time: '18:00' }
  if (value === 'sameDay') return { solarDate: cookingDate, advanceDays: [0], time: '09:00' }
  throw new Error('未知买菜提醒快捷项')
}

function buildCalendarEvent(reminder) {
  const date = reminder && reminder.date
  if (!reminderLib.isRealDate(date)) throw new Error('日历日期无效')
  const time = reminderLib.normalizeTime(reminder.time) || reminderLib.DEFAULT_TIME
  const parts = date.split('-').map(Number)
  const clock = time.split(':').map(Number)
  const start = new Date(parts[0], parts[1] - 1, parts[2], clock[0], clock[1], 0)
  const startTime = Math.floor(start.getTime() / 1000)
  return {
    title: String(reminder.content || '买菜提醒').trim(),
    startTime,
    endTime: startTime + 30 * 60,
    description: String(reminder.ingredientsSummary || reminder.remark || '').trim(),
    alarm: true,
    alarmOffset: 0
  }
}

module.exports = { DRAFT_KEY, boundedSummary, saveDraft, consumeDraft, buildQuickPreset, buildCalendarEvent }
