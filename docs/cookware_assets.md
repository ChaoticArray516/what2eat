# 菜品与锅具图标来源

以下 SVG 均为 what2eat 项目自绘，无第三方素材；随项目 MIT LICENSE 提供。图形统一使用 96×96 画布，文字始终与图标同时展示，不依赖图形表达唯一信息。

- `images/recipes/`：`meat.svg`、`seafood.svg`、`vegetable.svg`、`soup.svg`、`staple.svg`、`breakfast.svg`、`dessert.svg`、`drink.svg`、`general.svg`。
  - 使用范围：首页公共候选、公共菜谱列表和公共详情菜品图标。
  - 映射：`utils/recipe_visuals.js` 按有效 `iconKey`、主食材与分类确定性选择，未知项回退 `general.svg`。
- `images/cookware/`：`pot.svg`、`wok.svg`、`pan.svg`、`steamer.svg`、`rice-cooker.svg`、`air-fryer.svg`。
  - 使用范围：`pages/dish-detail/` 的锅具提示。
  - 映射：按源菜谱明确 `cookwareHint` 选择，未知或空提示回退 `pot.svg`。
