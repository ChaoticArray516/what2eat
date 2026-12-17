const store = require('../../utils/store')
const subscribe = require('../../utils/subscribe')
const recipes = require('../../utils/recipes')

function today() {
  const d = new Date()
  const pad = n => `${n}`.padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}
/** 新增时的默认时间：就是现在 */
function nowClock() {
  const d = new Date()
  return `${`${d.getHours()}`.padStart(2, '0')}:${`${d.getMinutes()}`.padStart(2, '0')}`
}

/** 选择面板一次最多平铺几道菜，再多就让用户搜，避免把表单顶到屏幕外 */
const SHEET_PAGE_SIZE = 8

/**
 * 地图选点开关。wx.chooseLocation 属于地理位置接口，两道门槛缺一不可：
 * ① 小程序后台「开发 - 开发管理 - 接口设置」里申请开通；
 * ② app.json 的 requiredPrivateInfos 声明 chooseLocation。
 * 两道都已具备（2026-11-09 接口审核通过），保持 true。
 * 以后若要下线这个能力，三处必须一起撤：这里改回 false、删掉 app.json 的两段声明、
 * 后台隐私保护指引去掉「位置信息」——只撤一半会在提审环节被直接拦截。
 */
const PLACE_PICK = true

/** 补一行副标题（分类 · 首个标签），wxml 里不写复杂表达式 */
function withMeta(dish) {
  const tag = (dish.tags || [])[0] || ''
  return { ...dish, metaText: [store.dishCategories(dish)[0], tag].filter(Boolean).join(' · ') }
}

/** 菜名 / 标签 / 分类都能命中 */
function matchDishes(dishes, keyword) {
  const kw = String(keyword || '')
    .trim()
    .toLowerCase()
  if (!kw) return dishes
  return dishes.filter(item =>
    `${item.name || ''} ${(item.tags || []).join(' ')} ${store.dishCategories(item).join(' ')}`
      .toLowerCase()
      .includes(kw)
  )
}

