const store = require('../../utils/store')
const recipes = require('../../utils/recipes')
const recipeRepository = require('../../utils/recipe_repository')
const tabbar = require('../../utils/tabbar')
const { recipeIconPath } = require('../../utils/recipe_visuals')

function withRecipeVisual(item, favSet) {
  return {
    ...item,
    iconPath: recipeIconPath(item),
    favorited: store.isScopedRecipeFavorite('public', item.id, favSet)
  }
}

/** 人群选项（不含「全部」：「全部」= 一个都没选，见 crowdRows 的注释） */
const CROWD_OPTIONS = recipes.CROWDS.map(item => ({ key: item.key, label: item.label, note: item.note }))
/** 两排的分组依据：年龄段一排、特殊需求一排 */
const CROWD_ROW_KEYS = ['age', 'need']

/**
 * 推荐库首屏渲染几道。
 *
 * 220 道菜一次性 setData 是 61.9 KB（实测），而这只是首屏能看见十几张卡。
 * Skyline 下 setData 虽然免了序列化，但节点创建仍要花时间；更糟的是用户每敲一个字
 * 都会重发一遍整份列表 —— 中文输入法打一个词能触发四五次。
 * 改成首屏 30 条 + 触底再加 30，单次 payload 降到 8 KB 量级。
 */
const RECIPE_PAGE_SIZE = 30
/** 搜索防抖窗口：够短到不像卡了，够长到能吃掉一次连续输入的多次事件 */
const SEARCH_DEBOUNCE_MS = 300

/**
 * 转成两排按钮，wxml 直接读。
 * 「全部」不是一个独立选项，它就是「一个都没选」——点它天然等于清空，互斥不用另外维护。
 * 它只出现在第一排开头（年龄段那一排）。
 */
function crowdRows(selected) {
  const picked = Array.isArray(selected) ? selected : []
  return CROWD_ROW_KEYS.map((group, index) => {
    const items = recipes.CROWDS.filter(item => item.group === group).map(item => ({
      key: item.key,
      label: item.label,
      active: picked.includes(item.key)
    }))
    // 第一排开头插「全部」，其余排不插
    if (index === 0) items.unshift({ key: 'all', label: '全部', active: !picked.length })
    return { group, items }
  })
}

