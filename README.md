<p align="center">
  <img src="app/launcher/icon.jpg" width="140" alt="rpynx-switch2">
</p>

<h1 align="center">rpynx-switch2</h1>

<p align="center">
  <strong>在 Nintendo Switch 2 上原生运行 Ren'Py 视觉小说</strong><br>
  <sub>Ren'Py 8.5.3 · CPython 3.12.8 · 原生 1080p · 120 Hz + VRR · 简体中文界面</sub>
</p>

<p align="center">
  <a href="README.md">简体中文</a> · <a href="README.en.md">English</a>
</p>

<p align="center">
  <a href="https://github.com/Tiomehsh/rpynx-switch2/releases/latest"><img src="https://img.shields.io/github/v/release/Tiomehsh/rpynx-switch2?color=E60012" alt="Latest Release"></a>
  <img src="https://img.shields.io/badge/Platform-Nintendo%20Switch%202-E60012?logo=nintendoswitch&logoColor=white" alt="Nintendo Switch 2">
  <img src="https://img.shields.io/badge/Engine-Ren'Py%208.5.3-FF6B6B" alt="Ren'Py 8.5.3">
  <img src="https://img.shields.io/badge/Runtime-CPython%203.12.8-3776AB?logo=python&logoColor=white" alt="CPython 3.12.8">
  <img src="https://img.shields.io/badge/Display-1080p%20%C2%B7%20120Hz%20VRR-00C853" alt="1080p 120Hz VRR">
  <img src="https://img.shields.io/badge/License-MIT-blue" alt="MIT License">
</p>

