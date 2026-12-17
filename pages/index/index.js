const store = require('../../utils/store')
const checkinLib = require('../../utils/checkin')
const pick = require('../../utils/pick')
const subscribe = require('../../utils/subscribe')
const tabbar = require('../../utils/tabbar')
const recipes = require('../../utils/recipes')

/**
 * 筛选项总数：四个维度都是数组，空数组不算数。
 * 以前是数「有几个维度非空」，多选之后那样数不准 —— 选了中餐+日料也只算 1。
 */
function countFilters(filters) {
  return Object.keys(filters || {}).reduce((sum, key) => sum + (filters[key] || []).length, 0)
}

/**
 * 四维筛选：餐次 / 分类 / 用餐方式 / 预算。某一维是空数组就表示那一维不限。
 * 抽成函数是因为推荐菜也要过同一套条件 —— 以前这段逻辑只作用在自己的菜谱上。
 * 「小吃」那条例外见下面 getCandidates 的注释。
 */
function matchFilters(dish, meals, categoryList, eatTypeList, priceList) {
  if (!dish) return false
  if (
    meals.length &&
    !meals.some(
      name => (dish.mealTypes || []).includes(name) || (name === '小吃' && store.dishCategories(dish).includes('小吃'))
    )
  )
    return false
  if (categoryList.length && !categoryList.some(name => store.dishCategories(dish).includes(name))) return false
  if (eatTypeList.length && !eatTypeList.some(name => (dish.eatTypes || []).includes(name))) return false
  if (priceList.length && !priceList.includes(dish.price)) return false
  return true
}

/** 四组筛选项的高亮标记，wxml 直接读 item.active，省得模板里做数组查找 */
function filterChoices(filters) {
  const build = (list, selected) => list.map(value => ({ value, active: (selected || []).includes(value) }))
  return {
    mealChoices: build(store.MEALS, filters.meal),
    categoryChoices: build(store.CATEGORIES, filters.category),
    eatTypeChoices: build(store.EAT_TYPES, filters.eatType),
    priceChoices: build(store.PRICES, filters.price)
  }
}

function daysAgo(dateText) {
  if (!dateText) return '还没吃过'
  const day = 24 * 60 * 60 * 1000
  const diff = Math.max(
    0,
    Math.floor((new Date().setHours(0, 0, 0, 0) - new Date(`${dateText}T00:00:00`).getTime()) / day)
  )
  if (diff === 0) return '今天吃过'
  if (diff === 1) return '昨天吃过'
  return `${diff} 天前吃过`
}

/** chip 上的短文案：位置小，「3 天前」比「3 天前吃过」省一半宽 */
function shortAgo(dateText, todayText) {
  if (!dateText) return ''
  const diff = pick.daysSince(dateText, todayText)
  if (diff === 0) return '今天'
  if (diff === 1) return '昨天'
  if (diff < 30) return `${diff} 天前`
  return `${Math.floor(diff / 30)} 个月前`
}

/** 彩带配色：跟首页的暖色调对齐，掺一点草绿 */
const CONFETTI_COLORS = ['#E85D3F', '#F0906E', '#E3A228', '#F2C14E', '#C84832', '#A8C69F']
/**
 * 生成一次「撕开礼品袋」的彩带碎片：全部从菜品中心出发，向四周迸射。
 * 方向只能是 d1~d12 这 12 个样式表里的 keyframes——Skyline 下内联 animation-*
 * （哪怕只写 animation-delay）会让整条动画不播，踩过；所以只在内联里放位置、尺寸、颜色。
 */
function confettiPieces(count) {
  const total = count || 22
  const pieces = []
  for (let i = 0; i < total; i++) {
    pieces.push({
      id: `c${i}_${Math.random().toString(36).slice(2, 7)}`,
      dir: Math.floor(Math.random() * 12) + 1,
      px: Number((50 + (Math.random() * 6 - 3)).toFixed(1)),
      py: Math.round(168 + (Math.random() * 18 - 9)),
      color: CONFETTI_COLORS[Math.floor(Math.random() * CONFETTI_COLORS.length)],
      w: Math.round(11 + Math.random() * 8),
      h: Math.round(18 + Math.random() * 16),
      radius: Math.random() < 0.45 ? 999 : 3
    })
  }
  return pieces
}

