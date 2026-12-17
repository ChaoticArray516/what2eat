const store = require('../../utils/store')
const tabbar = require('../../utils/tabbar')
const repository = require('../../utils/recipe_repository')
const shopping = require('../../utils/shopping')
const { clampServings } = require('../../utils/recipe_scale')
const shoppingReminder = require('../../utils/shopping_reminder')

Page({
  data: {
    items: [],
    groups: [],
    displayGroups: [],
    pantryGroup: { aisle: '常备调料', items: [] },
    pantryCollapsed: true,
    legend: [],
    empty: true,
    status: 'idle',
    loadErrors: [],
    loadErrorPreview: [],
    hiddenErrorCount: 0,
    missingItems: [],
    missingText: '',
    activeCandidateKey: '',
    tabbar: tabbar.create(1)
  },
  onShow() {
    this.refresh()
    return this.loadShoppingData()
  },
  refresh() {
    const items = store.getTodayMenu()
    this.setData({ items, empty: items.length === 0 })
  },
  async loadOne(item) {
    if (item.sourceType === 'public') {
      try {
        const result = await repository.getRecipeDetail(item.recipeId)
        return { recipe: result.recipe }
      } catch (error) {
        return { error: { candidateKey: item.candidateKey, name: item.name, message: '菜谱加载失败，可重试' } }
      }
    }
    const dish = item.dishId ? store.getDish(item.dishId) : null
    if (dish && Array.isArray(dish.ingredients) && dish.ingredients.length) {
      return { recipe: { ...dish, recipeId: item.dishId || item.candidateKey, name: item.name } }
    }
    return { missing: { candidateKey: item.candidateKey, name: item.name } }
  },
  async loadShoppingData() {
    const generation = (this.loadGeneration || 0) + 1
    this.loadGeneration = generation
    const menuItems = store.getTodayMenu()
    if (!menuItems.length) {
      this.loadedRecipes = []
      this.setData({ items: [], groups: [], displayGroups: [], pantryGroup: { aisle: '常备调料', items: [] }, legend: [], empty: true, status: 'ready', loadErrors: [], loadErrorPreview: [], hiddenErrorCount: 0, missingItems: [], missingText: '' })
      return
    }
    this.setData({ items: menuItems, empty: false, status: 'loading', loadErrors: [], missingItems: [] })
    const results = await Promise.all(menuItems.map(item => this.loadOne(item)))
    if (generation !== this.loadGeneration) return

    const recipes = []
    const loadErrors = []
    const missingItems = []
    results.forEach(result => {
      if (result.recipe) recipes.push(result.recipe)
      if (result.error) loadErrors.push(result.error)
      if (result.missing) missingItems.push(result.missing)
    })
    this.loadedRecipes = recipes
    this.setData({
      status: 'ready',
      loadErrors,
      loadErrorPreview: loadErrors.slice(0, 3),
      hiddenErrorCount: Math.max(0, loadErrors.length - 3),
      missingItems,
      missingText: missingItems.map(item => item.name).join('、'),
      legend: shopping.buildSourceLegend(menuItems)
    })
    this.recomputeGroups()
  },
  recomputeGroups() {
    const menuItems = store.getTodayMenu()
    const servingsMap = Object.fromEntries(menuItems.map(item => [item.recipeId || item.dishId, item.servings]))
    const groups = shopping.mergeIngredients(this.loadedRecipes || [], servingsMap, {
      menuItems,
      ownedIds: store.getShoppingOwned()
    })
    const active = this.data.activeCandidateKey
    const visibleGroups = groups.map(group => ({
      ...group,
      items: group.items.map(item => ({
        ...item,
        highlighted: Boolean(active) && item.sources.some(source => source.candidateKey === active),
        dimmed: Boolean(active) && !item.sources.some(source => source.candidateKey === active)
      }))
    }))
    const pantryItems = visibleGroups.flatMap(group => group.items).filter(item => item.pantry)
    const displayGroups = visibleGroups.map(group => ({
      ...group,
      items: group.items.filter(item => !item.pantry)
    })).filter(group => group.items.length)
    this.setData({
      groups: visibleGroups,
      displayGroups,
      pantryGroup: { aisle: '常备调料', items: pantryItems },
      legend: shopping.buildSourceLegend(menuItems).map(item => ({ ...item, active: item.candidateKey === active })),
      items: menuItems
    })
  },
  togglePantry() {
    this.setData({ pantryCollapsed: !this.data.pantryCollapsed })
  },
  async adjustServings(e) {
    const id = e.currentTarget.dataset.id
    const delta = Number(e.currentTarget.dataset.delta) || 0
    const item = store.getTodayMenu().find(value => value.candidateKey === id || value.recipeId === id || value.dishId === id)
    if (!item || !delta) return
    store.updateTodayMenuServings(id, clampServings(item.servings + delta, item.servings))
    this.refresh()
    await this.loadShoppingData()
  },
  toggleOwned(e) {
    store.toggleShoppingOwned(e.currentTarget.dataset.id)
    this.recomputeGroups()
  },
  toggleLegend(e) {
    const id = e.currentTarget.dataset.id
    this.setData({ activeCandidateKey: this.data.activeCandidateKey === id ? '' : id })
    this.recomputeGroups()
  },
  copyPending() {
    const text = shopping.formatShoppingText(this.data.groups, store.getShoppingOwned())
    if (!text) return wx.showToast({ title: '没有需要复制的待买项', icon: 'none' })
    wx.setClipboardData({
      data: text,
      success: () => wx.showToast({ title: '已复制待买清单', icon: 'none' })
    })
  },
  async removeItem(e) {
    store.removeTodayMenu(e.currentTarget.dataset.id)
    this.refresh()
    await this.loadShoppingData()
  },
  retry() {
    return this.loadShoppingData()
  },
  openReminder() {
    const draft = shoppingReminder.saveDraft({ items: this.data.items, groups: this.data.groups })
    if (!draft) {
      wx.showToast({ title: this.data.items.length ? '暂时无法创建提醒，请重试' : '请先锁定想做的菜', icon: 'none' })
      return
    }
    wx.navigateTo({ url: '/pages/reminder-form/reminder-form?from=shopping' })
  },
  onShareAppMessage() {
    return { title: '偏食记 · 备菜清单', path: '/pages/shopping-list/index' }
  },
  onTabTap(e) {
    tabbar.go(e)
  }
})