> 基于 [nixentric/rpynx](https://github.com/nixentric/rpynx) 面向 Nintendo Switch 2（`ounce-devkit` / `libounce` / `ouncevk`）的原生移植版。本程序为非官方自制软件，与 Ren'Py 及任天堂无关联，仅用于运行合法获取的无 DRM Ren'Py 游戏。

---

## 核心特性

- **原生 Switch 2 GPU 加速**：链接 `libounce` 与 `ouncevk`（Mesa Zink + NVK Vulkan 1.4 / OpenGL ES 3.2）。
- **Switch 2 大内存深度调优**：充分利用 Switch 2 满内存（~6.8 GiB），自动将底层图片缓存上限扩容至 **1200 MB** 并刷新 `im.cache`，预加载语句提升至 **48 步**，配合 O(1) 归档目录索引缓存与默认静默按键日志，减少大型 1080p 作品（10 GB+）频繁读写 SD 卡。
- **原生 1080p 简体中文启动器**：1920×1080 点对点 LVGL OLED 暗黑界面，内置简体中文界面与系统共享字库回退，并移除 Switch 2 上不可用的桌面快捷方式入口。
- **120 Hz + VRR 运行时与实时切换**：默认通过 `nwindowSetFrameRates` 请求 120 Hz VRR（配套 8 ms 轮询），支持在游戏内 **L3 快捷菜单**中一键切换 **120 Hz VRR ↔ 60 Hz 省电**。
- **OLED 风格 L3 快捷菜单与右上角性能浮窗**：游戏中按下左摇杆（**L3**）呼出与启动器风格统一、自动同步强调色的中文快捷菜单（快速存档/读档、隐藏界面、对话历史、自动阅读、刷新率/指针速度切换、安全退出返回启动器）；可一键开启 **右上角迷你性能浮窗**，实时显示 **FPS / 静帧省电、图片缓存占用（已用/1200M）、SoC 温度与电量**。
- **Joy-Con 2 桌面鼠标 & 多指触屏手势**：原生接入 Switch 2 Joy-Con 2 桌面鼠标（`PadPointer` / `nmouse`）及 USB/蓝牙鼠标（鼠标激活时自动抑制同侧肩键防误触）；触屏支持 **双指轻点打开菜单**、**三指轻点隐藏界面**。
- **原生满屏与全语言输入法**：启动即锁定原生 1080p 全屏输出；游戏内文本输入框支持系统全语言键盘（含简体中文拼音与词库联想）。
- **干净返回启动器**：退出游戏时完整释放 OpenGL/EGL 上下文与 GPU 线程，无残留报错返回游戏库。
- **Switch 2 导入工具**：支持从文件夹、`.zip`、`.7z`、`.rar` 提取游戏资源并通过 SD 卡或 Wi-Fi（FTP）推送，按 Switch 2 1080p / 60 fps 规格评估媒体并自动生成 2:3 高清封面。

## 下载预编译包

前往 [最新 Release](https://github.com/Tiomehsh/rpynx-switch2/releases/latest) 直接下载，无需自行编译：

| 文件 | SD 卡路径 / 说明 |
|---|---|
| [rpynx-switch2-v1.1.1-sd.zip](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/rpynx-switch2-v1.1.1-sd.zip) | 推荐：直接解压到 Switch 2 SD 卡根目录即可使用 |
| [renpy-loader.nro](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/renpy-loader.nro) | 图形化启动器 → `/switch/renpy-loader/renpy-loader.nro` |
| [renpy-runtime.nro](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/renpy-runtime.nro) | Python 3.12 + Ren'Py 8.5.3 运行时 → `/switch/renpy-loader/runtimes/renpy-runtime.nro` |
| [SHA256SUMS.txt](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/SHA256SUMS.txt) | 发布文件 SHA-256 校验和 |

## 快速使用

### 1. 满内存模式启动

将上面的文件放到 SD 卡对应目录后，在主界面按住 **R** 键打开任意游戏进入 Homebrew Menu，再启动 `rpynx`。

> 直接从相册（Applet 模式）打开会因可用内存不足而拒绝启动游戏。

### 2. 传游戏到 Switch 2（无需终端）

支持下面两种**纯图形化**传入方式，任选其一即可：

#### 方式 A：直接拷贝 `.zip` 或游戏文件夹到 SD 卡（最简单）

不需要在电脑上装任何脚本或工具，直接把游戏放进 SD 卡的 **`/switch/renpy-loader/games/`** 目录即可：

1. **拷贝文件**：通过读卡器、USB（MTP）或任意图形 FTP 工具（如 FileZilla、[NS2Dock](https://github.com/Tiomehsh/NS2Dock) 文件管理页等），把下载好的 Ren'Py 游戏 **`.zip` 压缩包**，或者已解压的**游戏文件夹**（里面需包含 `game/` 目录）直接拖进 `/switch/renpy-loader/games/`。
2. **在主机上直接解压（如放的是 `.zip`）**：打开 Switch 2 上的 `rpynx` 启动器，选中该游戏点击 **解压**，主机会自动解包、处理中文文件名并识别运行时，解压完成后自动删除原 `.zip`。
3. **自定义封面（可选）**：直接拷贝文件夹若没有自动显示封面，可以把一张 2:3 竖图命名为 `cover.jpg`（分辨率不超过 `600×900`）放进对应游戏目录，或在游戏详情页点击 **更换图片** 进行裁切。

#### 方式 B：用桌面图形化导入器拖放推送（支持 Wi-Fi / USB 自动传 + 自动生成封面）

适合经常传多款游戏、或包格式为 `.7z` / `.rar` 的用户：

1. 从上游 [nixentric/rpynx 最新 Release](https://github.com/nixentric/rpynx/releases/latest) 下载桌面图形客户端（Windows 选 `.exe`，Mac 选 `.dmg`），双击打开；
2. 把游戏文件夹或 `.zip` / `.7z` / `.rar` 直接**拖进导入器窗口**；
3. 选择传到 **SD 卡**，或在 Switch 2 的 `rpynx` 启动器里按 **+** → **通过 Wi-Fi 添加游戏** / **通过 USB 添加游戏**，把主机屏幕显示的地址填进导入器后点击 **导出** 即可。

> **Switch 2 提示**：上游桌面客户端针对 Switch 1 设定的 `720p / 30fps / 4096 贴图` 性能提示在 Switch 2 上可以直接忽略，**无需勾选「优化降帧」**，保留原画质 1080p 60fps 即可。
> **FAT32 SD 卡提示**：如果 SD 卡是 FAT32 格式，单个 `.rpa` 文件不能超过 4 GiB；遇到超大单文件 `.rpa` 请先分卷或使用 exFAT。

<details>
<summary>方式 C（进阶）：使用本仓库命令行导入器</summary>

本仓库内置的 `importer/rsl_import.py` 已针对 Switch 2（1080p / 60fps / 450×675 封面及 FTP `LIST` 兼容）调整过阈值：

```bash
# 导入到本地挂载的 SD 卡
python3 importer/rsl_import.py /path/to/MyGame.zip --out /Volumes/SWITCH_SD

# 或通过 Wi-Fi (FTP) 直接推送到 Switch 2
python3 importer/rsl_import.py /path/to/MyGame.zip --out ftp://<Switch_IP>:5000
```

</details>

### 3. 默认手柄操作

| 按键 | 功能 | 按键 | 功能 |
|---|---|---|---|
| **A** | 确认 / 下一句 | **L / R** | 回看 / 前进 |
| **B** | 返回 / 取消 | **ZL / ZR** | 切换自动阅读 / 按住快进 |
| **X** | 隐藏对话框 | **+** | 打开游戏菜单（存档 / 设置 / 退出） |
| **Y** | 对话历史 | **L3（按下左摇杆）** | 打开 OLED 快捷菜单（速存/读、刷新率、性能浮窗、安全退出） |
| **双指 / 三指轻点** | 打开菜单 / 隐藏界面 | **+ 与 − 长按 3 秒** | 恢复默认键位 |

所有按键均可在启动器内按 **+** → **手柄设置** 自定义映射；支持触屏直接点击、多指手势、右摇杆虚拟光标以及 **Joy-Con 2 桌面鼠标**（放到桌面即自动切换为指针模式）与 USB/蓝牙鼠标。

## 使用 Docker 从源码构建

需要 Docker（macOS 推荐使用 [OrbStack](https://orbstack.dev/) 或 Colima）。

### 1. 准备 Switch 2 工具链并构建镜像

将 [ouncebrew/ounce-devkit](https://github.com/ouncebrew/ounce-devkit) 克隆到本仓库同级目录后构建编译容器：

```bash
git clone https://github.com/ouncebrew/ounce-devkit.git ../ounce-devkit
docker build -f Dockerfile.switch2 -t ns2-renpy-build ..
```

### 2. 编译静态库与 `.nro`

```bash
# 首次构建：编译 CPython 3.12.8 与 Ren'Py 8.5.3 静态库
docker run --rm -v "$PWD":/src -w /src ns2-renpy-build \
  sh -c "runtime/python/build.sh && runtime/renpy/build.sh"

# 编译启动器 -> dist/renpy-loader.nro
docker run --rm -v "$PWD":/src -w /src ns2-renpy-build make -j8

# 编译运行时 -> dist/renpy-runtime.nro
docker run --rm -v "$PWD":/src -w /src ns2-renpy-build make PROGRAM=runtime -j8
```

## 致谢与许可

- 上游项目：[nixentric/rpynx](https://github.com/nixentric/rpynx)
- Switch 2 工具链：[ouncebrew/ounce-devkit](https://github.com/ouncebrew/ounce-devkit)
- 开源协议：[MIT License](LICENSE)
