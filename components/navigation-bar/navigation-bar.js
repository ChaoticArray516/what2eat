Component({
  options: {
    multipleSlots: true // 在组件定义时的选项中启用多slot支持
  },
  /**
   * 组件的属性列表
   */
  properties: {
    extClass: {
      type: String,
      value: ''
    },
    title: {
      type: String,
      value: ''
    },
    background: {
      type: String,
      value: ''
    },
    color: {
      type: String,
      value: ''
    },
    back: {
      type: Boolean,
      value: true
    },
    loading: {
      type: Boolean,
      value: false
    },
    homeButton: {
      type: Boolean,
      value: false
    },
    animated: {
      // 显示隐藏的时候opacity动画效果
      type: Boolean,
      value: true
    },
    show: {
      // 显示隐藏导航，隐藏的时候navigation-bar的高度占位还在
      type: Boolean,
      value: true,
      observer: '_showChange'
    },
    // back为true的时候，返回的页面深度
    delta: {
      type: Number,
      value: 1
    }
  },
  /**
   * 组件的初始数据
   */
  data: {
    displayStyle: ''
  },
  lifetimes: {
    attached() {
      const rect = wx.getMenuButtonBoundingClientRect()
      const platform = (wx.getDeviceInfo() || wx.getSystemInfoSync()).platform
      const isAndroid = platform === 'android'
      const info = wx.getWindowInfo() || wx.getSystemInfoSync()
      const windowWidth = info.windowWidth
      const safeArea = info.safeArea || {}
      /**
       * 状态栏高度：优先 statusBarHeight，退回 safeArea.top。
       *
       * 不能用「是开发者工具 / 是安卓」来决定要不要用 JS 值 —— profile 页走 WebView 渲染时，
       * 同一份 getWindowInfo 拿到的 safeArea.top 会是 0，内联的 `padding-top: 0px`
       * 又把 wxss 里那句 env(safe-area-inset-top) 覆盖掉，导航条整体顶到状态栏底下，
       * 标题被裁掉上半截（看着像字体发虚）。Skyline 页面拿得到值，所以只有那一页出问题。
       *
       * 现在两种渲染器用同一个值；拿不到（0）时返回空串，交回 wxss 的 env() 兜底。
       */
      const statusBarHeight = Number(info.statusBarHeight) || Number(safeArea.top) || 0
      this.setData({
        ios: !isAndroid,
        innerPaddingRight: `padding-right: ${windowWidth - rect.left}px`,
        leftWidth: `width: ${windowWidth - rect.left}px`,
        safeAreaTop:
          statusBarHeight > 0
            ? `height: calc(var(--height) + ${statusBarHeight}px); padding-top: ${statusBarHeight}px`
            : ''
      })
    }
  },
  /**
   * 组件的方法列表
   */
  methods: {
    _showChange(show) {
      const animated = this.data.animated
      let displayStyle = ''
      if (animated) {
        displayStyle = `opacity: ${show ? '1' : '0'};transition:opacity 0.5s;`
      } else {
        displayStyle = `display: ${show ? '' : 'none'}`
      }
      this.setData({
        displayStyle
      })
    },
    back() {
      const data = this.data
      if (data.delta) {
        wx.navigateBack({
          delta: data.delta
        })
      }
      this.triggerEvent('back', { delta: data.delta }, {})
    }
  }
})
