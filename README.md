# 卡牌轮盘 · 网页版

《卡牌轮盘》（Cards Roulette）的 Web 导出构建，由 Godot 4.7.1 从主仓库 `CardsRoulette` 的 `Web` 导出预设生成，通过 GitHub Pages 直接运行。

- 版本：1.6.1-Beta
- 引擎：Godot 4.7.1 stable（GL Compatibility / 单线程 Web 构建）
- 在线游玩：`https://lqh-zero.github.io/CardsRoulette-Web/`

## 体积

| 文件 | 原始导出 | 瘦身后 |
| --- | --- | --- |
| index.pck | 38.4 MB | 19.7 MB |
| index.wasm | 37.7 MB（gzip 后 10.2 MB） | 27.3 MB（gzip 后 7.0 MB） |
| 首屏实际传输 | ~49 MB | **~26 MB** |

## 网页版做了哪些瘦身

全部在构建副本里完成，**主仓库的源资源一个字节都没改**，桌面 / 安卓构建不受影响：

1. **字体子集化**：`unifont.otf` 保留 GBK 全量字符（约 2.1 万字，玩家名不会变豆腐块），`Lyusung` / `Chusung` 只保留项目实际用到的字。9.4 MB → 4.5 MB。
2. **BGM 重编码**：8 首 ogg 统一 44.1kHz / 96kbps，16.8 MB → 12.1 MB。
3. **开场视频替换**：网页版本来就不播放 Theora 视频（`启动Logo.gd` 用静态 Logo 代替），把 3 MB 的 `Logo动画.ogv` 换成 1 帧占位，场景引用不报错。
4. **贴图有损导入**：67 张 32KB 以上的贴图改为有损 WebP（统一 0.85）。卡牌图标 512×512 无损时单张约 143KB，有损后 33KB。噪点底图 `bg.png` 保持无损。
5. **使用音效降码率**：`音效/使用/` 9 个道具音效原为 350kbps 立体声，改 96kbps 单声道，1.85 MB → 0.47 MB（短音效无可闻差异）。
6. **排除非游戏资源**：`.screenshots`、`文档`、`测试` 等目录不进包。
7. **自编译轻量引擎模板**：从 4.7.1-stable 源码裁掉 3D/XR/VR、WebRTC/WebSocket/ENet、CSG/GridMap/导航、glTF/FBX、Basis/ASTC/ETC/BC 贴图编解码、zip/regex/noise/jsonrpc/VisualShader、Embree 光线投射、Lightmap 等模块，wasm 从 37.7 MB 降到 27.3 MB。产物在 Releases：`web-template-4.7.1-lite`。

## 重新构建

```bash
# 一条命令：复制副本 → 资源瘦身 → 导入 → 导出到本仓库
tools/build-web.sh

# 然后提交发布
git add -A && git commit -m "build: 更新网页版构建" && git push
```

脚本默认路径：

- 主仓库 `/home/user/Projects/CardsRoulette`
- 构建副本 `/home/user/Projects/.web-build/CardsRoulette`（可随时删除，重新构建会重建）
- 产物输出到本仓库根目录

可用环境变量覆盖：`SRC=`、`STAGE=`、`OUT=`、`GODOT=`。BGM 码率在脚本顶部 `BGM_BITRATE` 调整。

### 版本已锁定（VERSION.lock.json）

当前网页版锁定在 **Godot 4.7.1-stable + 轻量 Web 模板 4.7.1**，直到下次正式更新前都使用这一版：

- 模板本地备份：`.templates/godot-web-lite-4.7.1.zip`（不入 git，7.1 MB）
- 校验值与体积记录：`VERSION.lock.json`
- `tools/build-web.sh` 现在**自动**使用这个备份模板，不带任何参数也能复现一致产物
- 需要临时回退官方模板：`TEMPLATE_ZIP=official tools/build-web.sh`
- 重新编译模板：`tools/build-template-lite.sh`（需 godot 源码 + emsdk 4.0.11）

**正式更新流程**：换模板 → 复制到 `.templates/` → 更新 `VERSION.lock.json` 的 sha256 → 上传新 Release → 重新构建并推送。

### 使用自编译引擎模板

```bash
gh release download web-template-4.7.1-lite -R lqh-Zero/CardsRoulette-Web \
  -p '*.zip' -O /tmp/godot-web-lite.zip
TEMPLATE_ZIP=/tmp/godot-web-lite.zip tools/build-web.sh
```

`TEMPLATE_ZIP` 只写进构建副本的 `export_presets.cfg`，不覆盖全局模板目录，
也不影响桌面/安卓构建；不传该变量时仍用官方模板。

## PWA（第二次打开秒进）

构建时会把 Web 预设的 `progressive_web_app/enabled` 打开（只改构建副本，不动主仓库），
导出 `index.manifest.json`、`index.service.worker.js`、三档图标（由 `Logo/icon.png` 生成）。

- **首次访问**：照常下载约 30 MB，加载完成后 Service Worker 把整包写进缓存。
- **之后访问**：直接走缓存，实测本机二次加载 0.3 秒；断网也能启动。
- **更新版本**：Service Worker 的 `CACHE_VERSION` 由构建内容生成，新包推送后缓存自动失效重建。
- 手机浏览器可「添加到主屏幕」，以独立窗口横屏运行。

## 已知取舍

- 字体子集覆盖 GBK，极少数超出 GBK 的生僻字在网页版会缺字（桌面版仍用完整字体）。
- BGM 96kbps 有轻微高频损失，需要更高保真可把 `BGM_BITRATE` 改成 `128k`（首屏 +2 MB）。
- 首次加载仍需下载约 30 MB；之后由 Service Worker 接管，秒开且可离线。
