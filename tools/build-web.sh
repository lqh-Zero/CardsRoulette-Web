#!/usr/bin/env bash
# 网页版构建：从主仓库复制一份临时副本 → 资源瘦身 → Godot 导出 → 产物落在本仓库。
# 只读主仓库，不修改任何源资源，桌面/安卓构建完全不受影响。
#
# 用法：
#   tools/build-web.sh            # 默认路径构建
#   SRC=/path/to/CardsRoulette STAGE=/tmp/x OUT=/path/to/repo tools/build-web.sh

set -euo pipefail

SRC="${SRC:-/home/user/Projects/CardsRoulette}"
STAGE="${STAGE:-/home/user/Projects/.web-build/CardsRoulette}"
OUT="${OUT:-$(cd "$(dirname "$0")/.." && pwd)}"
GODOT="${GODOT:-godot}"

BGM_BITRATE="96k"     # BGM 重编码码率：96k 听感基本无损，体积约为原来的一半
EXCLUDE=(.git .godot .screenshots 文档 测试 .uploads .trae-html-share-packages .migration)

echo "== 1/5 复制项目到构建副本（排除测试/截图/文档） =="
rm -rf "$STAGE"
mkdir -p "$STAGE"
RSYNC_ARGS=(-a --exclude '名单后台.html')
for d in "${EXCLUDE[@]}"; do RSYNC_ARGS+=(--exclude "$d"); done
rsync "${RSYNC_ARGS[@]}" "$SRC/" "$STAGE/"

echo "== 2/5 字体子集 + 大图有损导入 =="
python3 "$OUT/tools/prepare_assets.py" "$SRC" "$STAGE"

echo "== 3/5 BGM 重编码（$BGM_BITRATE）与 Logo 视频占位 =="
mkdir -p "$STAGE/BGM"
for f in "$SRC"/BGM/*.ogg; do
  name="$(basename "$f")"
  # 部分曲目是 96kHz 采样，统一重采样到 44.1kHz 才能走 libvorbis
  ffmpeg -v error -y -i "$f" -vn -ar 44100 -ac 2 -c:a libvorbis -b:a "$BGM_BITRATE" "$STAGE/BGM/$name"
done
# 网页版不播放开场视频（启动Logo.gd 用静态 Logo 代替），这里换成 1 帧占位，
# 保证场景引用的资源存在，同时把这 3MB 从包里拿掉
ffmpeg -v error -y -f lavfi -i color=black:s=32x18:d=0.1 -c:v libtheora -q:v 1 "$STAGE/Logo/Logo动画.ogv"

echo "== 4/5 导入资源 =="
"$GODOT" --headless --path "$STAGE" --import >/tmp/web-build-import.log 2>&1 || true

echo "== 5/5 导出 Web =="
rm -f "$OUT/index.pck"
# 模板选择：默认用仓库内固定的轻量模板（.templates/ 下，不入 git），
# 保证「下次正式更新前」每次构建产出一致；TEMPLATE_ZIP 可显式覆盖，
# 传 TEMPLATE_ZIP=official 则回退官方模板。
# 只写进构建副本的 export_presets.cfg，不动主仓库、也不动全局模板目录。
LOCKED_TEMPLATE="$OUT/.templates/godot-web-lite-4.7.1.zip"
if [ -z "${TEMPLATE_ZIP:-}" ] && [ -f "$LOCKED_TEMPLATE" ]; then
  TEMPLATE_ZIP="$LOCKED_TEMPLATE"
fi
if [ "${TEMPLATE_ZIP:-}" = "official" ]; then
  TEMPLATE_ZIP=""
  echo "  使用官方模板"
fi
if [ -n "${TEMPLATE_ZIP:-}" ]; then
  if [ ! -f "$TEMPLATE_ZIP" ]; then
    echo "找不到模板：$TEMPLATE_ZIP" >&2
    exit 1
  fi
  python3 - "$STAGE/export_presets.cfg" "$TEMPLATE_ZIP" <<'PY'
import re, sys

cfg, zip_path = sys.argv[1], sys.argv[2]
text = open(cfg, encoding="utf-8").read()
match = re.search(r'\[preset\.(\d+)\]\s*\nname="Web"', text)
if not match:
    raise SystemExit("构建副本里找不到 Web 预设")
head = f"[preset.{match.group(1)}.options]"
start = text.index(head)
end = text.find("\n[", start + 1)
end = len(text) if end == -1 else end
block = re.sub(r'custom_template/release="[^"]*"',
               f'custom_template/release="{zip_path}"', text[start:end])
open(cfg, "w", encoding="utf-8").write(text[:start] + block + text[end:])
print("  使用自定义模板:", zip_path)
PY
fi
"$GODOT" --headless --path "$STAGE" --export-release "Web" "$OUT/index.html" >/tmp/web-build-export.log 2>&1 || true
if [ ! -f "$OUT/index.pck" ]; then
  echo "导出失败，日志见 /tmp/web-build-export.log" >&2
  tail -20 /tmp/web-build-export.log >&2
  exit 1
fi

python3 - "$OUT" <<'PY'
import os, sys
out = sys.argv[1]
for f in ("index.wasm", "index.pck"):
    p = os.path.join(out, f)
    if os.path.exists(p):
        print(f"  {f:11} {os.path.getsize(p)/1048576:6.2f}MB")
PY
echo "完成：$OUT/index.html"
