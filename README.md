# 卡牌轮盘 · 网页版

《卡牌轮盘》（Cards Roulette）的 Web 导出构建，由 Godot 4.7.1 从主仓库 `CardsRoulette` 的 `Web` 导出预设生成，通过 GitHub Pages 直接运行。

- 版本：1.6.1-Beta
- 引擎：Godot 4.7.1 stable（GL Compatibility / 单线程 Web 构建）
- 构建方式：`Web` 预设，`thread_support=false`

## 在线游玩

启用 Pages 后访问：`https://lqh-zero.github.io/CardsRoulette-Web/`

## 更新构建

在主仓库里重新导出，然后把产物同步过来：

```bash
# 1. 导出（在主仓库根目录）
godot --headless --path /home/user/Projects/CardsRoulette \
  --export-release "Web" /home/user/Projects/CardsRoulette-Web/index.html

# 2. 提交并推送
cd /home/user/Projects/CardsRoulette-Web
git add -A && git commit -m "build: 更新网页版构建" && git push
```

## 说明

本仓库只存放构建产物，源码在主仓库 `CardsRoulette`。首次加载需要下载约 77 MB 资源（wasm 38 MB + pck 39 MB），建议在宽带环境下游玩。
