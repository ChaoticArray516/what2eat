const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const { resolve } = require('node:path')

const root = resolve(__dirname, '../..')
const store = require('../../utils/store')
const recipes = require('../../utils/recipes')
const recipe = recipes.RECIPES[0]
const storage = new Map([['wte_dishes_v1', []]])
let lastUrl = ''
let lastToast = ''
global.wx = {
  getStorageSync: key => storage.get(key),
  setStorageSync: (key, value) => storage.set(key, structuredClone(value)),
  removeStorageSync: key => storage.delete(key),
  navigateTo: ({ url }) => { lastUrl = url },
  showToast: ({ title }) => { lastToast = title },
  showLoading() {},
  hideLoading() {}
}
global.getApp = () => ({ globalData: {} })
require('../../utils/subscribe').topUpIfNeeded = () => {}
store.syncThen = () => {}
let config
global.Page = value => { config = value }
function mount(path) {
  delete require.cache[require.resolve(path)]
  require(path)
  return { ...config, data: structuredClone(config.data), setData(patch) { Object.assign(this.data, patch) } }
}

async function main() {
  const home = mount('../../pages/index/index')
  home.data.source = 'recommend'
  home.data.filters.meal = ['早餐']
  const result = { ...recipe, __recommend: true }
  home.data.dish = home.formatDish(result)
  assert.equal(home.data.dish.starred, false)
  home.confirmDish()
  assert.equal(store.getDishes().length, 0, '打开表单不应收藏')
  const params = Object.fromEntries(new URLSearchParams(lastUrl.split('?')[1]))
  assert.equal(params.recipeId, recipe.id)
  const form = mount('../../pages/record-form/record-form')
  form.onLoad(params)
  form.onShow()
  assert.equal(form.data.dishName, recipe.name)
  assert.equal(form.data.mealType, '早餐')
  const setTimeoutBefore = global.setTimeout
  global.setTimeout = () => 0
  try { await form.save() } finally { global.setTimeout = setTimeoutBefore }
  assert.equal(store.getDishes().length, 0, '保存记录不应收藏')
  const record = store.getRecords()[0]
  assert.equal(record.dishId, recipe.id)
  assert.equal(record.dishName, recipe.name)
  assert.equal(record.dishEmoji, recipe.emoji)
  assert.equal(home.formatDish(result).eatCount, 1)
  const recent = home.recentViews()[0]
  assert.equal(recent.recipeId, recipe.id)
  home.quickLog({ currentTarget: { dataset: recent } })
  assert.equal(new URLSearchParams(lastUrl.split('?')[1]).get('recipeId'), recipe.id)

  home.data.filters.meal = []
  store.saveHomePick(recipe.id)
  await Promise.all([home.toggleFavorite(), home.toggleFavorite()])
  const favorite = store.getDishes()[0]
  assert.equal(favorite.fromRecipe, recipe.id)
  assert.equal(store.getDishes().length, 1)
  assert.equal(home.data.dish.starred, true)
  home.settleDish()
  assert.equal(home.data.dish.id, recipe.id, '收藏后不应换菜')
  const reopened = mount('../../pages/index/index')
  reopened.data.source = 'recommend'
  reopened.settleDish()
  assert.equal(reopened.data.dish.starred, true, '重新进入后保留已收藏状态')
  home.confirmDish()
  assert.equal(new URLSearchParams(lastUrl.split('?')[1]).get('dishId'), favorite.id)
  await home.toggleFavorite()
  assert.equal(home.data.dish.id, recipe.id)
  assert.equal(home.data.dish.starred, false)
  assert.equal(store.getDishes().length, 0)
  assert.equal(store.getRecord(record.id).dishName, recipe.name, '取消收藏不能删除用餐记录')
  form.onLoad({ id: record.id })
  assert.equal(form.data.dishName, recipe.name, '无收藏的旧记录仍可编辑')
  const manual = await store.saveDish({ name: recipe.name })
  await home.toggleFavorite()
  assert.ok(store.getDish(manual.id), '不能删除手动添加的同名菜')
  assert.equal(home.data.dish.starred, false)
  assert.equal(lastToast, '菜谱里已有同名菜')

  home.data.source = 'mine'
  home.data.dish = home.formatDish(manual)
  assert.equal(home.data.dish.starred, false)
  await home.toggleFavorite()
  assert.equal(home.data.dish.starred, true, '自己的菜也可以加星标')
  assert.equal(store.getDish(manual.id).starred, true)
  await home.toggleFavorite()
  assert.equal(home.data.dish.starred, false)
  assert.ok(store.getDish(manual.id), '取消手建菜星标不能删除菜品')

  const wxml = readFileSync(resolve(root, 'pages/index/index.wxml'), 'utf8')
  const starButton = wxml.match(/<button[^>]*class="favorite-btn"[^>]*>/)?.[0] || ''
  assert.doesNotMatch(starButton, /wx:if/)
  assert.match(starButton, /hover-class="none"/)
  const wxss = readFileSync(resolve(root, 'pages/index/index.wxss'), 'utf8')
  assert.doesNotMatch(wxss, /favorite-btn-pressed/)
  assert.match(starButton, /bindtap="toggleFavorite"/)
  assert.match(wxml, /记录这一餐/)
  assert.doesNotMatch(wxml, /收藏并记录这一餐|来自推荐菜谱/)
  await testDrawHistory()
  await testMyDishesRemoval()
  await store.flushCloudQueue()
  console.log('首页收藏、记录及随机历史：回归通过')
}

