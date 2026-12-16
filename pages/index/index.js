const store = require('../../utils/store')
const checkinLib = require('../../utils/checkin')
const pick = require('../../utils/pick')
const subscribe = require('../../utils/subscribe')
const tabbar = require('../../utils/tabbar')
const legacyRecipes = require('../../utils/recipes')
const repository = require('../../utils/recipe_repository')
const candidatesLib = require('../../utils/recipe_candidates')

function countFilters(filters) {
  return Object.keys(filters || {}).reduce((sum, key) => sum + (filters[key] || []).length, 0)
}

function filterChoices(filters) {
  const build = (list, selected) => list.map(value => ({ value, active: (selected || []).includes(value) }))
  return {
    mealChoices: build(store.MEALS, filters.meal),
    categoryChoices: build(store.CATEGORIES, filters.category),
    priceChoices: build(store.PRICES, filters.price)
  }
}

function shortAgo(dateText, todayText) {
  if (!dateText) return ''
  const diff = pick.daysSince(dateText, todayText)
  if (diff === 0) return '今天'
  if (diff === 1) return '昨天'
  if (diff < 30) return `${diff} 天前`
  return `${Math.floor(diff / 30)} 个月前`
}

Page({
  data: {
    slots: [],
    rules: store.getHomeRules(),
    settings: store.getSettings(),
    menuItems: [],
    quickTags: [],
    quickTime: false,
    quickOptions: ['减脂', '下饭', '清淡', '两人食'],
    quickViews: [],
    countOptions: [1, 2, 3, 4],
    filters: { meal: [], category: [], price: [] },
    filterOpen: false,
    settingsOpen: false,
    draftRules: null,
    avoidOptions: ['辣', '清淡', '高蛋白'],
    draftAvoidOptions: [],
    timeOptions: [0, 15, 30, 60],
    candidateCount: 0,
    notice: '',
    rolling: false,
    recentDishes: [],
    checkin: { emoji: '🌤️', checked: false, title: '今天还没签到', sub: '记一餐、记心情，十秒搞定' },
    tabbar: tabbar.create(0)
  },
  onTabTap(e) {
    tabbar.go(e)
  },
  onShareAppMessage() {
    return { title: '偏食记 · 帮我决定这一顿', path: '/pages/index/index' }
  },
  onShareTimeline() {
    return { title: '偏食记 · 帮我决定这一顿' }
  },
  onShow() {
    this.render()
    subscribe.refreshState()
    store.syncThen(() => this.render())
  },
  allCandidates(eatMode) {
    const personal = store.getDishes().map(candidatesLib.normalizeDish)
    const recommended = legacyRecipes.RECIPES.map(candidatesLib.normalizeRecommendation)
    const publicRecipes = eatMode === 'home_cook' ? repository.RECIPE_INDEX.map(candidatesLib.normalizePublicRecipe) : []
    return candidatesLib.dedupeCandidates(personal.concat(publicRecipes, recommended))
  },
  getCandidates(options) {
    const rules = (options && options.rules) || this.data.rules || store.getHomeRules()
    const filters = (options && options.filters) || this.data.filters
    const quickTags = (this.data.quickTags || []).slice()
    const maxCookTimeMin = this.data.quickTime
      ? Math.min(rules.maxCookTimeMin || 15, 15)
      : rules.maxCookTimeMin
    let list = candidatesLib.filterCandidates(this.allCandidates(rules.eatMode), {
      eatMode: rules.eatMode,
      quickTags,
      avoidTags: rules.avoidTags,
      maxCookTimeMin,
      meal: filters.meal[0],
      category: filters.category[0],
      price: filters.price[0]
    })
    if (!rules.allowRepeat) {
      const cutoff = checkinLib.formatDate(new Date(Date.now() - rules.recentDays * 86400000))
      list = list.filter(item => !item.lastEatDate || item.lastEatDate < cutoff)
    }
    return list
  },
  reconcileSlots(available) {
    let stored = store.getHomeSlots()
    if (stored.length !== this.data.rules.count) stored = store.resizeHomeSlots(this.data.rules.count).slots
    store.getTodayMenu().forEach(menuItem => {
      if (!menuItem.candidateKey || stored.some(slot => slot.candidateKey === menuItem.candidateKey)) return
      const index = stored.findIndex(slot => !slot.locked)
      if (index >= 0) stored[index] = { ...stored[index], candidateKey: menuItem.candidateKey, locked: true }
      else if (stored.length < 4) stored.push({ slotId: `slot_${stored.length}`, candidateKey: menuItem.candidateKey, locked: true })
    })
    store.saveHomeSlots(stored)
    const allKnown = candidatesLib.dedupeCandidates(
      ['home_cook', 'takeout', 'dine_in'].reduce((list, mode) => list.concat(this.allCandidates(mode)), [])
    )
    const candidateByKey = new Map(allKnown.map(item => [item.candidateKey, item]))
    const allowedKeys = new Set(available.map(item => item.candidateKey))
    return stored.map(slot => {
      const candidate = candidateByKey.get(slot.candidateKey) || null
      if (!slot.locked && candidate && !allowedKeys.has(candidate.candidateKey)) return { ...slot, candidate: null }
      return { ...slot, candidate }
    })
  },
  render() {
    const rules = store.getHomeRules()
    this.setData({ rules, settings: store.getSettings() })
    const available = this.getCandidates({ rules })
    const slots = this.reconcileSlots(available)
    this.setData({
      slots,
      menuItems: store.getTodayMenu(),
      quickViews: this.data.quickOptions.map(value => ({ value, active: this.data.quickTags.includes(value) })),
      candidateCount: available.length,
      filterCount: countFilters(this.data.filters),
      ...filterChoices(this.data.filters),
      checkin: this.checkinView(),
      recentDishes: this.recentViews(),
      notice: available.length ? '' : '没有符合条件的菜，试试清空筛选'
    })
    if (available.length && slots.some(slot => !slot.locked && !slot.candidate)) this.rerollSlots()
  },
  rerollSlots(options) {
    const opts = options || {}
    const slots = this.data.slots.length ? this.data.slots : store.resizeHomeSlots(this.data.rules.count).slots
    const result = pick.rerollUnlocked(slots, this.getCandidates(), {
      todayText: checkinLib.today(),
      recentDays: this.data.rules.allowRepeat ? this.data.rules.recentDays : 0,
      random: opts.random
    })
    store.saveHomeSlots(result.slots)
    this.setData({
      slots: result.slots,
      menuItems: store.getTodayMenu(),
      candidateCount: this.getCandidates().length,
      notice: result.exhausted ? '可选菜品不足，已保留当前菜品；可放宽筛选后再试' : '',
      rolling: false
    })
    if (opts.vibrate && result.changedSlotIds.length && typeof wx.vibrateShort === 'function') wx.vibrateShort({ type: 'light' })
    return result
  },
  handlePick() {
    subscribe.topUpIfNeeded()
    if (this.data.rolling) return
    this.stopRolling()
    this.setData({ rolling: true })
    this.rollTimer = setTimeout(() => {
      this.rollTimer = null
      this.rerollSlots({ vibrate: true })
    }, 350)
  },
  stopRolling() {
    if (this.rollTimer) clearTimeout(this.rollTimer)
    this.rollTimer = null
    if (this.data.rolling) this.setData({ rolling: false })
  },
  onHide() {
    this.stopRolling()
  },
  onUnload() {
    this.stopRolling()
  },
  chooseEatMode(e) {
    const eatMode = e.currentTarget.dataset.mode
    if (!['home_cook', 'takeout', 'dine_in'].includes(eatMode)) return
    this.setData({ rules: store.saveHomeRules({ eatMode }) })
    this.render()
    this.rerollSlots()
  },
  toggleQuickTime() {
    this.setData({ quickTime: !this.data.quickTime })
    this.render()
    this.rerollSlots()
  },
  toggleQuickTag(e) {
    const value = e.currentTarget.dataset.value
    const current = this.data.quickTags
    this.setData({ quickTags: current.includes(value) ? current.filter(item => item !== value) : current.concat(value) })
    this.render()
    this.rerollSlots()
  },
  clearQuickFilters() {
    this.setData({ quickTime: false, quickTags: [] })
    this.render()
    this.rerollSlots()
  },
  toggleFilters() {
    this.setData({ filterOpen: !this.data.filterOpen })
  },
  chooseFilter(e) {
    const { type, value } = e.currentTarget.dataset
    const current = this.data.filters[type] || []
    const next = current.includes(value) ? current.filter(item => item !== value) : current.concat(value)
    this.applyFilters({ ...this.data.filters, [type]: next })
  },
  applyFilters(filters) {
    this.setData({ filters, filterCount: countFilters(filters), ...filterChoices(filters) })
    this.render()
    this.rerollSlots()
  },
  clearFilters() {
    this.setData({ filters: { meal: [], category: [], price: [] }, quickTags: [], quickTime: false })
    this.render()
    this.rerollSlots()
  },
  openSettings() {
    this.setData({
      settingsOpen: true,
      draftRules: { ...this.data.rules, avoidTags: this.data.rules.avoidTags.slice() },
      draftAvoidOptions: this.data.avoidOptions.map(value => ({ value, active: this.data.rules.avoidTags.includes(value) }))
    })
  },
  closeSettings() {
    this.setData({ settingsOpen: false, draftRules: null })
  },
  setDraftCount(e) {
    this.setData({ 'draftRules.count': Math.min(4, Math.max(1, Number(e.currentTarget.dataset.count) || 1)) })
  },
  toggleDraftAvoid(e) {
    const value = e.currentTarget.dataset.value
    const current = this.data.draftRules.avoidTags || []
    this.setData({
      'draftRules.avoidTags': current.includes(value) ? current.filter(item => item !== value) : current.concat(value),
      draftAvoidOptions: this.data.draftAvoidOptions.map(item => item.value === value ? { ...item, active: !item.active } : item)
    })
  },
  setDraftTime(e) {
    this.setData({ 'draftRules.maxCookTimeMin': Number(e.currentTarget.dataset.value) || 0 })
  },
  toggleDraftRecent() {
    this.setData({ 'draftRules.allowRepeat': !this.data.draftRules.allowRepeat, 'draftRules.recentDays': 7 })
  },
  saveHomeSettings() {
    const rules = store.saveHomeRules(this.data.draftRules)
    this.setData({ settingsOpen: false, draftRules: null, rules })
    this.render()
    this.rerollSlots()
  },
  toggleSlotLock(e) {
    const slot = this.data.slots.find(item => item.slotId === e.currentTarget.dataset.slotId)
    if (!slot || !slot.candidate) return
    const result = store.setHomeSlotLocked(slot.slotId, slot.candidate, 1)
    this.setData({
      slots: this.data.slots.map(item => item.slotId === slot.slotId ? { ...item, locked: result.locked } : item),
      menuItems: result.items
    })
    wx.showToast({ title: result.locked ? '已加入今日菜单' : '已移出今日菜单', icon: 'none' })
  },
  removeMenuItem(e) {
    const candidateKey = e.currentTarget.dataset.id
    const menuItems = store.removeTodayMenu(candidateKey)
    const stored = store.getHomeSlots()
    this.setData({
      menuItems,
      slots: this.data.slots.map(slot => {
        const saved = stored.find(item => item.slotId === slot.slotId)
        return saved ? { ...slot, locked: saved.locked } : slot
      })
    })
  },
  viewSlotDetail(e) {
    const slot = this.data.slots.find(item => item.slotId === e.currentTarget.dataset.slotId)
    const url = slot && candidatesLib.detailUrl(slot.candidate)
    if (url) wx.navigateTo({ url })
  },
  async confirmSlot(e) {
    const slot = this.data.slots.find(item => item.slotId === e.currentTarget.dataset.slotId)
    if (!slot || !slot.candidate) return
    subscribe.topUpIfNeeded()
    const candidate = slot.candidate
    if (candidate.sourceType === 'public') return this.viewSlotDetail(e)
    let dishId = candidate.dishId
    if (candidate.sourceType === 'recommend') {
      const result = await store.saveFromRecipe(candidate.id)
      dishId = result.dish ? result.dish.id : ''
      if (!dishId) return wx.showToast({ title: '收藏失败，再试一次', icon: 'none' })
    }
    const meal = this.data.filters.meal[0] || store.getSettings().defaultMeal || '午餐'
    wx.navigateTo({ url: `/pages/record-form/record-form?dishId=${dishId}&meal=${meal}` })
  },
  openShopping() {
    wx.switchTab({ url: '/pages/shopping-list/index' })
  },
  recentViews() {
    const settings = store.getSettings()
    const dishes = store.getDishes()
    const todayText = checkinLib.today()
    const dishMap = new Map(dishes.map(item => [item.id, item]))
    const seen = new Set()
    const list = []
    for (const record of store.getRecords()) {
      if (!record || !record.dishId || seen.has(record.dishId)) continue
      const dish = dishMap.get(record.dishId)
      if (!dish) continue
      seen.add(record.dishId)
      list.push({
        id: dish.id,
        name: dish.name,
        emoji: dish.emoji || '🍽️',
        agoText: shortAgo(record.date, todayText),
        mealText: record.mealType || settings.defaultMeal
      })
      if (list.length >= 6) break
    }
    return list
  },
  quickLog(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    const meal = this.data.filters.meal[0] || store.getSettings().defaultMeal || '午餐'
    wx.navigateTo({ url: `/pages/record-form/record-form?dishId=${id}&meal=${encodeURIComponent(meal)}&date=${checkinLib.today()}` })
  },
  checkinView() {
    const info = checkinLib.overview(store.getCheckins())
    let sub = '记一餐、记心情，十秒搞定'
    if (info.checkedToday) sub = `连续签到 ${info.streak} 天`
    else if (info.streak) sub = `昨天签过 · 连续 ${info.streak} 天，别断哦`
    else if (info.total) sub = '今天签一下，接着记'
    return {
      emoji: info.checkedToday ? info.todayMood.emoji : '🌤️',
      icon: info.checkedToday ? info.todayMood.icon : '',
      checked: info.checkedToday,
      title: info.checkedToday ? `今天已签到 · ${info.todayMood.label}` : '今天还没签到',
      sub
    }
  },
  openCheckin() {
    subscribe.topUpIfNeeded()
    const url = this.data.checkin.checked ? '/pages/checkins/checkins' : `/pages/checkin-form/checkin-form?date=${checkinLib.today()}`
    wx.navigateTo({ url })
  },
  noop() {}
})
