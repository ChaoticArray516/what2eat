const INITIAL_INGREDIENTS = [
  { name: '番茄', checked: true },
  { name: '鸡蛋', checked: false },
  { name: '食盐', checked: false }
]

function summaryOf(ingredients) {
  const names = ingredients.filter(item => item.checked).map(item => item.name)
  return names.length ? names.join('、') : '无'
}

Page({
  data: {
    servings: 2,
    ingredients: INITIAL_INGREDIENTS,
    checkedSummary: summaryOf(INITIAL_INGREDIENTS),
    lastEvent: '尚未触发',
    eventLog: []
  },

  onLoad() {
    this.pushEvent('page load')
  },

  onServingsChange(event) {
    const servings = event.detail
    this.setData({ servings })
    this.pushEvent(`stepper.change → ${servings} 人份`)
  },

  onIngredientChange(event) {
    const name = event.currentTarget.dataset.name
    const checked = event.detail
    const ingredients = this.data.ingredients.map(item =>
      item.name === name ? Object.assign({}, item, { checked }) : item
    )
    this.setData({
      ingredients,
      checkedSummary: summaryOf(ingredients)
    })
    this.pushEvent(`checkbox.change → ${name} ${checked ? '勾选' : '取消'}`)
  },

  pushEvent(text) {
    const time = new Date().toTimeString().slice(0, 8)
    const eventLog = [`${time} ${text}`].concat(this.data.eventLog).slice(0, 5)
    this.setData({ lastEvent: text, eventLog })
  }
})