Page({
  data: {
    dish: null,
    remainingDraws: store.HOME_DRAW_LIMIT,
    drawHistory: [],
    favoriteDraws: [],
    otherDraws: [],
    historyOpen: false,
    drawLimitOpen: false,
    filterOpen: false,
    rolling: false,
    burst: false,
    confetti: [],
    // 最近吃过的那几道：首页的「一键再记一次」入口，把记一餐从 5 步压到 2 步
    recentDishes: [],
    // 四个维度都是数组，同一维里可以选多项（「中餐 + 日料」都算）
    filters: { meal: [], category: [], eatType: [], price: [] },
    // 选项带 active 标记交给 wxml 直接读，跟菜品表单同一套写法
    mealChoices: [],
    categoryChoices: [],
    eatTypeChoices: [],
    priceChoices: [],
    // 候选范围：mine 只在自己的菜谱里抽，recommend 只在推荐库里抽，all 混在一起
    source: 'mine',
    sourceOptions: [
      { key: 'mine', label: '我的菜谱' },
      { key: 'recommend', label: '推荐菜谱' },
      { key: 'all', label: '两个都算' }
    ],
    filterCount: 0,
    // 「开始随机选」按钮上的数字：按当前筛选真正能抽到的菜有几道
    candidateCount: 0,
    checkin: { emoji: '🌤️', checked: false, title: '今天还没签到', sub: '记一餐、记心情，十秒搞定' },
    tabbar: tabbar.create(0)
  },
  onTabTap(e) {
    tabbar.go(e)
  },
  /**
   * 微信右上角菜单里的「转发给朋友」和「复制链接」共用一个开关：页面只要没定义
   * onShareAppMessage，这两个按钮就一起是灰的。之前只有报告页定义了，所以首页复制不出
   * 链接，贴图那边也就没法粘小程序链接。
   * path 一律指首页 —— 记录页和我的页是个人数据页，别人点开全是空的。
   */
  onShareAppMessage() {
    return { title: '偏食记 · 帮我决定这一顿', path: '/pages/index/index' }
  },
  /**
   * 分享到朋友圈。这一项只能带 query，改不了落地页 —— 从哪页分享出去，别人点开就是哪页。
   * 所以只给内容页加（首页 / 菜谱 / 报告）；记录页和「我的」页是个人数据，
   * 分享了别人点开也是一片空白，那两页不定义，菜单里「分享到朋友圈」自然置灰。
   */
  onShareTimeline() {
    return { title: '偏食记 · 帮我决定这一顿' }
  },
  onShow() {
    // 先把本地缓存画出来，切 tab 不再等云端往返
    this.render()
    this.scheduleDrawReset()
    // 顺手探一下「总是保持以上选择」的勾选状态：静默补推送额度靠它做判据，
    // 放 onShow 是因为这里不挑手势，塞进 tap 会把订阅调用挤出点击窗口
    subscribe.refreshState()
    store.syncThen(() => this.render())
  },
  currentMeal(filters = this.data.filters, settings = store.getSettings()) {
    return (filters.meal || [])[0] || settings.defaultMeal || '午餐'
  },
  homeDrawWindow() {
    return store.getHomeDrawWindow()
  },
  scheduleDrawReset() {
    this.stopDrawReset()
    const { next } = this.homeDrawWindow()
    this.drawResetTimer = setTimeout(() => {
      this.drawResetTimer = null
      this.refreshDrawWindow()
      this.scheduleDrawReset()
    }, Math.max(1, next - Date.now()))
  },
  stopDrawReset() {
    if (this.drawResetTimer != null) clearTimeout(this.drawResetTimer)
    this.drawResetTimer = null
  },
  refreshDrawWindow(start = this.homeDrawWindow().start) {
    const changed = this.drawWindowStart !== start
    this.drawWindowStart = start
    if (changed) {
      store.clearExpiredHomeDraws(start)
      this.stopRolling()
      this.setData({ historySelection: false, drawLimitOpen: false })
    }
    const entries = store.getHomeDraws(start)
    this.setData(this.drawView(entries))
    return entries
  },
  drawView(entries) {
    const favoriteDraws = []
    const otherDraws = []
    entries.forEach((entry, index) => {
      const owned = entry.recommend ? store.getRecipeFavorite(entry.id) : store.getDish(entry.id)
      const starred = entry.starredThisWindow && owned && (entry.recommend || owned.starred)
      ;(starred ? favoriteDraws : otherDraws).push({ ...entry, historyIndex: index })
    })
    return { remainingDraws: store.HOME_DRAW_LIMIT - entries.length, drawHistory: entries, favoriteDraws, otherDraws }
  },
  openDrawHistory() {
    this.refreshDrawWindow()
    this.setData({ drawLimitOpen: false, historyOpen: true })
  },
  closeDrawHistory() {
    this.setData({ historyOpen: false })
  },
  closeDrawLimit() {
    this.setData({ drawLimitOpen: false })
  },
  keepDrawOverlay() {},
  resolveDrawEntry(entry) {
    if (!entry) return null
    if (!entry.recommend) return store.getDish(entry.id)
    const recipe = recipes.getRecipe(entry.id)
    return recipe ? { ...recipe, __recommend: true } : null
  },
  selectDrawHistory(e) {
    const visibleStart = this.drawWindowStart
    this.refreshDrawWindow()
    if (visibleStart !== this.drawWindowStart) return
    const entry = this.data.drawHistory[Number(e.currentTarget.dataset.index)]
    if (!entry) return
    const dish = this.resolveDrawEntry(entry)
    if (!dish) return wx.showToast({ title: '这道菜已不可用', icon: 'none' })
    store.saveHomePick(dish.id)
    this.setData({ dish: this.formatDish(dish), historyOpen: false, historySelection: true })
  },
  /** 刷新设置与签到条，再让菜品落在「记住的那道」上 */
  render() {
    // 一次 render 里每份数据只反序列化一次，往下传。
    // 以前是 getSettings ×2、getDishes ×2、getRecords ×1、getCheckins ×1，
    // 数据攒到几千条之后切一次 tab 就有明显的黏手感
    const settings = store.getSettings()
    const dishes = store.getDishes()
    const records = store.getRecords()
    const filters = this.data.filters
    this.refreshDrawWindow()
    this.setData({
      settings,
      filters,
      filterCount: countFilters(filters),
      candidateCount: this.getCandidates({ dishes }).length,
      ...filterChoices(filters),
      checkin: this.checkinView(),
      recentDishes: this.recentViews(dishes, records, settings)
    })
    this.settleDish(dishes)
  },
  /**
   * 最近吃过的 6 道，按记录时间倒序去重。
   * 记录本身是日期倒序的，扫到第六个不同的菜就停——不用给整份记录排序。
   * 六道刚好铺两行（每行三个），再多就顶到屏幕外了。
   */
  recentViews(inputDishes, inputRecords, inputSettings) {
    // 参数由 render 传进来；单独调用（比如测试）时自己读
    const settings = inputSettings || store.getSettings()
    const dishes = inputDishes || store.getDishes()
    const records = inputRecords || store.getRecords()
    const todayText = checkinLib.today()
    const dishMap = new Map(dishes.map(item => [item.id, item]))
    const favoriteMap = new Map(dishes.filter(item => item.fromRecipe).map(item => [item.fromRecipe, item]))
    const seen = new Set()
    const list = []
    for (const record of records) {
      if (!record || !record.dishId) continue
      const recipe = recipes.getRecipe(record.recipeId || record.dishId)
      const dish = dishMap.get(record.dishId) || (recipe && favoriteMap.get(recipe.id))
      if (!dish && !recipe) continue
      const key = (recipe && recipe.id) || dish.fromRecipe || dish.id
      if (seen.has(key)) continue
      seen.add(key)
      list.push({
        id: dish ? dish.id : recipe.id,
        recipeId: dish ? '' : recipe.id,
        name: dish ? dish.name : record.dishName || recipe.name,
        emoji: (dish ? dish.emoji : record.dishEmoji || recipe.emoji) || '🍽️',
        agoText: shortAgo(record.date, todayText),
        mealText: record.mealType || settings.defaultMeal
      })
      if (list.length >= 6) break
    }
    return list
  },
  /** 点「最近吃过」里的一道：直接进记录页，菜品 / 餐次 / 日期都预填好 */
  quickLog(e) {
    const { id, recipeId } = e.currentTarget.dataset
    if (!id) return
    const meal = (this.data.filters.meal || [])[0] || store.getSettings().defaultMeal || '午餐'
    const target = recipeId ? `recipeId=${encodeURIComponent(recipeId)}` : `dishId=${encodeURIComponent(id)}`
    wx.navigateTo({
      url: `/pages/record-form/record-form?${target}&meal=${encodeURIComponent(meal)}&date=${checkinLib.today()}`
    })
  },
  /**
   * 菜品只在两种情况下换：点「开始随机选」，或者记住的那道彻底不可用
   * （被删、被停用、或不符合当前筛选条件）。
   * 重进首页、切 tab、云同步回来都不换；刚把它记成吃过也不换——
   * 「避开最近吃过」只约束抽签，卡片上本来就有「今天吃过」。
   */
  settleDish(inputDishes) {
    // 摇骰子动画期间别插一脚，等它自己落定
    if (this.data.rolling) return
    if (this.data.historySelection && this.data.dish) {
      const dish = this.data.dish
      const source = dish.recommend ? recipes.getRecipe(dish.id) : store.getDish(dish.id)
      if (source) return this.setData({ dish: this.formatDish({ ...source, __recommend: dish.recommend }) })
      this.setData({ historySelection: false })
    }
    const wantedId = this.data.dish ? this.data.dish.id : store.getHomePick()
    // 菜库由 render 传进来，抽签与找菜共用同一份
    const dishes = inputDishes || store.getDishes()
    const keptPool = this.getCandidates({ ignoreRecent: true, dishes, keepRecipeId: wantedId })
    const kept = keptPool.find(item => item.id === wantedId)
    if (!kept) {
      // 次数耗尽后切筛选或重进页面都不能触发免费重抽。
      if (this.data.remainingDraws === 0) {
        const prior = this.resolveDrawEntry(this.data.drawHistory[this.data.drawHistory.length - 1])
        return this.setData({ dish: prior ? this.formatDish(prior) : null })
      }
      return this.pick({ dishes })
    }
    // 还是同一道菜，但从库里重取一次：评分 / 吃过次数可能被别的页面改过
    this.setData({ dish: this.formatDish(kept), rolling: false })
  },
  /** 落定一道菜并记住它，下次进首页还显示这道；celebrate=true 时放一次彩带 */
  landDish(list, options) {
    if (!list.length) return this.setData({ dish: null, rolling: false })
    let pool = list
    if (list.length > 1 && this.data.dish) {
      const others = list.filter(item => item.id !== this.data.dish.id)
      if (others.length) pool = others
    }
    // 按权重抽：评分高、久没吃的更容易中；「允许重复」时最近吃过的降权而非直接入选
    const settings = store.getSettings()
    const result = pick.pickWeighted(pool, checkinLib.today(), { recentDays: Number(settings.recentDays) || 0 })
    if (!result) return this.setData({ dish: null, rolling: false })
    if (options && options.draw) {
      try {
        const start = this.homeDrawWindow().start
        if (start !== options.draw.start) return this.refreshDrawWindow(start)
        const entries = store.appendHomeDraw(start, result)
        if (!entries) return this.setData({ rolling: false, rollingDish: null, drawLimitOpen: true })
        this.setData({ ...this.drawView(entries), drawLimitOpen: entries.length === store.HOME_DRAW_LIMIT })
      } catch (error) {
        console.error('保存随机结果失败', error)
        this.setData({ rolling: false, rollingDish: null })
        return wx.showToast({ title: '未能记录这次随机，请重试', icon: 'none' })
      }
    }
    store.saveHomePick(result.id)
    const celebrate = Boolean(options && options.celebrate)
    this.setData({
      dish: this.formatDish(result),
      rolling: false,
      rollingDish: null,
      historySelection: false,
      burst: celebrate,
      confetti: celebrate ? confettiPieces() : []
    })
    if (celebrate) this.scheduleBurstEnd()
  },
  /** 彩带放完就撤节点，别让一堆全透明碎片一直挂在树上 */
  scheduleBurstEnd() {
    if (this.burstTimer) clearTimeout(this.burstTimer)
    this.burstTimer = setTimeout(() => {
      this.burstTimer = null
      this.setData({ burst: false })
    }, 1300)
  },
  /** 首页顶部的签到提示条 */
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
  /**
   * 顶部签到条：按「今天签没签」分流。
   * 已经签了就没必要再进表单，直接去看记录（列表页里点某天还能回头改）；
   * 没签就直接进今天那张表单，少一步。
   */
  openCheckin() {
    // 顶部签到条：点它就是要去签到，顺手补一次
    subscribe.topUpIfNeeded()
    const url = this.data.checkin.checked
      ? '/pages/checkins/checkins'
      : `/pages/checkin-form/checkin-form?date=${checkinLib.today()}`
    wx.navigateTo({ url })
  },
  onHide() {
    this.stopDrawReset()
    this.stopRolling()
  },
  onUnload() {
    this.stopDrawReset()
    this.stopRolling()
  },
  toggleFilters() {
    this.setData({ filterOpen: !this.data.filterOpen })
  },
  /** 换候选范围就重抽一张：旧的那道可能根本不在新池子里，留着会前后矛盾 */
  chooseSource(e) {
    const source = e.currentTarget.dataset.key
    if (!source || source === this.data.source) return
    this.stopRolling()
    this.setData({ source, historySelection: false }, () => this.settleDish())
  },
  chooseFilter(e) {
    this.stopRolling()
    const { type, value } = e.currentTarget.dataset
    const current = this.data.filters[type] || []
    // 同一维度里点一次加上、再点一次取消，多个条件之间是「或」
    const next = current.includes(value) ? current.filter(item => item !== value) : current.concat(value)
    this.applyFilters({ ...this.data.filters, [type]: next })
  },
  /** 筛选变了：重算计数与高亮；当前没有菜才补抽一张，换菜只归「开始随机选」管 */
  applyFilters(filters) {
    this.refreshDrawWindow()
    this.setData({
      filters,
      historySelection: false,
      filterCount: countFilters(filters),
      candidateCount: this.getCandidates({ filters }).length,
      ...filterChoices(filters)
    })
    this.settleDish()
  },
  clearFilters() {
    this.stopRolling()
    this.applyFilters({ meal: [], category: [], eatType: [], price: [] })
  },
  /** ignoreRecent=true：不套「避开最近吃过」这条规则，只按筛选条件筛 */
  getCandidates(options) {
    const { meal, category, eatType, price } = (options && options.filters) || this.data.filters
    const meals = meal || [],
      categoryList = category || [],
      eatTypeList = eatType || [],
      priceList = price || []
    const settings = store.getSettings()
    // 「避开最近吃过」原来是逐条 new Date(`${lastEatDate}T23:59:59`) 再比时间戳，
    // 一次抽签要对整个菜库构造几百个 Date。改成先把窗口起点折成日期串再比字符串：
    // ISO 日期串的字典序就是时间序。判定也顺带变成日期粒度，不再随「此刻几点」抖动
    // （旧写法拿 23:59:59 当一天末尾，正好落在某天最后一秒时结果会翻一下）。
    const recentDays = Number(settings.recentDays || 0)
    const recentCutoff = checkinLib.formatDate(new Date(Date.now() - recentDays * 86400000))
    // dishes 可由调用方传入：一次抽签会问两遍候选，没必要反序列化两遍菜库
    const dishes = options && options.dishes ? options.dishes : store.getDishes()
    const scope = (options && options.scope) || this.data.source || 'mine'
    let list = dishes
      .filter(item => item.enableRandom !== false)
      .filter(item => matchFilters(item, meals, categoryList, eatTypeList, priceList))
    if (scope !== 'mine') {
      // 推荐菜只作为临时候选；已在菜谱里的菜不重复抽，但允许保留刚收藏的当前卡片。
      const owned = store.ownedRecipeKeys(dishes)
      const keepRecipeId = options && options.keepRecipeId
      const extra = recipes.RECIPES.filter(item => item.id === keepRecipeId || !store.isRecipeOwned(item, owned))
        .filter(item => matchFilters(item, meals, categoryList, eatTypeList, priceList))
        .map(item => ({ ...item, __recommend: true, enableRandom: true }))
      if (extra.length && !options?.ignoreRecent && recentDays > 0) {
        const latestByRecipe = new Map()
        for (const record of store.getRecords()) {
          const id = record.recipeId || record.dishId
          if (record.date && (!latestByRecipe.has(id) || record.date > latestByRecipe.get(id))) {
            latestByRecipe.set(id, record.date)
          }
        }
        for (const item of extra) item.lastEatDate = latestByRecipe.get(item.id) || ''
      }
      list = scope === 'recommend' ? extra : list.concat(extra)
    }
    // allowRepeat=false 时硬过滤；允许重复时仍按最近记录降权。
    if (!(options && options.ignoreRecent) && !settings.allowRepeat && settings.recentDays > 0) {
      list = list.filter(item => !item.lastEatDate || item.lastEatDate < recentCutoff)
    }
    return list
  },
  formatDish(result) {
    const recommend = Boolean(result.__recommend)
    const favorite = recommend ? store.getRecipeFavorite(result.id) : null
    const stats = recommend ? store.getRecipeRecordStats(result.id, favorite) : result
    return {
      ...result,
      eatCount: stats.eatCount,
      lastEatText: daysAgo(stats.lastEatDate),
      scoreText: stats.score ? Number(stats.score).toFixed(1) : '暂无',
      recommend,
      starred: recommend ? Boolean(favorite) : Boolean(result.starred)
    }
  },
  /** 立刻重抽一道（筛选变化、点骰子落定时用），会覆盖记住的那道 */
  pick(options) {
    // options 要透传：里面可能带着调用方已经读好的 dishes，别在这里又反序列化一遍菜库
    this.landDish(this.getCandidates(options), options)
  },
  stopRolling() {
    if (this.rollTimer) clearTimeout(this.rollTimer)
    this.rollTimer = null
    if (this.burstTimer) clearTimeout(this.burstTimer)
    this.burstTimer = null
    if (this.data.rolling || this.data.burst) this.setData({ rolling: false, burst: false })
  },
  handlePick() {
    if (this.data.rolling) return
    const draw = this.homeDrawWindow()
    const entries = this.refreshDrawWindow(draw.start)
    if (entries.length >= store.HOME_DRAW_LIMIT) return this.setData({ drawLimitOpen: true })
    if (this.drawResetTimer != null) this.scheduleDrawReset()
    const drawn = new Set(entries.map(item => item.id))
    const drawnRecipes = new Set(entries.map(item => item.recipeId || (item.recommend ? item.id : '')))
    const drawnNames = new Set(entries.map(item => store.nameKey(item.name)))
    const candidates = this.getCandidates()
    const list = candidates.filter(item => {
      const recipeId = item.__recommend ? item.id : item.fromRecipe
      return (
        !drawn.has(item.id) &&
        !(recipeId && drawnRecipes.has(recipeId)) &&
        !drawnNames.has(store.nameKey(item.name))
      )
    })
    if (!list.length) {
      return wx.showToast({ title: candidates.length ? '符合条件的菜都抽过了' : '没有符合条件的菜', icon: 'none' })
    }
    // 订阅额度请求必须仍在点击手势内同步发起。
    subscribe.topUpIfNeeded()
    let step = 0
    const totalSteps = 12
    this.setData({ rolling: true, rollingDish: list[Math.floor(Math.random() * list.length)] })
    const spin = () => {
      if (step >= totalSteps) {
        this.rollTimer = null
        this.landDish(list, { celebrate: true, draw })
        return
      }
      this.setData({ rollingDish: list[Math.floor(Math.random() * list.length)] })
      step += 1
      this.rollTimer = setTimeout(spin, 100)
    }
    this.rollTimer = setTimeout(spin, 100)
  },
  viewDetail() {
    const dish = this.data.dish
    if (!dish || this.data.rolling) return
    const favorite = dish.recommend ? store.getRecipeFavorite(dish.id) : null
    const target =
      dish.recommend && !favorite
        ? `recipeId=${encodeURIComponent(dish.id)}`
        : `id=${encodeURIComponent(favorite ? favorite.id : dish.id)}`
    wx.navigateTo({ url: `/pages/dish-detail/dish-detail?${target}` })
  },
  async toggleFavorite() {
    const dish = this.data.dish
    if (!dish || this.data.rolling || this.favoriteBusy) return
    this.favoriteBusy = true
    const start = this.homeDrawWindow().start
    try {
      if (!dish.recommend) {
        const owned = store.getDish(dish.id)
        if (!owned) return
        const starred = !owned.starred
        await store.saveDish({ id: owned.id, starred })
        store.markHomeDrawFavorite(start, dish, starred)
        wx.showToast({ title: starred ? '已收藏' : '已取消收藏', icon: 'none' })
        this.render()
        return
      }
      const favorite = store.getRecipeFavorite(dish.id)
      if (favorite) {
        await store.deleteDish(favorite.id)
        store.markHomeDrawFavorite(start, dish, false)
        wx.showToast({ title: '已取消收藏', icon: 'none' })
      } else {
        const result = await store.saveFromRecipe(dish.id)
        if (!result.ok) {
          wx.showToast({ title: result.reason === 'exists' ? '菜谱里已有同名菜' : '收藏失败，请重试', icon: 'none' })
          return
        }
        store.markHomeDrawFavorite(start, dish, true)
        wx.showToast({ title: '已收藏' })
      }
      this.render()
    } catch (error) {
      console.error('更新收藏失败', error)
      wx.showToast({ title: '更新收藏失败，请重试', icon: 'none' })
    } finally {
      this.favoriteBusy = false
    }
  },
  confirmDish() {
    const dish = this.data.dish
    if (!dish || this.data.rolling) return
    // 订阅额度的请求必须在点击手势中同步发起。
    subscribe.topUpIfNeeded()
    const meal = (this.data.filters.meal || [])[0] || store.getSettings().defaultMeal || '午餐'
    const favorite = dish.recommend ? store.getRecipeFavorite(dish.id) : null
    const target =
      dish.recommend && !favorite
        ? `recipeId=${encodeURIComponent(dish.id)}`
        : `dishId=${encodeURIComponent(favorite ? favorite.id : dish.id)}`
    wx.navigateTo({ url: `/pages/record-form/record-form?${target}&meal=${encodeURIComponent(meal)}` })
  }
})
