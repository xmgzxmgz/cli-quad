# CLI Quad

**一个 Dock 图标，全屏打开 2×2 四屏 CLI 仪表盘 —— pi · Codex · Claude Code · CodeBuddy，各自带着品牌启动动画一起就绪。**

![hero](docs/hero.png)

<p align="center">
  <img src="docs/demo.gif" alt="boot animation demo" width="720">
</p>

<p align="center">
  <img alt="platform" src="https://img.shields.io/badge/platform-macOS%2013%2B-0b0e16?style=flat-square&logo=apple&logoColor=white">
  <img alt="tmux" src="https://img.shields.io/badge/tmux-3.x-1bb91f?style=flat-square">
  <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-3776ab?style=flat-square&logo=python&logoColor=white">
  <img alt="fps" src="https://img.shields.io/badge/animation-120%20fps-6084ff?style=flat-square">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-6ef0be?style=flat-square">
</p>

---

## ✨ 特性

- **一键四屏**：点 Dock 图标 → Terminal 自动全屏 → tmux 2×2 → 四个 CLI 同时就绪
- **真实品牌徽章**：OpenAI、Claude、CodeBuddy 官方 logo 矢量图栅格化成 72px **彩色 Braille 点阵**（不是粗糙的手绘像素字），pi 为矢量 π
- **四家专属主题色与动效**
  | 象限 | CLI | 主题色 | 动效 |
  |---|---|---|---|
  | 左上 | **pi** | 薄荷绿 → 天青 | 扫光 + 终端光标 `▌` 闪烁 + 稀疏飘点 |
  | 右上 | **Codex** (OpenAI) | OpenAI 青绿 | 雷达扇形高光旋转 + 3 个轨道光点 ● ○ |
  | 左下 | **Claude Code** (Anthropic) | 赤陶橙 | 斜向暖色流光带 + 星屑 ✦ 上浮 |
  | 右下 | **CodeBuddy** (Tencent) | 腾讯蓝紫 | 水平扫描线 + 两侧二进制数据流 0/1 |
- **120fps 差量渲染**：后台线程检测就绪、覆盖层桶索引、只输出变化的字符格（8 秒动画约 0.28 MB/s 输出）
- **动态等齐**：启动动画轮询四个 pane 的就绪标志，四个 CLI 全部起来才收尾，最后一帧与 tmux 边框逐格对齐，然后无清屏直接 `attach`，四个界面一起出现
- **边界精确**：tmux 用终端真实尺寸创建，动画读取实际 pane 边框坐标（`CB2_MIDX / CB2_MIDY`），奇偶行列都对齐
- **错峰启动**：最慢的 CodeBuddy 最先启动，其余三个延迟启动，最终同时就绪
- **可定制**：改 `bin/cb2-fullscreen.command` 就能换任意四个命令或目录；`CB2_NO_ANIM=1` 可关闭动画

## 🧭 架构

![architecture](docs/architecture.svg)

```
CLI Quad.app
  └─ open -a Terminal  cb2-fullscreen.command
        ├─ wait fullscreen (stty size ≥ 120×30)
        ├─ tmux new-session -x cols -y rows  → 2×2 tiled, status off
        ├─ export CB2_MIDX/CB2_MIDY  ← tmux pane border coords
        ├─ staggered spawn: codebuddy → pi → codex → claude
        ├─ cb2-splash.py  (120fps diff rendering, waits for ready markers)
        └─ exec tmux attach   ← seamless handoff
```

## 📦 环境要求

