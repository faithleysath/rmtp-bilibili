# Bilibili 直播辅助工具

这是一个使用 Python 原生库编写的轻量级命令行工具，用于辅助 Bilibili 主播进行开播、下播和管理直播间信息。本工具旨在脱离对官方直播姬客户端的依赖，提供一个简洁、跨平台的解决方案。

## ✨ 功能特性

- **纯原生库:** 无需安装 `requests` 等第三方库，仅依赖 Python 3 环境。
- **跨平台:** 可在 Windows, macOS, Linux 等主流操作系统上运行。
- **二维码登录:** 首次使用通过二维码安全登录，并将登录状态保存到本地 `config.json`，无需重复登录。
- **一键开播 & 获取推流码:** 自动开启直播，并直接返回 RTMP 服务器地址和推流码，方便填入 OBS 等推流软件。
- **一键下播:** 快速停止直播。
- **状态检查:** 随时查看当前的登录状态、直播状态、直播间标题和分区。
- **信息更新:**
    - 通过命令或交互式菜单修改直播间标题。
    - 通过交互式菜单方便地浏览和修改直播分区。
- **彩色输出:** 关键信息通过不同颜色高亮显示，直观易读。

## 🚀 如何使用

### 准备工作

确保你的系统已安装 Python 3。

### 命令列表

所有操作都通过 `bili_stream_tool.py` 脚本执行。

- **登录 (首次使用)**
  ```bash
  python3 bili_stream_tool.py login
  ```
  运行后会生成一个二维码链接，请在浏览器中打开并使用Bilibili手机客户端扫描登录。

- **开播并获取推流码**
  ```bash
  python3 bili_stream_tool.py start
  ```
  如果当前未开播，此命令会自动开启直播并打印推流码。如果已开播，则会提示无法重复获取。

- **下播**
  ```bash
  python3 bili_stream_tool.py stop
  ```
  此命令会停止当前的直播。

- **检查状态**
  ```bash
  python3 bili_stream_tool.py status
  ```
  显示当前的登录状态、直播间标题、分区和直播状态。

- **更新信息**
  - **更新标题:**
    ```bash
    python3 bili_stream_tool.py update --title "这是我的新标题"
    ```
  - **交互式更新分区:**
    ```bash
    python3 bili_stream_tool.py update --select-area
    ```
    运行后会显示分区列表供您选择。

- **交互模式**
  如果不带任何参数运行，会进入一个提供所有功能选项的交互式菜单。
  ```bash
  python3 bili_stream_tool.py
  ```

## 🙏 致谢

本项目的开发过程中，参考了以下优秀项目的代码和思路，特此感谢：

- **[chenxi-Eumenides/bilibili_live_tool](https://github.com/chenxi-Eumenides/bilibili_live_tool)**
- **[Radekyspec/StartLive](https://github.com/Radekyspec/StartLive)**
