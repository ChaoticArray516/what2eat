const store = require('../../utils/store')
const weekly = require('../../utils/weekly_plan')
const repository = require('../../utils/recipe_repository')
const candidatesLib = require('../../utils/recipe_candidates')
const checkinLib = require('../../utils/checkin')

const WEEKDAYS = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

function dayLabel(dateText) {
  const [year, month, day] = dateText.split('-').map(Number)
  const weekday = WEEKDAYS[new Date(Date.UTC(year, month - 1, day)).getUTCDay()]
  return `${month}月${day}日 ${weekday}`
}

function buildDays(plan) {
  if (!plan) return []
  const days = []
  const byDate = new Map()
  for (const slot of plan.slots) {
    if (!byDate.has(slot.date)) {
      const day = { date: slot.date, label: dayLabel(slot.date), meals: [] }
      byDate.set(slot.date, day)
      days.push(day)
    }
    const day = byDate.get(slot.date)
    let meal = day.meals.find(item => item.mealType === slot.mealType)
    if (!meal) {
      meal = { mealType: slot.mealType, main: null, side: null, replaceSlotId: '' }
      day.meals.push(meal)
    }
    meal[slot.role] = slot.candidate
    if (slot.role === 'main') meal.replaceSlotId = slot.slotId
  }
  return days
}

function noticeFor(result) {
  if (!result) return '暂时无法生成周计划，请稍后重试'
  if (result.code === 'INSUFFICIENT_CANDIDATES') {
    const missing = result.missing || {}
    return `可选菜品不足：主菜还缺 ${missing.main || 0} 道，素菜/汤还缺 ${missing.side || 0} 道，请放宽筛选`
  }
  if (result.code === 'EXHAUSTED') return '没有更多可替换的菜，当前餐次已保留'
  if (result.code === 'INVALID_DATE') return '日期数据异常，请重新进入页面'
  return '当前计划已保留，请稍后重试'
}

Page({
  data: {
    plan: null,
    days: [],
    rangeText: '',
    notice: '',
    generating: false,
    importing: false,
    rules: store.getHomeRules()
  },
  onShow() {
    const plan = store.getWeeklyPlan()
    this.setData({ rules: store.getHomeRules(), notice: '' })
    this.renderPlan(plan)
    return plan
  },
  renderPlan(plan) {
    this.setData({
      plan,
      days: buildDays(plan),
      rangeText: plan ? `${plan.startDate} 至 ${weekly.addDays(plan.startDate, 6)}` : ''
    })
  },
  generatePlan() {
    if (this.data.generating) return { ok: false, code: 'BUSY' }
    this.setData({ generating: true, notice: '' })
    try {
      const rules = store.getHomeRules()
      const result = weekly.generateWeeklyPlan(repository.RECIPE_INDEX, {
        startDate: checkinLib.today(),
        rules
      })
      if (result.ok) {
        const plan = store.saveWeeklyPlan(result.plan)
        this.setData({ rules })
        this.renderPlan(plan)
      } else {
        this.setData({ notice: noticeFor(result) })
      }
      return result
    } catch (error) {
      this.setData({ notice: '生成失败，当前计划已保留，请重试' })
      return { ok: false, code: 'STORAGE_ERROR', error }
    } finally {
      this.setData({ generating: false })
    }
  },
  requestGenerate() {
    if (this.data.generating) return
    if (!this.data.plan) return this.generatePlan()
    wx.showModal({
      title: '重新生成周计划？',
      content: '将替换当前周计划。手动加入清单的菜会保留，重新导入后可刷新周计划菜品。',
      confirmText: '重新生成',
      success: res => {
        if (res.confirm) this.generatePlan()
      }
    })
  },
  replaceMeal(e) {
    const slotId = e.currentTarget.dataset.slotId
    const result = weekly.replaceMeal(this.data.plan, slotId, repository.RECIPE_INDEX, {
      rules: this.data.rules
    })
    if (result.ok) {
      const plan = store.saveWeeklyPlan(result.plan)
      this.renderPlan(plan)
      this.setData({ notice: '' })
    } else {
      this.setData({ notice: noticeFor(result) })
    }
    return result
  },
  openDish(e) {
    const key = e.currentTarget.dataset.key
    const slot = this.data.plan && this.data.plan.slots.find(item => item.candidate.candidateKey === key)
    const url = slot && candidatesLib.detailUrl(slot.candidate)
    if (url) wx.navigateTo({ url })
  },
  importPlan() {
    if (this.data.importing) return { ok: false, code: 'BUSY' }
    if (!this.data.plan) {
      this.setData({ notice: '请先生成周计划' })
      return { ok: false, code: 'EMPTY_PLAN' }
    }
    this.setData({ importing: true, notice: '' })
    try {
      const result = store.importWeeklyPlan(this.data.plan)
      if (!result.ok) {
        this.setData({ notice: '导入失败，请重试' })
        return result
      }
      wx.showToast({ title: `已导入 ${result.addedCount + result.refreshedCount} 道菜`, icon: 'none' })
      wx.switchTab({ url: '/pages/shopping-list/index' })
      return result
    } catch (error) {
      this.setData({ notice: '导入失败，请重试' })
      return { ok: false, code: 'STORAGE_ERROR', error }
    } finally {
      this.setData({ importing: false })
    }
  }
})