- macOS 12+（使用系统 Terminal.app；动画需要真彩色）
- [`tmux`](https://formulae.brew.sh/formula/tmux)：`brew install tmux`
- `python3`（3.9+，标准库即可）
- 已安装并登录好的四个 CLI（在 PATH 中即可，名字可自定义）：

| 命令 | 对应 CLI | 布局 |
|---|---|---|
| `pi` | pi coding agent | 左上 |
| `codex` | OpenAI Codex CLI | 右上 |
| `claude` | Claude Code | 左下 |
| `codebuddy` | Tencent CodeBuddy CLI | 右下 |

> 只有三个或两个 CLI 也没关系：改 `bin/cb2-fullscreen.command` 里的 `send-keys` 命令即可；动画脚本对缺失的 logo 会自动降级为文字。

## 🚀 安装

```bash
git clone https://github.com/xmgzxmgz/cli-quad.git
cd cli-quad
./install.sh
```

安装脚本会：

1. 把 `cb2-fullscreen.command`、`cb2-splash.py`、`cb2_badges.json` 复制到 `~/.local/bin/`
2. 在 `~/Applications/CLI Quad.app` 生成 App（含图标）
3. 询问是否固定到 Dock（`y` 自动插入 Dock，原配置自动备份到 `~/.local/share/cli-quad/`）

### 首次点击需要授权

1. 「CLI Quad 想要控制 终端」→ **允许**（Automation）
2. 自动 `⌃⌘F` 进入全屏需要辅助功能权限：系统设置 → 隐私与安全性 → **辅助功能** → 勾选 `CLI Quad`（或 `osascript`）
   - 不授权也能用：手动按一次 `Ctrl + Cmd + F` 即可

## 🎮 使用

- 点击 Dock 图标「**CLI Quad**」→ 全屏 2×2 四屏
- 切换 pane：鼠标点击，或 `Ctrl-b` 后方向键
- 临时脱离 tmux：`Ctrl-b d`；再点图标会重建会话

### 常用环境变量

| 变量 | 作用 |
|---|---|
| `CB2_NO_ANIM=1` | 跳过启动动画 |
| `CB2_WAIT_TMUX=1` | 动画等待四个 CLI 真正就绪才收尾（启动脚本默认开启） |
| `CB2_FPS_LOG=/tmp/fps.txt` | 把实际帧率/输出统计写到文件（调试用） |

### 自定义

```bash
# 换工作目录 / 换启动命令 / 换布局顺序
$EDITOR ~/.local/bin/cb2-fullscreen.command
```

```python
# 换主题色与副标题：改 bin/cb2-splash.py 顶部的 THEME
"pi": {"color": (110, 240, 190), "stops": [...], "sub": "PI  ·  CODING AGENT", "style": "pulse"}
```

想用 2×2 以外布局：修改 `cb2-fullscreen.command` 里的 `split-window` / `select-layout`，动画会自动从 tmux 读取边框坐标并按四个象限排布。要换 logo：替换 `bin/cb2_badges.json`（每项为 Braille 行，每格 `[字符, "#rrggbb"]`）。

## 📁 目录结构

```
cli-quad/
├── bin/
│   ├── cb2-fullscreen.command   # tmux 2×2 启动脚本（可改命令/目录）
│   ├── cb2-splash.py            # 120fps 启动动画 + 就绪探测
│   └── cb2_badges.json          # 72px 彩色 Braille 品牌徽章数据
├── docs/
│   ├── hero.png                 # 最终画面预览
│   ├── demo.gif                 # 启动动画演示
│   ├── architecture.svg         # 启动管线图
│   ├── icon.png / icon.icns     # App 图标
├── install.sh
├── uninstall.sh
├── LICENSE
└── README.md
```

## 🔧 工作原理

1. **tmux 先建好，动画后播**：启动脚本在后台把四个 CLI 启动起来，然后前台播放全屏动画；动画每一帧通过后台线程检查四个 pane 是否出现就绪提示（`pi` 的状态栏、`Ask Codex`、`auto mode on`、`CodeBuddy Code v`），全部就绪后显示 `● READY` 并几十毫秒内 `tmux attach`，所以看起来是四个界面一起出现、边框无缝衔接。
2. **为什么不是 10fps**：就绪检查放在后台线程（不会每帧 spawn `tmux capture-pane`）；徽章动效只重绘变化的格子（cell-level diff + 颜色量化）；进度条只在填充格数变化时重绘。
3. **为什么点完 Dock 先动窗口再出画面**：`cb2-fullscreen.command` 先轮询 `stty size`，等 Terminal 真正进入全屏（行列变大）才开始定时与绘制，所以动画是按全屏尺寸播放的。

## ⚠️ 品牌声明

- 徽章里的 OpenAI、Claude、CodeBuddy、π 图形仅用于标识对应 CLI，商标归各自公司所有；本项目与上述公司无关联，也未获其背书。
- OpenAI / Claude 图形来自 [Simple Icons](https://simpleicons.org/)（CC0）；CodeBuddy 图形来自其官网公开 logo 资源；π 为自绘矢量图。
- 代码部分以 MIT 许可发布，**不包含**任何品牌商标使用权。

## 📄 License

[MIT](LICENSE)
