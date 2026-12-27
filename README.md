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
- **原生 1080p 简体中文启动器**：1920×1080 点对点 LVGL 界面，内置简体中文界面与系统共享字库回退。
- **120 Hz + VRR 运行时**：通过 `nwindowSetFrameRates` 请求 120 Hz 可变刷新率，配套 120 Hz 帧节拍与 8 ms 手柄轮询。
- **原生满屏与全语言输入法**：启动即锁定原生 1080p 全屏输出；游戏内文本输入框支持系统全语言键盘（含简体中文拼音与词库联想）。
- **干净返回启动器**：退出游戏时完整释放 OpenGL/EGL 上下文与 GPU 线程，无残留报错返回游戏库。
- **Switch 2 导入工具**：支持从文件夹、`.zip`、`.7z`、`.rar` 提取游戏资源并通过 SD 卡或 Wi-Fi（FTP）推送，按 Switch 2 1080p / 60 fps 规格评估媒体并自动生成 2:3 高清封面。

## 下载预编译包

前往 [最新 Release](https://github.com/Tiomehsh/rpynx-switch2/releases/latest) 直接下载，无需自行编译：

| 文件 | SD 卡路径 / 说明 |
|---|---|
| [rpynx-switch2-v1.0.0-sd.zip](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/rpynx-switch2-v1.0.0-sd.zip) | 推荐：直接解压到 Switch 2 SD 卡根目录即可使用 |
| [renpy-loader.nro](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/renpy-loader.nro) | 图形化启动器 → `/switch/renpy-loader/renpy-loader.nro` |
| [renpy-runtime.nro](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/renpy-runtime.nro) | Python 3.12 + Ren'Py 8.5.3 运行时 → `/switch/renpy-loader/runtimes/renpy-runtime.nro` |
| [SHA256SUMS.txt](https://github.com/Tiomehsh/rpynx-switch2/releases/latest/download/SHA256SUMS.txt) | 发布文件 SHA-256 校验和 |

## 快速使用

### 1. 满内存模式启动

将上面的文件放到 SD 卡对应目录后，在主界面按住 **R** 键打开任意游戏进入 Homebrew Menu，再启动 `rpynx`。

> 直接从相册（Applet 模式）打开会因可用内存不足而拒绝启动游戏。

### 2. 导入游戏

使用仓库内置的导入器（支持图形界面 `importer/rsl_import_gui.py` 与命令行 `importer/rsl_import.py`）：

```bash
# 导入到本地 SD 卡目录
python3 importer/rsl_import.py /path/to/MyGame.zip --out /Volumes/SWITCH_SD

# 或通过 Wi-Fi (FTP) 直接推送到 Switch 2
python3 importer/rsl_import.py /path/to/MyGame.zip --out ftp://<Switch_IP>:5000
```

> 若使用 FAT32 格式 SD 卡且单个 `.rpa` 超过 4 GiB，请先按 RPA-3.0 拆分为多个小于 4 GiB 的分卷再导入。

### 3. 默认手柄操作

| 按键 | 功能 | 按键 | 功能 |
|---|---|---|---|
| **A** | 确认 / 下一句 | **L / R** | 回看 / 前进 |
| **B** | 返回 / 取消 | **ZR（按住）** | 快进 |
| **X** | 隐藏对话框 | **+** | 打开游戏菜单（存档 / 设置 / 退出） |
| **Y** | 对话历史 | **+ 与 − 长按 3 秒** | 恢复默认键位 |

所有按键均可在启动器内按 **+** → **手柄设置** 自定义映射；支持触屏直接点击与右摇杆虚拟光标。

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
