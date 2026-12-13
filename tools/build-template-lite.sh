#!/usr/bin/env bash
# 重新编译「轻量 Web 模板」。只有需要更新模板时（升级引擎、调整裁剪模块）才运行。
# 产物：bin/godot.web.template_release.wasm32.nothreads.zip
# 编译完成后请把它复制到 .templates/ 并更新 VERSION.lock.json 里的 sha256。
#
# 依赖：
#   - Godot 4.7.1-stable 源码（--depth 1，tag 4.7.1-stable）
#   - emsdk 4.0.11（Godot 4.7 要求 >= 4.0.0）
#   - scons（pip install scons）
#
# 注意：必须用 lto=thin。lto=full 在 4GB 内存机器上链接会被内核 SIGKILL。

set -euo pipefail

SRC="${SRC:-/home/user/Projects/.engine/godot-src}"
EMSDK="${EMSDK:-/home/user/Projects/.engine/emsdk}"

cd "$SRC"
# shellcheck disable=SC1091
source "$EMSDK/emsdk_env.sh" >/dev/null 2>&1

# 剔除原则：项目里没有任何 .tscn/.gd 引用的能力才裁。
# 保留清单见 README「保留模块」一节，改动前务必对照。
scons platform=web target=template_release threads=no dlink_enabled=no \
  disable_3d=yes lto=thin \
  module_astcenc_enabled=no module_basis_universal_enabled=no module_betsy_enabled=no \
  module_bmp_enabled=no module_camera_enabled=no module_csg_enabled=no module_cvtt_enabled=no \
  module_dds_enabled=no module_enet_enabled=no module_etcpak_enabled=no module_fbx_enabled=no \
  module_glslang_enabled=no module_gltf_enabled=no module_godot_physics_3d_enabled=no \
  module_gridmap_enabled=no module_hdr_enabled=no module_interactive_music_enabled=no \
  module_jolt_physics_enabled=no module_jsonrpc_enabled=no module_ktx_enabled=no \
  module_lightmapper_rd_enabled=no module_meshoptimizer_enabled=no \
  module_mobile_vr_enabled=no module_multiplayer_enabled=no \
  module_navigation_2d_enabled=no module_navigation_3d_enabled=no module_noise_enabled=no \
  module_objectdb_profiler_enabled=no module_openxr_enabled=no module_raycast_enabled=no \
  module_regex_enabled=no module_svg_enabled=no module_tga_enabled=no \
  module_text_server_fb_enabled=no module_tinyexr_enabled=no module_upnp_enabled=no \
  module_vhacd_enabled=no module_visual_shader_enabled=no module_webrtc_enabled=no \
  module_websocket_enabled=no module_webxr_enabled=no module_xatlas_unwrap_enabled=no \
  module_zip_enabled=no -j"$(nproc)"

echo "产物：$SRC/bin/godot.web.template_release.wasm32.nothreads.zip"
