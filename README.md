# actions-su · OpenWrt 固件在线编译

整合了 `my-7581-build`、`my-9617-build`、`my-zwrt-build` 三个编译仓库，保留三个独立的 Actions 入口，配置按平台分目录管理，缓存 key 相互隔离。

## 目录结构

```
├── .github/workflows/
│   ├── build-7581.yml   # PonWrt · FiberHome HG5585F CU
│   ├── build-9617.yml   # RTL9617C · Youhua PT1570-R10 4GE
│   └── build-zwrt.yml   # ZWRT · Skyworth SK-D840N
├── configs/
│   ├── 7581/fiberhome-hg5585f-cu.config
│   ├── 9617/youhua-pt1570-r10-4ge.config
│   └── zwrt/sk740n.config
└── .gitattributes       # 强制 LF
```

## 编译入口

在 GitHub Actions 页面选择对应 workflow，点 **Run workflow**：

| Workflow | 上游源码 | 目标 / 机型 | 默认配置 |
| --- | --- | --- | --- |
| `Build PonWrt (FiberHome HG5585F CU)` | `pbs05/ponwrt@master` | `airoha/an7581` · `fiberhome_hg5585f-cu` | `configs/7581/fiberhome-hg5585f-cu.config` |
| `Build RTL9617C Firmware (Youhua PT1570-R10)` | `crysister/rtl9617c-immortalwrt@master` | `taurus/generic` · `youhua_pt1570_r10_4ge` | `configs/9617/youhua-pt1570-r10-4ge.config` |
| `Build ZWRT Firmware` | `fxfall/ZWRT@next` | `zte/zx279133` · `skyworth_sk-d840n` | `configs/zwrt/sk740n.config` |

通用参数：`config_file`（配置文件路径）、`enable_ccache`（ccache + dl 缓存加速）；另按平台有 `use_rust_prebuilt`（9617）、`all_kmods`（ZWRT）、`upload_release`（7581 / 9617）。

编译成功后自动发布到本仓库 Releases，产物含 `sysupgrade.itb`、`sha256sums` 与 `.manifest`。

## 配置方式

- **7581 / 9617**：`configs/<平台>/*.config` 为精简覆盖项，workflow 先复制上游基线（`configs/an7581.config` / `configs/taurus.config`），再叠加覆盖项，最后 `make defconfig`
- **ZWRT**：`configs/zwrt/sk740n.config` 为完整 `.config`；workflow 会就地从设备 `.mk` 与 `Config.in` 中移除强制带入的 `luci-app-zte-sqm` / `luci-theme-design`

缓存按平台目录做 `hashFiles` 隔离（改一个机型的配置不会使另外两个平台缓存失效）。**注意：GitHub Actions 缓存以仓库为单位，本仓库首次编译需重新建立 ccache / dl 缓存，因此首次耗时会比旧仓库长。**

## 第三方源码处理

- 7581：feeds 中替换 dl12345 版 `mwan3` / `luci-app-mwan3`，并克隆 Enceka `luci-app-airoha-npu` 到 `package/`，同时修复 `pon_userspace` 的 Rust 构建宏路径
- 9617：递归拉取 `feeds/rtl9617c` 子模块并以宿主 rustup cargo 构建；下载前清理 `dl/go-mod-cache` 避免残缺 Go 模块
- ZWRT：移除设备包中强制选中的 `luci-app-zte-sqm` 与 `luci-theme-design`

旧仓库 `my-7581-build`、`my-9617-build`、`my-zwrt-build` 保留不动，原有 Release 与历史仍可访问。独立插件 `mwan5` 位于 `su5685/mwan`。
