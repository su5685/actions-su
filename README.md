# actions-su · OpenWrt 固件在线编译

整合了 `my-7581-build`、`my-9617-build`、`my-zwrt-build` 三个编译仓库，保留三个独立的 Actions 入口，配置按平台分目录管理，缓存 key 相互隔离。

## 目录结构

```
├── .github/workflows/
│   ├── build-7581.yml   # PonWrt · FiberHome HG5585F CU
│   ├── build-9617.yml   # RTL9617C · Youhua PT1570-R10 4GE
│   └── build-zwrt.yml   # ZWRT · Skyworth SK-D840N / SK-D847N
├── configs/
│   ├── 7581/fiberhome-hg5585f-cu.config
│   ├── 9617/youhua-pt1570-r10-4ge.config
│   ├── zwrt/sk740n.config      # Skyworth SK-D840N
│   └── zwrt/sk-d847n.config    # Skyworth SK-D847N
├── plugins.json         # 第三方插件 / feed 统一清单（改动只在此处）
├── scripts/apply_plugins.py
└── .gitattributes       # 强制 LF
```

## 编译入口

在 GitHub Actions 页面选择对应 workflow，点 **Run workflow**：

| Workflow | 上游源码 | 目标 / 机型 | 默认配置 |
| --- | --- | --- | --- |
| `Build PonWrt (FiberHome HG5585F CU)` | `pbs05/ponwrt@master` | `airoha/an7581` · `fiberhome_hg5585f-cu` | `configs/7581/fiberhome-hg5585f-cu.config` |
| `Build RTL9617C Firmware (Youhua PT1570-R10)` | `crysister/rtl9617c-immortalwrt@master` | `taurus/generic` · `youhua_pt1570_r10_4ge` | `configs/9617/youhua-pt1570-r10-4ge.config` |
| `Build ZWRT Firmware` | `fxfall/ZWRT@master` | `zte/zx279133` · `skyworth_sk-d840n` / `skyworth_sk-d847n` | `configs/zwrt/sk740n.config`（SK-D840N）/ `configs/zwrt/sk-d847n.config`（SK-D847N），通过 `config_file` 下拉选择 |

通用参数：`config_file`（配置文件路径）、`enable_ccache`（ccache + dl 缓存加速）、`upload_release`（7581 / 9617）；9617 另有 `use_rust_prebuilt`。kmod 相关选项分两种：ZWRT 为布尔 `all_kmods`（勾选后追加 `CONFIG_ALL_KMODS=y`，额外编译全部 kmod 并把 `bin/targets/zte/zx279133/packages` 打包为 `zwrt-kmods-packages.tar.zst`）；7581 / 9617 为下拉选项 `kmods_mode`：`none` 不额外编译，`archive` 全部编译并打包为 `[ponwrt|rtl9617c]-kmods-packages.tar.zst`，`embed` 全部编译并能编入固件的 kmod 由 `=m` 循环切换为 `=y` 直接装进固件 rootfs（镜像体积显著增大，模块会出现在 `/etc/modules.d` 开机尝试加载；若仍有 kmod 因依赖/冲突无法切为 `=y`，构建会在 Apply .config 阶段列出名单并报错终止）。

编译成功后自动发布到本仓库 Releases，产物含 `sysupgrade.itb`、`sha256sums` 与 `.manifest`。固件镜像文件名会自动插入构建日期（北京时间 `YYYYMMDD`），例如 `ponwrt-airoha-an7581-fiberhome_hg5585f-cu-20270102-squashfs-sysupgrade.itb`，`sha256sums` 中的对应条目同步更新。

## 配置方式

- **7581 / 9617**：`configs/<平台>/*.config` 为精简覆盖项，workflow 先复制上游基线（`configs/an7581.config` / `configs/taurus.config`），再叠加覆盖项，最后 `make defconfig`
- **ZWRT**：`configs/zwrt/sk740n.config`（SK-D840N）与 `configs/zwrt/sk-d847n.config`（SK-D847N）为完整 `.config`，仅机型行不同，通过 workflow 的 `config_file` 下拉选择；workflow 会就地从设备 `.mk` 与 `Config.in` 中移除强制带入的 `luci-app-zte-sqm` / `luci-theme-design`

缓存按平台目录做 `hashFiles` 隔离（改一个机型的配置不会使另外两个平台缓存失效）。**注意：GitHub Actions 缓存以仓库为单位，本仓库首次编译需重新建立 ccache / dl 缓存，因此首次耗时会比旧仓库长。**

## 第三方插件统一管理（`plugins.json`）

三个 workflow 在 `./scripts/feeds update -a` 之后都执行同一行：
```sh
python3 "$GITHUB_WORKSPACE/scripts/apply_plugins.py" <平台> "$PWD"
```
新增、替换或停用第三方插件只需编辑 `plugins.json`，无需改动任何 workflow 文件。

字段说明：
- `enabled`：`false` 可临时停用
- `platforms`：`["7581"]` / `["9617"]` / `["zwrt"]` 限定平台；省略或 `["*"]` 表示三个平台全部生效
- `type: "clone_replace"`：浅克隆 `repo`（可选 `branch`），替换源码树中的 `dest`（相对路径）；`strip_git: true` 时不复制 `.git`（用于 `package/` 下的插件）；可选 `subdir` 只稀疏克隆仓库里的某个子目录（如从 `huladabang/luci-theme-maofan` 取 `packages/luci-theme-maofan`）
- `type: "feed_source"`：向 `feeds.conf.default` 追加一行 `line`（如 `src-git extra https://...`）并单独 update 该 feed

示例：给三个平台都替换成 dl12345 版 mwan3，只需加入：
```json
{
  "name": "dl12345 mwan3",
  "type": "clone_replace",
  "repo": "https://github.com/dl12345/mwan3.git",
  "branch": "openwrt-25.12",
  "dest": "feeds/routing/mwan3"
}
```
当前清单的 8 项均为 `["*"]` 全平台生效：dl12345 `mwan3`、`luci-app-mwan3`、Enceka `luci-app-airoha-npu`，`huladabang/luci-theme-maofan` 仓库按子目录取出的 `luci-theme-maofan`、`luci-app-maofan`、`maofan-data`、`maofan-stun`（其 GL.iNet 专用 `maofan-screen` 未收录），以及 `su5685/luci-app-vlucky`。源码会进入三个平台的构建树，但是否真正编入固件仍由各平台 `configs/<平台>/*.config` 中的 `CONFIG_PACKAGE_*` 决定（目前仅 7581 的 5585 配置启用了 `mwan3`、`luci-app-mwan3`、`luci-i18n-mwan3-zh-cn` 与 `luci-app-airoha-npu`、`luci-i18n-airoha-npu-zh-cn`；9617 / ZWRT 未启用；maofan 系列与 vlucky 尚未在任何平台启用）。

## 平台兼容修复（各 workflow 保留）

- 7581：修复 `pon_userspace` 的 Rust 构建宏路径，Rust 构建指向宿主 rustup cargo
- 9617：递归拉取 `feeds/rtl9617c` 子模块；下载前清理 `dl/go-mod-cache` 避免残缺 Go 模块
- ZWRT：移除设备包中强制选中的 `luci-app-zte-sqm` 与 `luci-theme-design`

旧仓库 `my-7581-build`、`my-9617-build`、`my-zwrt-build` 保留不动，原有 Release 与历史仍可访问。独立插件 `mwan5` 位于 `su5685/mwan`。