Page({
  data: {
    // mine 我的菜谱 / recommend 推荐菜谱
    tab: 'mine',
    keyword: '',
    activeCategory: '全部',
    categories: ['全部', ...store.CATEGORIES],
    sort: '最近添加',
    sortOptions: ['最近添加', '名称', '评分', '吃过次数'],
    // 推荐态的筛选只到人群这一层，分类筛选在推荐态隐藏（两百多道菜里挑人群比挑菜系有用）
    crowds: [],
    crowdRows: crowdRows([]),
    recipeList: [],
    recipeTotal: 0,
    followList: [],
    followTotal: 0,
    followVisibleCount: 20,
    // 推荐态已经铺出来多少条；换人群 / 换关键词都会重置回首屏
    visibleCount: RECIPE_PAGE_SIZE,
    crowdNote: '',
    tabbar: tabbar.create(2)
  },
  onTabTap(e) {
    tabbar.go(e)
  },
  // 见首页同一处注释：不定义它，「转发」和「复制链接」都是灰的
  onShareAppMessage() {
    return { title: '偏食记 · 帮我决定这一顿', path: '/pages/index/index' }
  },
  // 内容页可以分享到朋友圈（落地页就是本页）；记录页/我的页是个人数据，故意不定义
  onShareTimeline() {
    return { title: '偏食记 · 两百多道菜，挑一道收进自己的菜谱' }
  },
  onShow() {
    const app = getApp()
    const pendingTab = app && app.globalData && app.globalData.pendingDishesTab
    if (pendingTab) {
      app.globalData.pendingDishesTab = ''
      if (pendingTab === 'mine') this.setData({ tab: 'mine' })
    }
    this.refresh()
    store.syncThen(() => this.refresh())
  },
  refresh() {
    if (this.data.tab === 'recommend') return this.refreshRecipes()
    if (this.data.tab === 'follow') return this.refreshFollow()
    const all = store.getDishes()
    // 复制一份再排序：store 现在返回的是它的读缓存对象，就地 sort 会把缓存里的顺序也改掉
    let dishes = all.slice()
    const keyword = this.data.keyword.trim().toLowerCase()
    if (keyword)
      dishes = dishes.filter(
        item => item.name.toLowerCase().includes(keyword) || (item.tags || []).join(' ').toLowerCase().includes(keyword)
      )
    if (this.data.activeCategory !== '全部')
      dishes = dishes.filter(item => store.dishCategories(item).includes(this.data.activeCategory))
    const sort = this.data.sort
    // createdAt 兜底 0：早期手建 / 导入的菜没有这个字段，相减得 NaN，
    // 排序结果就变成「看引擎心情」，表现为「刚加的菜跑到列表中间」
    dishes.sort((a, b) =>
      sort === '名称'
        ? a.name.localeCompare(b.name, 'zh')
        : sort === '评分'
          ? (b.score || 0) - (a.score || 0)
          : sort === '吃过次数'
            ? (b.eatCount || 0) - (a.eatCount || 0)
            : (b.createdAt || 0) - (a.createdAt || 0)
    )
    const favSet = new Set(store.getRecipeFavoriteKeys())
    this.setData({
      dishes: dishes.map(item => ({
        ...item,
        favorited: store.isScopedRecipeFavorite('personal', item.id, favSet),
        scoreText: item.score ? Number(item.score).toFixed(1) + ' 分' : '暂无评分',
        tagText: (item.tags || [])
          .slice(0, 3)
          .map(tag => `#${tag}`)
          .join('  ')
      })),
      total: all.length
    })
  },
  /**
   * 推荐态。
   * owned 认两个键：来源 id 与归一化菜名。推荐库是版本内容，用户可能早就手打过
   * 同一道菜（那种没有 fromRecipe），也可能自己给收藏来的菜改过名（那条有 id）。
   * 只按名字比会在改名后失准，只按 id 比会漏掉手打的，所以两个都要。
   */
  refreshRecipes() {
    const keyword = this.data.keyword.trim().toLowerCase()
    const crowds = this.data.crowds
    const owned = store.ownedRecipeKeys()
    let list = recipes.RECIPES
    // 多选之间是「或」：选了孕妇和老年人，两道人群的菜都出来
    if (crowds.length) list = list.filter(item => crowds.some(key => (item.crowd || []).includes(key)))
    if (keyword)
      list = list.filter(
        item =>
          item.name.toLowerCase().includes(keyword) ||
          (item.tags || []).join(' ').toLowerCase().includes(keyword) ||
          String(item.why || '').includes(this.data.keyword.trim())
      )
    // 说明只在选中一个人群时显示：多选时几条说明拼一起太长，反而挤掉列表
    const picked = CROWD_OPTIONS.filter(item => crowds.includes(item.key))
    const favSet = new Set(store.getRecipeFavoriteKeys())
    // 只铺前 visibleCount 条：220 道全量 setData 是 61.9 KB，首屏根本看不完
    this.setData({
      crowdRows: crowdRows(crowds),
      recipeList: list.slice(0, this.data.visibleCount).map(item => ({
        ...item,
        owned: store.isRecipeOwned(item, owned),
        favorited: store.isScopedRecipeFavorite('recommend', item.id, favSet),
        crowdText: recipes.crowdText(item),
        tagText: (item.tags || [])
          .slice(0, 2)
          .map(tag => `#${tag}`)
          .join('  ')
      })),
      recipeTotal: list.length,
      crowdNote: picked.length === 1 ? picked[0].note : ''
    })
  },
  refreshFollow() {
    const keyword = this.data.keyword.trim().toLowerCase()
    const filtered = recipeRepository.RECIPE_INDEX.filter(item =>
      !keyword || item.name.toLowerCase().includes(keyword) || (item.tags || []).join(' ').toLowerCase().includes(keyword)
    )
    const page = recipeRepository.getRecipeIndexPage({ offset: 0, limit: 20 })
    const favSet = new Set(store.getRecipeFavoriteKeys())
    const items = (keyword ? filtered.slice(0, 20) : page.items).map(item => withRecipeVisual(item, favSet))
    this.setData({ followList: items, followTotal: filtered.length, followVisibleCount: items.length })
  },
  /** 跟做列表只追加本页新增字段，避免重发整份数组 */
  loadMore() {
    if (this.data.tab === 'follow') {
      const offset = this.data.followList.length
      if (offset >= this.data.followTotal) return
      const keyword = this.data.keyword.trim().toLowerCase()
      const filtered = recipeRepository.RECIPE_INDEX.filter(item =>
        !keyword || item.name.toLowerCase().includes(keyword) || (item.tags || []).join(' ').toLowerCase().includes(keyword)
      )
      const favSet = new Set(store.getRecipeFavoriteKeys())
      const items = filtered.slice(offset, offset + 20).map(item => withRecipeVisual(item, favSet))
      const patch = { followVisibleCount: offset + items.length }
      items.forEach((item, index) => { patch[`followList[${offset + index}]`] = item })
      this.setData(patch)
      return
    }
    if (this.data.tab !== 'recommend') return
    if (this.data.recipeList.length >= this.data.recipeTotal) return
    this.setData({ visibleCount: this.data.visibleCount + RECIPE_PAGE_SIZE }, () => this.refreshRecipes())
  },
  switchTab(e) {
    const tab = e.currentTarget.dataset.tab
    if (!tab || tab === this.data.tab) return
    this.setData({ tab, visibleCount: RECIPE_PAGE_SIZE, followVisibleCount: 20 }, () => this.refresh())
  },
  /**
   * 人群多选。
   * 「全部」不是选项，是「一个都没选」——点它等于清空，这样互斥天然成立，不用额外维护。
   */
  chooseCrowd(e) {
    const key = e.currentTarget.dataset.key
    if (!key) return
    if (key === 'all') {
      if (!this.data.crowds.length) return
      return this.setData({ crowds: [], visibleCount: RECIPE_PAGE_SIZE }, () => this.refreshRecipes())
    }
    const current = this.data.crowds
    const next = current.includes(key) ? current.filter(item => item !== key) : current.concat(key)
    this.setData({ crowds: next, visibleCount: RECIPE_PAGE_SIZE }, () => this.refreshRecipes())
  },
  toggleFavorite(e) {
    const { id, source } = e.currentTarget.dataset
    if (!id || ['personal', 'recommend', 'public'].indexOf(source) < 0) return
    const result = store.toggleScopedRecipeFavorite(source, id)
    const field = source === 'personal' ? 'dishes' : source === 'recommend' ? 'recipeList' : 'followList'
    const list = this.data[field] || []
    const index = list.findIndex(item => item.id === id)
    if (index >= 0) this.setData({ [`${field}[${index}].favorited`]: result.favorited })
    wx.showToast({ title: result.favorited ? '已收藏' : '已取消收藏', icon: 'none' })
  },
  /** 把推荐菜复制进私房菜；与⭐独立收藏互不代替，同名/fromRecipe 判重直接拦掉 */
  async collectRecipe(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    const target = this.data.recipeList.find(item => item.id === id)
    if (!target) return
    if (target.owned) return wx.showToast({ title: '这道已经在私房菜里了', icon: 'none' })
    wx.showLoading({ title: '加入中', mask: true })
    try {
      const result = await store.saveFromRecipe(id)
      if (result.ok) {
        wx.showToast({ title: '已加入私房菜' })
      } else if (result.reason === 'exists') {
        wx.showToast({ title: '私房菜里已经有一道同名菜', icon: 'none' })
      } else {
        wx.showToast({ title: '加入失败', icon: 'none' })
      }
    } catch (error) {
      console.error('加入私房菜失败', error)
      wx.showToast({ title: '加入失败，再试一次', icon: 'none' })
    } finally {
      wx.hideLoading()
    }
    this.refresh()
  },
  /**
   * 搜索输入：关键词立刻进 data（输入框要跟手），列表重算走 300ms 防抖。
   * 输入框的 value 绑的是 keyword，不立刻 setData 会看到光标跳字；
   * 而列表重算要遍历整个菜库 + 全量 setData，跟着每次按键跑就是「打字卡」。
   * 清空时不等防抖：那是「我要回到全量」，等 300ms 反而像没反应。
   */
  search(e) {
    const keyword = e.detail.value || ''
    this.setData({ keyword })
    if (this.searchTimer) clearTimeout(this.searchTimer)
    if (!keyword.trim()) {
      this.searchTimer = null
      this.setData({ visibleCount: RECIPE_PAGE_SIZE })
      return this.refresh()
    }
    this.searchTimer = setTimeout(() => {
      this.searchTimer = null
      this.setData({ visibleCount: RECIPE_PAGE_SIZE })
      this.refresh()
    }, SEARCH_DEBOUNCE_MS)
  },
  /** tab 页常驻内存，但在页面栈被销毁时别留一颗悬着的定时器 */
  onUnload() {
    if (this.searchTimer) clearTimeout(this.searchTimer)
    this.searchTimer = null
  },
  chooseCategory(e) {
    this.setData({ activeCategory: e.currentTarget.dataset.value })
    this.refresh()
  },
  changeSort(e) {
    this.setData({ sort: this.data.sortOptions[e.detail.value] })
    this.refresh()
  },
  addDish() {
    wx.navigateTo({ url: '/pages/dish-form/dish-form' })
  },
  openDish(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    // 页面切换有个过渡期，连点会叠出两个详情页
    if (this.lastOpenAt && Date.now() - this.lastOpenAt < 600) return
    this.lastOpenAt = Date.now()
    wx.navigateTo({ url: `/pages/dish-detail/dish-detail?id=${id}` })
  },
  openFollowRecipe(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    wx.navigateTo({ url: `/pages/dish-detail/dish-detail?recipeId=${id}` })
  }
})
