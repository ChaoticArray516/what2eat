const store = require('../../utils/store')
const repository = require('../../utils/recipe_repository')
const { clampServings, scaleIngredients } = require('../../utils/recipe_scale')
const { recipeIconPath, cookwareIconPath } = require('../../utils/recipe_visuals')

function difficultyText(value) {
  return ({ 1: '简单', 2: '中等', 3: '进阶' })[Number(value)] || '未标注'
}

Page({
  data: {
    id: '',
    recipeId: '',
    kind: '',
    status: 'idle',
    errorMessage: '',
    sheetOpen: false,
    servings: 1,
    ingredients: [],
    prepSteps: [],
    cookSteps: [],
    pitfallTips: [],
    completedSteps: {},
    scrollIntoView: '',
    keepScreenOn: false,
    locked: false,
    favorited: false,
    attributionMode: 'anonymous',
    submittingRecipe: false,
    submissionMessage: ''
  },
  onLoad(options) {
    const recipeId = String((options && options.recipeId) || '')
    const id = String((options && options.id) || '')
    this.setData({ id, recipeId })
    if (recipeId) return this.loadPublicRecipe()
    this.setData({ kind: 'personal' })
    this.render()
  },
  onShow() {
    if (this.data.kind === 'public') {
      this.setData({ favorited: store.isRecipeFavorite(this.data.recipeId) })
      if (this.data.status === 'ready' && this.data.keepScreenOn) this.setScreenOn(true)
      return
    }
    this.render()
    store.syncThen(() => this.render())
  },
  async loadPublicRecipe() {
    const recipeId = this.data.recipeId
    this.setData({ kind: 'public', status: 'loading', errorMessage: '' })
    try {
      const result = await repository.getRecipeDetail(recipeId)
      const lockedItem = store.getTodayMenu().find(item => item.recipeId === recipeId)
      const isSample = result.source === 'sample'
      const hasCookTime = result.recipe.cookTimeMin !== null && result.recipe.cookTimeMin !== '' && Number.isFinite(Number(result.recipe.cookTimeMin)) && Number(result.recipe.cookTimeMin) > 0
      const recipe = {
        ...result.recipe,
        isSample,
        cookTimeText: hasCookTime ? `${Number(result.recipe.cookTimeMin)}分钟` : '耗时待定',
        emoji: result.recipe.emoji || '🍳',
        iconPath: isSample ? '/images/recipes/teriyaki-chicken-rice.png' : recipeIconPath(result.recipe),
        cookwareIconPath: cookwareIconPath(result.recipe.cookwareHint),
        difficultyText: difficultyText(result.recipe.difficulty),
        sourceText: result.source === 'sample' ? '本地示例 · 非云端菜谱' : result.source === 'cache' ? '本地缓存' : '云端菜谱',
        sourceShortText: isSample ? '本地示例' : (result.recipe.source || (result.source === 'cache' ? '本地缓存' : '云端菜谱'))
      }
      this.recipe = recipe
      const servings = lockedItem ? lockedItem.servings : clampServings(recipe.servingsBase || 1)
      const hasScore = recipe.score !== undefined && recipe.score !== null && recipe.score !== '' && Number.isFinite(Number(recipe.score))
      this.setData({
        status: 'ready',
        recipe,
        scoreText: hasScore ? Number(recipe.score).toFixed(1) : '暂无评分',
        lastEatText: recipe.lastEatDate || '还没吃过',
        servings,
        ingredients: scaleIngredients(recipe.ingredients, recipe.servingsBase, servings),
        prepSteps: Array.isArray(recipe.prepSteps) ? recipe.prepSteps : [],
        cookSteps: this.stepViews(recipe.cookSteps),
        pitfallTips: Array.isArray(recipe.pitfallTips) ? recipe.pitfallTips : [],
        locked: Boolean(lockedItem),
        favorited: store.isRecipeFavorite(recipeId)
      })
      return result
    } catch (error) {
      this.setData({
        status: error && error.code === 'NOT_FOUND' ? 'empty' : 'error',
        errorMessage: error && error.code === 'CLOUD_ERROR' ? '菜谱加载失败，请检查网络后重试' : (error && error.message) || '菜谱加载失败'
      })
      return null
    }
  },
  stepViews(steps, completedSteps) {
    const completed = completedSteps || this.data.completedSteps
    return (Array.isArray(steps) ? steps : []).map((step, index) => {
      const hasDuration = step.durationMin !== null && step.durationMin !== undefined && step.durationMin !== '' && Number.isFinite(Number(step.durationMin))
      const durationShortText = hasDuration ? `${Number(step.durationMin)}分钟` : (step.durationRaw || '')
      const leftMeta = [step.heatLevel, durationShortText].filter(Boolean).join(' · ')
      return {
        ...step,
        numberText: String(index + 1).padStart(2, '0'),
        durationShortText,
        metaText: step.note ? (leftMeta ? `${leftMeta} | ${step.note}` : step.note) : leftMeta,
        durationText: step.durationRaw || (Number.isFinite(Number(step.durationMin)) && step.durationMin !== null ? `约 ${step.durationMin} 分钟` : ''),
        completed: Boolean(completed[index])
      }
    })
  },
  retry() {
    if (this.data.kind === 'public') return this.loadPublicRecipe()
    this.render()
  },
  goList() {
    wx.switchTab({ url: '/pages/dishes/dishes' })
  },
  setServings(value) {
    if (!this.recipe) return
    const servings = clampServings(value, this.data.servings)
    this.setData({
      servings,
      ingredients: scaleIngredients(this.recipe.ingredients, this.recipe.servingsBase, servings)
    })
    if (this.data.locked) store.updateTodayMenuServings(this.data.recipeId, servings)
  },
  decreaseServings() {
    this.setServings(this.data.servings - 1)
  },
  increaseServings() {
    this.setServings(this.data.servings + 1)
  },
  toggleStep(e) {
    const index = Number(e.currentTarget.dataset.index)
    if (!this.recipe || !this.recipe.cookSteps[index]) return
    const completedSteps = { ...this.data.completedSteps, [index]: !this.data.completedSteps[index] }
    this.setData({ completedSteps, cookSteps: this.stepViews(this.recipe.cookSteps, completedSteps) })
  },
  setScreenOn(keepScreenOn, notify) {
    if (typeof wx.setKeepScreenOn !== 'function') {
      if (notify) {
        this.setData({ keepScreenOn: false })
        wx.showToast({ title: '当前版本不支持防熄屏', icon: 'none' })
      }
      return
    }
    const fail = () => {
      if (!notify) return
      this.setData({ keepScreenOn: false })
      wx.showToast({ title: '防熄屏开启失败，请重试', icon: 'none' })
    }
    try {
      wx.setKeepScreenOn({ keepScreenOn, fail })
    } catch (error) {
      fail()
    }
  },
  startCooking() {
    const steps = this.data.cookSteps || []
    if (!steps.length) {
      wx.showToast({ title: '暂无烹饪步骤', icon: 'none' })
      return false
    }
    const allDone = steps.every(item => item.completed)
    let targetIndex = 0
    let title = '开始烹饪，第 1 步'
    if (allDone) {
      const completedSteps = {}
      this.setData({ completedSteps, cookSteps: this.stepViews(this.recipe.cookSteps, completedSteps) })
      title = '重新开始，第 1 步'
    } else {
      targetIndex = steps.findIndex(item => !item.completed)
      title = targetIndex === 0 ? '开始烹饪，第 1 步' : `继续烹饪，第 ${targetIndex + 1} 步`
    }
    const scrollIntoView = `cook-step-${targetIndex + 1}`
    this.setData({ scrollIntoView: '' }, () => this.setData({ scrollIntoView }))
    this.setData({ keepScreenOn: true })
    this.setScreenOn(true, true)
    wx.showToast({ title, icon: 'none' })
    return true
  },
  toggleKeepScreen() {
    const keepScreenOn = !this.data.keepScreenOn
    this.setData({ keepScreenOn })
    this.setScreenOn(keepScreenOn, true)
  },
  onHide() {
    this.setScreenOn(false, false)
  },
  onUnload() {
    this.setScreenOn(false, false)
  },
  toggleFavorite() {
    if (!this.recipe || this.data.kind !== 'public') return
    const result = store.toggleRecipeFavorite(this.data.recipeId)
    this.setData({ favorited: result.favorited })
    wx.showToast({ title: result.favorited ? '已收藏' : '已取消收藏', icon: 'none' })
  },
  toggleMenu() {
    if (!this.recipe) return
    const result = store.toggleTodayMenu(this.recipe, this.data.servings)
    this.setData({ locked: result.locked })
    wx.showToast({ title: result.locked ? '已锁定到今日菜单' : '已移出今日菜单', icon: 'none' })
  },
  render() {
    if (this.data.kind !== 'personal') return
    const dish = store.getDish(this.data.id)
    if (!dish) {
      this.setData({ status: 'empty', dish: null })
      return
    }
    const records = store
      .getRecords()
      .filter(item => item.dishId === dish.id)
      .slice(0, 5)
      .map(item => ({ ...item, timeText: store.recordClock(item) }))
    this.setData({
      status: 'ready',
      dish: {
        ...dish,
        scoreText: dish.score ? Number(dish.score).toFixed(1) + ' 分' : '暂无评分',
        lastEatText: dish.lastEatDate || '还没吃过',
        mealTypesText: (dish.mealTypes || []).join(' · ') || '未设置',
        eatTypesText: (dish.eatTypes || []).join(' · ') || '未设置'
      },
      records
    })
  },
  openActions() {
    this.setData({ sheetOpen: true })
  },
  closeSheet() {
    this.setData({ sheetOpen: false })
  },
  noop() {},
  onEditTap() {
    this.setData({ sheetOpen: false }, () => this.edit())
  },
  onDeleteTap() {
    this.setData({ sheetOpen: false }, () => this.remove())
  },
  edit() {
    wx.navigateTo({ url: `/pages/dish-form/dish-form?id=${this.data.id}` })
  },
  chooseAttribution(e) {
    const value = e.currentTarget.dataset.value
    if (value !== 'anonymous' && value !== 'named') return
    this.setData({ attributionMode: value, submissionMessage: '' })
  },
  async submitRecipe() {
    if (this.data.submittingRecipe) return false
    const dish = this.data.kind === 'personal' ? store.getDish(this.data.id) : null
    if (!dish) {
      this.setData({ submissionMessage: '请先保存私房菜，再提交人工审核' })
      return false
    }
    this.setData({ submittingRecipe: true, submissionMessage: '' })
    try {
      if (!wx.cloud || typeof wx.cloud.callFunction !== 'function') throw new Error('当前环境不支持云端投稿')
      const response = await wx.cloud.callFunction({
        name: 'feedbackSubmit',
        data: {
          type: 'recipe_submission',
          submission: dish,
          attribution: {
            mode: this.data.attributionMode,
            nickname: this.data.attributionMode === 'named' ? store.getSettings().nickname : ''
          }
        }
      })
      const result = (response && response.result) || {}
      if (!result.ok) throw new Error(result.message || '投稿失败，请稍后重试')
      this.setData({ submissionMessage: '已提交，等待人工审核；不会直接公开' })
      wx.showToast({ title: '已提交人工审核', icon: 'none' })
      return true
    } catch (error) {
      console.error('投稿失败', error)
      this.setData({ submissionMessage: String((error && error.message) || '投稿失败，请稍后重试') })
      return false
    } finally {
      this.setData({ submittingRecipe: false })
    }
  },
  eat() {
    wx.navigateTo({ url: `/pages/record-form/record-form?dishId=${this.data.id}` })
  },
  openPlace(e) {
    const { name, lat, lng } = e.currentTarget.dataset
    const latitude = Number(lat)
    const longitude = Number(lng)
    if (!latitude || !longitude) return wx.showToast({ title: '这条没存定位，改记录时可以补一个', icon: 'none' })
    wx.openLocation({ latitude, longitude, name: name || '', scale: 18 })
  },
  remove() {
    wx.showModal({
      title: '删除这道菜？',
      content: '历史饮食记录仍会保留。',
      confirmColor: '#C84832',
      success: async res => {
        if (!res.confirm) return
        try {
          await store.deleteDish(this.data.id)
          wx.showToast({ title: '已删除' })
        } catch (error) {
          console.error(error)
          wx.showToast({ title: '删除失败，请重试', icon: 'none' })
        }
        setTimeout(() => wx.navigateBack(), 500)
      }
    })
  }
})
