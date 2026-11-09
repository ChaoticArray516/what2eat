const store = require('../../utils/store')

Page({
  data: { places: [], summary: '' },
  onShow() {
    // 先画本地缓存，云同步回来再刷一遍 —— 和菜品详情页一个路子，别为等网络白屏
    this.render()
    store.syncThen(() => this.render())
  },
  render() {
    const stats = store.placeStatsFromRecords(store.getRecords())
    // 视图层只负责拼展示字符串，wxml 里不写 toFixed / slice 这类表达式
    const places = stats.map(item => ({
      ...item,
      scoreText: item.score ? Number(item.score).toFixed(1) : '—',
      lastText: item.lastDate ? `${item.lastDate.slice(5, 7)}-${item.lastDate.slice(8, 10)}` : '—',
      // 手填的店名没有坐标，导航按钮就不该出现
      canNav: !!(item.lat && item.lng)
    }))
    const meals = places.reduce((sum, item) => sum + item.count, 0)
    this.setData({
      places,
      summary: places.length ? `共 ${places.length} 家店 · ${meals} 餐` : ''
    })
  },
  /** 和记录页、菜品详情页同一个动作：有坐标才跳地图 */
  openPlace(e) {
    const { name, lat, lng } = e.currentTarget.dataset
    const latitude = Number(lat)
    const longitude = Number(lng)
    if (!latitude || !longitude) return
    wx.openLocation({ latitude, longitude, name: name || '', scale: 18 })
  }
})
