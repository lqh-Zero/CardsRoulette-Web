#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""网页版资源优化：只读主仓库，把优化后的资源写进构建副本。

做三件事，都不碰原项目：
1. 字体子集化：unifont 覆盖 GBK 全量（约 2.1 万字，玩家名不会变豆腐块），
   Lyusung / Chusung 只保留项目实际用到的字。
2. 大图改有损 WebP 导入：只改构建副本里的 .png.import，不改源图。
3. 生成项目字符集，供字体子集使用。
"""
import os
import re
import sys

from fontTools.ttLib import TTFont, newTable
from fontTools.subset import main as pyftsubset_main

TEXT_EXT = (".gd", ".tscn", ".tres", ".csv", ".bbcode", ".txt", ".json", ".md")
SKIP_DIRS = {".git", ".godot", ".screenshots", "文档", "测试", ".uploads",
             ".trae-html-share-packages", ".migration"}

# 有损质量：卡牌图标在卡面上显示不到 200px，0.85 已足够；其余大图同为 0.85
QUALITY_CARD_ICON = "0.85"
QUALITY_OTHER = "0.85"
# 低于该体积的贴图不值得有损（省不下几百字节，反而可能糊）
MIN_TEXTURE_BYTES = 32 * 1024
# 噪点底图压缩收益低、痕迹明显，保持无损
KEEP_LOSSLESS = {"游戏/bg.png"}
# 使用类音效源文件是 350kbps 立体声，实际只需要单声道 96k
SFX_DIR = "音效/使用"
SFX_BITRATE = "96k"


def collect_chars(src: str) -> set[str]:
    chars: set[str] = set()
    for dp, dns, fns in os.walk(src):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for f in fns:
            if f.endswith(TEXT_EXT):
                try:
                    with open(os.path.join(dp, f), encoding="utf-8") as fh:
                        chars |= set(fh.read())
                except (UnicodeDecodeError, OSError):
                    pass
    chars |= {chr(c) for c in range(0x20, 0x7F)}
    chars |= set("，。！？；：、“”‘’（）《》〈〉【】—…·～￥％＃＠＆＊＋－×÷≤≥≠→←↑↓★☆●○◆◇▲▼■□♪♫")
    return {c for c in chars if c.isprintable()}


def gbk_chars() -> set[str]:
    """GBK 全量字符，保证玩家输入的绝大多数中文名字都能显示。"""
    out = set()
    for hi in range(0x81, 0xFF):
        for lo in range(0x40, 0xFF):
            try:
                out.add(bytes([hi, lo]).decode("gbk"))
            except UnicodeDecodeError:
                pass
    return out


def gb2312_level1() -> set[str]:
    """GB2312 一级汉字（3755 个常用字）。

    Lyusung / Chusung 用来显示玩家名、贡献者名这类用户输入文本，
    必须覆盖常用字，否则会缺字；这两个字体本身不含的生僻字由 unifont 兜底。
    """
    out = set()
    for hi in range(0xB0, 0xD8):
        for lo in range(0xA1, 0xFF):
            try:
                out.add(bytes([hi, lo]).decode("gb2312"))
            except UnicodeDecodeError:
                pass
    return out


def subset_font(src: str, dst: str, chars: set[str]) -> None:
    text_file = dst + ".chars.txt"
    with open(text_file, "w", encoding="utf-8") as fh:
        fh.write("".join(sorted(chars)))
    try:
        argv = [src, f"--text-file={text_file}", f"--output-file={dst}",
                "--layout-features=*", "--no-hinting", "--name-IDs=*"]
        try:
            pyftsubset_main(argv)
        except Exception:
            # 少数老字体的 OS/2 表声明版本 5 但实际长度只到 v4，先修表再子集
            font = TTFont(src, lazy=True)
            raw = font.reader["OS/2"]
            patched = b"\x00\x04" + raw[2:]
            table = newTable("OS/2")
            table.decompile(patched, font)
            font["OS/2"] = table
            fixed = dst + ".fixed.ttf"
            font.save(fixed)
            pyftsubset_main([fixed, f"--text-file={text_file}",
                             f"--output-file={dst}", "--layout-features=*",
                             "--no-hinting", "--name-IDs=*"])
            os.remove(fixed)
    finally:
        os.remove(text_file)
    before, after = os.path.getsize(src), os.path.getsize(dst)
    print(f"  字体 {os.path.basename(src):14} {before/1048576:5.2f}MB -> {after/1048576:5.2f}MB")


def patch_imports(stage: str) -> int:
    """把构建副本里的大图导入设置改为有损 WebP（源图不动）。"""
    count = 0
    for dp, dns, fns in os.walk(stage):
        dns[:] = [d for d in dns if d != ".godot"]
        for f in fns:
            if not f.endswith(".png.import"):
                continue
            imp = os.path.join(dp, f)
            png = imp[:-len(".import")]
            rel = os.path.relpath(png, stage).replace(os.sep, "/")
            if rel in KEEP_LOSSLESS or not os.path.exists(png):
                continue
            if os.path.getsize(png) < MIN_TEXTURE_BYTES:
                continue
            quality = QUALITY_CARD_ICON if rel.startswith("游戏/卡牌/图标/") else QUALITY_OTHER
            with open(imp, encoding="utf-8") as fh:
                text = fh.read()
            new = re.sub(r"compress/mode=\d+", "compress/mode=1", text)
            new = re.sub(r"compress/lossy_quality=[\d.]+",
                         f"compress/lossy_quality={quality}", new)
            if new != text:
                with open(imp, "w", encoding="utf-8") as fh:
                    fh.write(new)
                count += 1
    return count


def recompress_sfx(stage: str) -> None:
    """使用类音效降码率：350kbps 立体声 → 96k 单声道（只改构建副本）。

    这些音效都是道具使用时播一次的短音效（<1 秒），高码率和立体声纯属浪费。
    """
    import subprocess

    folder = os.path.join(stage, SFX_DIR)
    if not os.path.isdir(folder):
        return
    names = [f for f in sorted(os.listdir(folder)) if f.endswith(".ogg")]
    before_sum = after_sum = 0
    for name in names:
        path = os.path.join(folder, name)
        before_sum += os.path.getsize(path)
        tmp = path + ".tmp.ogg"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", path, "-vn",
             "-ac", "1", "-ar", "44100", "-c:a", "libvorbis", "-b:a", SFX_BITRATE, tmp],
            check=True)
        os.replace(tmp, path)
        after_sum += os.path.getsize(path)
    if names:
        print(f"  使用音效 {len(names)} 个 {before_sum/1048576:.2f}MB -> {after_sum/1048576:.2f}MB")


def enable_pwa(src: str, stage: str) -> None:
    """开启 PWA：生成三档图标并写入构建副本的导出预设。

    PWA 打开后 Godot 会导出 manifest.json + service worker，
    第二次打开直接走缓存（首次仍需下载整包）。
    只改构建副本，主仓库的 export_presets.cfg 不动。
    """
    from PIL import Image

    icon_src = os.path.join(src, "Logo/icon.png")
    if not os.path.exists(icon_src):
        print("  跳过 PWA：找不到 Logo/icon.png")
        return
    image = Image.open(icon_src).convert("RGBA")
    for size in (144, 180, 512):
        out = os.path.join(stage, "资源", f"pwa-{size}.png")
        # 量化成 256 色调色板：512 图标从 ~430KB 降到几十 KB，纯色 Logo 观感无损
        icon = image.resize((size, size), Image.LANCZOS)
        icon.convert("P", palette=Image.ADAPTIVE, colors=256).save(out, optimize=True)

    preset = os.path.join(stage, "export_presets.cfg")
    with open(preset, encoding="utf-8") as fh:
        text = fh.read()
    text = text.replace("progressive_web_app/enabled=false",
                        "progressive_web_app/enabled=true")
    for size in (144, 180, 512):
        text = re.sub(rf'progressive_web_app/icon_{size}x{size}="[^"]*"',
                      f'progressive_web_app/icon_{size}x{size}="res://资源/pwa-{size}.png"',
                      text)
    with open(preset, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("  PWA 已开启：manifest + service worker + 三档图标")


def main() -> int:
    if len(sys.argv) != 3:
        print("用法: prepare_assets.py <主仓库> <构建副本>")
        return 2
    src, stage = sys.argv[1], sys.argv[2]

    chars = collect_chars(src)
    print(f"项目字符集: {len(chars)}")

    print("字体子集化:")
    font_dir = os.path.join(stage, "资源")
    subset_font(os.path.join(src, "资源/unifont.otf"),
                os.path.join(font_dir, "unifont.otf"), chars | gbk_chars())
    # 显示字体要能打出玩家名 / 贡献者名，补一级汉字
    display_chars = chars | gb2312_level1()
    subset_font(os.path.join(src, "资源/Lyusung.ttf"),
                os.path.join(font_dir, "Lyusung.ttf"), display_chars)
    subset_font(os.path.join(src, "资源/Chusung.ttf"),
                os.path.join(font_dir, "Chusung.ttf"), display_chars)

    print(f"有损 WebP 贴图: {patch_imports(stage)} 张")
    recompress_sfx(stage)
    enable_pwa(src, stage)
    return 0


if __name__ == "__main__":
    sys.exit(main())