Page({
  data: {
    id: '',
    readOnly: false,
    recordMissing: false,
    pageTitle: '记录一餐',
    saveText: '保存这餐',
    dishes: [],
    dishId: '',
    dishName: '',
    dishEmoji: '',
    dishSheetOpen: false,
    dishKeyword: '',
    visibleDishes: [],
    dishMatchTotal: 0,
    date: today(),
    today: today(),
    time: nowClock(),
    mealType: '午餐',
    meals: store.MEALS,
    // 0 = 还没打分。以前默认 4，用户不碰滑块保存就是 4 分，
    // 而报告页 / 我的页拿 score > 0 当「打过分」的判据 ——
    // 「没评」和「真给了 4 分」在数据里分不开，平均分被默认值抬高。
    // 现在保持 0，滑块拖过才是评分，统计口径天然把未评分排除在外。
    score: 0,
    statuses: [
      { name: '吃得很好', emoji: '😋' },
      { name: '还不错', emoji: '🙂' },
      { name: '一般般', emoji: '😐' },
      { name: '不太行', emoji: '😣' }
    ],
    status: '还不错',
    remark: '',
    // 地点：placeLat/placeLng 为 0 表示这条只有手填的店名、没有坐标，导航不出现
    placeName: '',
    placeAddr: '',
    placeLat: 0,
    placeLng: 0,
    placePick: PLACE_PICK
  },
  onLoad(options) {
    const query = options || {}
    const dishes = store.getDishes()
    // 带 id 时默认查看已有记录；不带 id 时仍然直接进入新增表单。
    const editing = query.id ? store.getRecord(query.id) : null
    if (query.id && !editing) {
      this.setData({ recordMissing: true, readOnly: true, pageTitle: '本餐评价' })
      return
    }
    const recipe = recipes.getRecipe(editing ? editing.recipeId || editing.dishId : query.recipeId)
    const wantedDishId = editing ? editing.dishId : query.dishId || (recipe && recipe.id)
    const chosen = dishes.find(item => item.id === wantedDishId) || null
    // 从日卡「＋ 一餐」进来时带上那一天，补记历史日期也走这里
    const todayText = today()
    const wantedDate = (editing && editing.date) || query.date || ''
    const date = /^\d{4}-\d{2}-\d{2}$/.test(wantedDate) && wantedDate <= todayText ? wantedDate : todayText
    // 存量记录的 0 分保持 0（未评分），不要回填成某个具体分数 —— 那等于替用户打分
    const editScore = editing ? Number(editing.score) : NaN
    const status = editing ? editing.status || '' : '还不错'
    this.setData({
      id: editing ? editing.id : '',
      readOnly: Boolean(editing),
      pageTitle: editing ? '本餐评价' : '记录一餐',
      saveText: editing ? '保存修改' : '保存这餐',
      // 页面模块常驻内存，data 里那份 today 是首次加载时算的，跨天就过期了。
      // 这里用 onLoad 现算的值覆盖，否则「今天」比实际早一天，保存会被未来日期校验拦住
      today: todayText,
      dishes,
      // 菜品后来被删掉时仍保留记录里的快照，不逼用户重新选一道菜
      dishId: wantedDishId || '',
      recipeId: (chosen && chosen.fromRecipe) || (recipe && recipe.id) || '',
      dishName: (editing && editing.dishName) || (chosen && chosen.name) || (recipe && recipe.name) || '',
      dishEmoji: (editing && editing.dishEmoji) || (chosen && chosen.emoji) || (recipe && recipe.emoji) || '🍽️',
      visibleDishes: dishes.slice(0, SHEET_PAGE_SIZE).map(withMeta),
      dishMatchTotal: dishes.length,
      mealType: (editing && editing.mealType) || query.meal || store.getSettings().defaultMeal || '午餐',
      date,
      // 编辑老记录时按它原本的时间回填，没有 time 字段就从 createdAt 推
      time: store.recordClock(editing) || nowClock(),
      score: Number.isFinite(editScore) && editScore > 0 ? editScore : 0,
      status,
      reviewStatus: this.data.statuses.find(item => item.name === status) || null,
      remark: (editing && editing.remark) || '',
      // 老记录没有这几个字段，读出来是 undefined，落回空值即可
      placeName: (editing && editing.placeName) || '',
      placeAddr: (editing && editing.placeAddr) || '',
      placeLat: Number(editing && editing.placeLat) || 0,
      placeLng: Number(editing && editing.placeLng) || 0
    })
    this.loaded = true
    // 表单用本地缓存先立起来，云端同步放后台——列表页已经同步过一轮了
    store.syncThen()
  },
  editRecord() {
    if (!this.data.id || !this.data.readOnly) return
    this.setData({ readOnly: false, today: today() })
  },
  /** 从「新建菜品」返回时把新菜自动选中，同时刷新列表 */
  onShow() {
    if (!this.loaded || this.data.readOnly) return
    const dishes = store.getDishes()
    const app = getApp()
    const pendingId = app.globalData ? app.globalData.pendingDishId : ''
    if (app.globalData) app.globalData.pendingDishId = ''
    const chosen =
      (pendingId && dishes.find(item => item.id === pendingId)) ||
      dishes.find(item => item.id === this.data.dishId) ||
      null
    const patch = {
      dishes,
      dishId: chosen ? chosen.id : this.data.dishId,
      recipeId: chosen ? chosen.fromRecipe || '' : this.data.recipeId,
      dishName: chosen ? chosen.name : this.data.dishName,
      dishEmoji: chosen ? chosen.emoji : this.data.dishEmoji,
      dishSheetOpen: false,
      dishKeyword: '',
      visibleDishes: dishes.slice(0, SHEET_PAGE_SIZE).map(withMeta),
      dishMatchTotal: dishes.length
    }
    // 表单可能挂在后台过夜：跨天后把「今天」推到新的一天。
    // 新增态且日期还停在旧的今天（用户没手动改过）时一起跟过去，
    // 否则凌晨记的这一餐会被悄悄记到昨天。
    const todayText = today()
    if (this.data.today !== todayText) {
      patch.today = todayText
      if (!this.data.id && this.data.date === this.data.today) patch.date = todayText
    }
    // 没选中任何菜时保留当前值：编辑一条菜品已被删除的记录，快照名字不能被清空
    this.setData(patch)
  },
  toggleDishSheet() {
    if (this.data.dishSheetOpen) return this.setData({ dishSheetOpen: false })
    this.setData({
      dishSheetOpen: true,
      dishKeyword: '',
      visibleDishes: this.data.dishes.slice(0, SHEET_PAGE_SIZE).map(withMeta),
      dishMatchTotal: this.data.dishes.length
    })
  },
  dishSearch(e) {
    const keyword = e.detail.value
    const matched = matchDishes(this.data.dishes, keyword)
    this.setData({
      dishKeyword: keyword,
      visibleDishes: matched.slice(0, SHEET_PAGE_SIZE).map(withMeta),
      dishMatchTotal: matched.length
    })
  },
  clearDishKeyword() {
    this.dishSearch({ detail: { value: '' } })
  },
  chooseDish(e) {
    const dish = this.data.dishes.find(item => item.id === e.currentTarget.dataset.id)
    if (!dish) return
    this.setData({
      dishId: dish.id,
      recipeId: dish.fromRecipe || '',
      dishName: dish.name,
      dishEmoji: dish.emoji,
      dishSheetOpen: false
    })
  },
  /** 搜索框里已经敲了名字，就带过去当新菜名；from=record 让新建的菜保存后自动回填到这里 */
  createDish() {
    const name = this.data.dishKeyword.trim()
    this.setData({ dishSheetOpen: false })
    const query = ['from=record']
    if (name) query.push(`name=${encodeURIComponent(name)}`)
    wx.navigateTo({ url: `/pages/dish-form/dish-form?${query.join('&')}` })
  },
  dateChange(e) {
    this.setData({ date: e.detail.value > this.data.today ? this.data.today : e.detail.value })
  },
  timeChange(e) {
    this.setData({ time: store.normalizeClock(e.detail.value) || this.data.time })
  },
  chooseMeal(e) {
    this.setData({ mealType: e.currentTarget.dataset.value })
  },
  scoreChange(e) {
    this.setData({ score: e.detail.value })
  },
  chooseStatus(e) {
    this.setData({ status: e.currentTarget.dataset.value })
  },
  remarkChange(e) {
    this.setData({ remark: e.detail.value })
  },
  /**
   * 手填店名。故意不动 placeLat/placeLng：用户常常是选完点再补一句「二楼靠窗」，
   * 一改字就把坐标清了，等于白选一次。名字和坐标对不上是用户自己负责的边界。
   */
  placeChange(e) {
    this.setData({ placeName: e.detail.value })
  },
  clearPlace() {
    this.setData({ placeName: '', placeAddr: '', placeLat: 0, placeLng: 0 })
  },
  /** 地图选点：这是唯一能拿到经纬度的路径，导航按钮全靠它 */
  choosePlace() {
    const options = {
      success: res => {
        this.setData({
          // 有些点位只有地址没有名字，退回 address，别让输入框空着
          placeName: res.name || res.address || '',
          placeAddr: res.address || '',
          placeLat: res.latitude,
          placeLng: res.longitude
        })
      },
      // fail 的来源有四种，救法完全不同，文案不能混：
      // 自己退出 → 静默；拒过权限 → 能引导去设置页；隐私没声明 / 接口没开通 → 只能等后台；其余按真故障兜底
      fail: error => {
        const msg = String((error && error.errMsg) || '')
        const errno = Number((error && error.errno) || 0)
        // 用户点返回退出地图，微信照样回调 fail。这不是故障，弹提示等于骂人
        if (/cancel/i.test(msg)) return
        if (/auth\s*deny|authorize/i.test(msg)) {
          wx.showModal({
            title: '需要位置权限',
            content: '开启后才能在地图上选点。也可以直接手填店名，不影响记录。',
            confirmText: '去开启',
            success: res => {
              if (res.confirm) wx.openSetting()
            }
          })
        } else if (errno === 112 || /privacy agreement|scope is not declared/i.test(msg)) {
          // 后台「用户隐私保护指引」没勾「位置信息」。声明缺失，用户重试多少次都一样
          wx.showToast({ title: '地图选点还没开通，先填店名吧', icon: 'none' })
        } else if (/api not authorized/i.test(msg)) {
          // 后台「开发管理 - 接口设置」里 wx.chooseLocation 没开通，或审核还没过
          wx.showToast({ title: '地图选点还在审核，先填店名吧', icon: 'none' })
        } else {
          // 真故障（无网络、系统定位关闭、requiredPrivateInfos 漏声明…），留原文给真机调试
          console.warn('[chooseLocation]', errno, msg)
          wx.showToast({ title: '地图选点暂不可用，先手填吧', icon: 'none' })
        }
      }
    }
    // 编辑已有地点时把地图居中到那个点，省得用户从头找
    if (this.data.placeLat && this.data.placeLng) {
      options.latitude = this.data.placeLat
      options.longitude = this.data.placeLng
    }
    wx.chooseLocation(options)
  },
  async save() {
    if (this.data.readOnly || this.data.recordMissing) return
    if (!this.data.dishId) return wx.showToast({ title: '请先选择或新建一道菜品', icon: 'none' })
    if (this.data.date > this.data.today) return wx.showToast({ title: '不能记录未来日期', icon: 'none' })
    // 两道校验都过了才补推送额度：存不下去的时候不该白多订一次。
    // 位置卡在 showLoading 之前、任何 await 之前——微信只认点击手势，过了这村没这店
    subscribe.topUpIfNeeded()
    wx.showLoading({ title: '保存中' })
    let saved = false
    try {
      const payload = {
        dishId: this.data.dishId,
        recipeId: this.data.recipeId || '',
        dishName: this.data.dishName,
        dishEmoji: this.data.dishEmoji,
        date: this.data.date,
        time: this.data.time,
        mealType: this.data.mealType,
        score: this.data.score,
        status: this.data.status,
        remark: this.data.remark.trim(),
        placeName: this.data.placeName.trim(),
        placeAddr: this.data.placeAddr,
        placeLat: this.data.placeLat,
        placeLng: this.data.placeLng
      }
      if (this.data.id) payload.id = this.data.id
      await store.saveRecord(payload)
      saved = true
      wx.showToast({ title: this.data.id ? '改好了' : '这一餐记下啦' })
    } catch (error) {
      console.error(error)
      // 分片写满不是网络问题，重试一百次也一样，必须给一条能照着做的出路
      if (error && error.storageFull) {
        wx.showModal({
          title: '这一年的记录满了',
          content: `${error.year || '本机'} 这一年的记录已经到单键存储上限。\n请到「我的 → 导出数据」备份，再删掉一些旧记录后重试。`,
          showCancel: false,
          confirmText: '知道了'
        })
      } else {
        wx.showToast({ title: '保存失败，请重试', icon: 'none' })
      }
    } finally {
      wx.hideLoading()
    }
    // 没存上就别退页面，否则用户以为存好了、回来找不到这一餐
    if (saved) setTimeout(() => wx.navigateBack(), 650)
  }
})