async function testDrawHistory() {
  const dates = require('../../utils/checkin')
  const savedToday = dates.today
  const originalSetTimeout = global.setTimeout
  const originalClearTimeout = global.clearTimeout
  const timers = new Map()
  let nextTimer = 0
  global.setTimeout = fn => { timers.set(++nextTimer, fn); return nextTimer }
  global.clearTimeout = id => timers.delete(id)
  const flush = () => {
    while (timers.size) {
      const [id, fn] = timers.entries().next().value
      timers.delete(id)
      fn()
    }
  }
  try {
    dates.today = () => '2026-12-17'
    const page = mount('../../pages/index/index')
    page.render()
    assert.equal(page.data.remainingDraws, 10)
    assert.equal(page.data.drawHistory.length, 0, '初始卡片不计入点击记录')
    const meal = page.currentMeal()
    page.handlePick()
    flush()
    const first = page.data.dish
    const normalCandidates = page.getCandidates
    page.getCandidates = () => [{ ...first, id: 'alternate-id', name: ` ${first.name} ` }]
    page.handlePick()
    assert.equal(timers.size, 0, '同名菜换 ID 后也不能重抽')
    assert.equal(page.data.remainingDraws, 9)
    page.getCandidates = normalCandidates
    page.data.source = 'recommend'
    for (let i = 1; i < 10; i++) {
      page.handlePick()
      page.handlePick()
      flush()
      assert.equal(page.data.remainingDraws, 9 - i)
      assert.equal(page.data.drawHistory.length, i + 1)
      assert.equal(page.data.drawLimitOpen, i === 9)
    }
    assert.equal(new Set(page.data.drawHistory.map(item => store.nameKey(item.name))).size, 10)
    page.viewDetail()
    const detailParams = Object.fromEntries(new URLSearchParams(lastUrl.split('?')[1]))
    assert.equal(detailParams.recipeId, page.data.dish.id)
    const detail = mount('../../pages/dish-detail/dish-detail')
    detail.onLoad(detailParams)
    detail.render()
    assert.equal(detail.data.dish.name, page.data.dish.name)
    assert.equal(detail.data.readOnly, true)
    detail.eat()
    assert.equal(new URLSearchParams(lastUrl.split('?')[1]).get('recipeId'), detailParams.recipeId)
    page.closeDrawLimit()
    assert.equal(page.data.drawLimitOpen, false)
    page.handlePick()
    assert.equal(timers.size, 0, '用完不能开始第 11 次')
    assert.equal(page.data.remainingDraws, 0)
    page.openDrawHistory()
    assert.equal(page.data.historyOpen, true)
    assert.equal(page.data.drawLimitOpen, false)
    page.selectDrawHistory({ currentTarget: { dataset: { index: 0 } } })
    assert.equal(page.data.historyOpen, false)
    assert.equal(page.data.dish.id, page.data.drawHistory[0].id)
    const reopened = mount('../../pages/index/index')
    reopened.render()
    assert.equal(reopened.data.remainingDraws, 0, '重新进首页不能重置本餐')
    assert.equal(reopened.data.drawHistory.length, 10)
    const other = store.MEALS.find(item => item !== meal)
    assert.ok(other)
    page.applyFilters({ ...page.data.filters, meal: [other] })
    assert.equal(page.data.remainingDraws, 10, '换餐次有独立额度')
    const getCandidates = page.getCandidates
    page.getCandidates = () => []
    page.handlePick()
    assert.equal(page.data.remainingDraws, 10, '无候选时不扣次数')
    assert.equal(page.data.drawHistory.length, 0)
    page.getCandidates = getCandidates
    assert.equal(store.getHomeDraws(dates.today(), meal).length, 10)
    dates.today = () => '2026-12-18'
    reopened.render()
    assert.equal(reopened.data.remainingDraws, 10, '跨日恢复默认次数')
    const wxml = readFileSync(resolve(root, 'pages/index/index.wxml'), 'utf8')
    assert.match(wxml, /class="food-emoji food-detail-entry"[^>]*bindtap="viewDetail"/)
    assert.match(wxml, /bindtap="viewDetail">查看详情/)
    assert.match(wxml, /class="draw-menu-icon"/)
    assert.match(wxml, /<text>抽到的菜品<\/text>/)
    assert.match(wxml, /本餐随机次数已耗尽/)
    assert.match(wxml, /bindtap="closeDrawLimit">知道啦/)
    assert.match(wxml, /bindtap="openDrawHistory">查看刚才的菜品/)
  } finally {
    global.setTimeout = originalSetTimeout
    global.clearTimeout = originalClearTimeout
    dates.today = savedToday
  }
}
async function testMyDishesRemoval() {
  const favoriteRecipe = recipes.RECIPES.find(item => !store.isRecipeOwned(item, store.ownedRecipeKeys()))
  const home = mount('../../pages/index/index')
  home.data.source = 'recommend'
  home.data.dish = home.formatDish({ ...favoriteRecipe, __recommend: true })
  await home.toggleFavorite()
  const dish = store.getRecipeFavorite(favoriteRecipe.id)
  assert.ok(dish)
  const meal = await store.saveRecord({ dishId: dish.id, dishName: dish.name, date: '2026-12-17' })
  const page = mount('../../pages/dishes/dishes')
  page.refresh()
  assert.ok(page.data.dishes.some(item => item.id === dish.id), '首页收藏应进入我的菜谱')
  const tap = id => ({ currentTarget: { dataset: { id } } })
  page.requestRemoveFavorite(tap(dish.id))
  assert.equal(page.data.removeTarget.id, dish.id)
  page.closeRemoveFavorite()
  assert.equal(page.data.removeTarget, null)
  assert.ok(store.getDish(dish.id), '点否不删除')
  page.requestRemoveFavorite(tap(dish.id))
  await page.confirmRemoveFavorite()
  assert.equal(store.getDish(dish.id), undefined)
  assert.ok(store.getRecord(meal.id), '删除个人条目后保留用餐记录')
  assert.ok(recipes.getRecipe(favoriteRecipe.id), '推荐原条目不受影响')
  await page.requestRemoveFavorite(tap(favoriteRecipe.id))
  assert.equal(page.data.removeTarget, null, '推荐库 ID 不能直接触发删除')
  const first = await store.saveDish({ name: '本机提示测试甲' })
  const second = await store.saveDish({ name: '本机提示测试乙' })
  page.requestRemoveFavorite(tap(first.id))
  page.changeRemovePrompt({ detail: { value: ['skip'] } })
  page.closeRemoveFavorite()
  assert.ok(store.getDish(first.id), '勾选后点否不删除当前条目')
  const reopened = mount('../../pages/dishes/dishes')
  reopened.data.tab = 'recommend'
  await reopened.requestRemoveFavorite(tap(second.id))
  assert.ok(store.getDish(second.id), '推荐标签页不能删除个人菜')
  reopened.data.tab = 'mine'
  await reopened.requestRemoveFavorite(tap(second.id))
  assert.equal(reopened.data.removeTarget, null)
  assert.equal(store.getDish(second.id), undefined, '之后在我的菜谱点击直接移除')
  const profile = mount('../../pages/profile/profile')
  profile.changeMyDishRemoveConfirm({ detail: { value: true } })
  assert.equal(profile.data.myDishRemoveConfirm, true)
  assert.equal(store.skipsMyDishRemoveConfirm(), false)
  reopened.requestRemoveFavorite(tap(first.id))
  assert.equal(reopened.data.removeTarget.id, first.id, '系统设置开启后恢复确认弹窗')
  reopened.closeRemoveFavorite()
  profile.changeMyDishRemoveConfirm({ detail: { value: false } })
  assert.equal(profile.data.myDishRemoveConfirm, false)
  assert.equal(store.skipsMyDishRemoveConfirm(), true)
  profile.changeMyDishRemoveConfirm({ detail: { value: true } })
  const profileWxml = readFileSync(resolve(root, 'pages/profile/profile.wxml'), 'utf8')
  assert.match(profileWxml, /系统设置[\s\S]*?bindchange="changeMyDishRemoveConfirm"/)
  const wxml = readFileSync(resolve(root, 'pages/dishes/dishes.wxml'), 'utf8')
  assert.match(wxml, /class="dish-favorite"[^>]*catchtap="requestRemoveFavorite"/)
  assert.match(wxml, /favorite-filled\.png/)
}
main().catch(error => { console.error(error); process.exitCode = 1 })
