# 拓途短剧工作台（Tuotu Drama Studio）

一站式 AI 短剧 / 漫剧制作与智能精剪桌面工作台。本仓库仅用于托管官方桌面版安装包（Windows / macOS）与应用内自动更新清单（`latest.json`），不包含项目源码。

## 最新版直接下载

| 平台 | 架构 | 永久直链 |
| --- | --- | --- |
| macOS | Apple Silicon (M1 / M2 / M3 / M4) | [下载 TuotuDrama-macos-arm64.dmg](https://github.com/xpfyg/tuotu-drama-releases/releases/latest/download/TuotuDrama-macos-arm64.dmg) |
| macOS | Intel (x64) | [下载 TuotuDrama-macos-x64.dmg](https://github.com/xpfyg/tuotu-drama-releases/releases/latest/download/TuotuDrama-macos-x64.dmg) |
| Windows | 64-bit (NSIS 安装包) | [下载 TuotuDrama-windows-x64-setup.exe](https://github.com/xpfyg/tuotu-drama-releases/releases/latest/download/TuotuDrama-windows-x64-setup.exe) |

- 全部历史版本与校验文件：[GitHub Releases](https://github.com/xpfyg/tuotu-drama-releases/releases)

## 安装与更新说明

- **macOS 首次打开提示「已损坏」**：将 `TuotuDrama.app` 拖入「应用程序」后，双击 DMG 窗口内的 `如提示已损坏请双击我.command`，或在终端执行：
  ```bash
  xattr -cr /Applications/TuotuDrama.app
  ```
  仅首次安装需要执行一次，后续应用内自动更新不受影响。
- **应用内一键更新**：安装完成后，可随时点击工作台右上角的 **「更新」** 按钮（或进入 `设置 → 关于更新`）检查并自动下载安装新版本；项目数据与模型配置保存在系统用户数据目录，升级不会丢失数据。
