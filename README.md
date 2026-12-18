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
  <img alt="ci" src="https://github.com/xmgzxmgz/cli-quad/actions/workflows/ci.yml/badge.svg">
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
- **120fps 差量渲染**：后台线程检测就绪、覆盖层桶索引、只输出变化的字符格；帧率跟不上时自动 120 → 60fps 降档，并 `nice(10)` 让 CLI 启动优先
- **真正的就绪信号**：每个 pane 由后台线程轮询 `tmux capture-pane` 匹配 `ready_patterns`，命中后写标记文件；动画等四个标记齐了才收尾，失败时 8 秒兜底
- **自学习错峰启动**：记录每个 CLI 最近 5 次的启动耗时（`~/.cache/cli-quad/timings.json`），自动算出延迟让最慢的那个先启动、四个同时就绪
- **边界精确**：tmux 用终端真实尺寸创建，动画读取实际 pane 边框坐标（`CB2_MIDX / CB2_MIDY / CB2_TOPY`），奇偶行列和标题栏都对齐
- **可配置、可换肤**：`~/.config/cli-quad/config.json` 改命令 / 目录 / 顺序 / 就绪关键字 / 帧率 / 主题；内置 `default`（品牌徽章）与 `minimal`（几何图形）两套主题，也能自己放主题 JSON
- **优雅降级**：全屏快捷键没权限时自动退回「窗口铺满屏幕」；终端不支持真彩色时降级 256 色；`NO_COLOR` / 系统「减弱动态效果」自动减少或关闭动画；没有徽章数据时退化为文字
- **可调试**：`--dry-run` 输出解析后的计划和延迟，`--no-anim` 跳过动画，`--fps` / `--debug` / `CB2_FPS_LOG` 输出实测帧率

## 🧭 架构

![architecture](docs/architecture.svg)

```
CLI Quad.app  (launcher: open -a Terminal cb2-fullscreen.command)
  └─ cb2-fullscreen.command → cb2-launch.py
        ├─ 读取 ~/.config/cli-quad/config.json（合并内置默认值）
        ├─ try_fullscreen(): ⌃⌘F（System Events）→ 失败则用窗口 bounds 铺满
        ├─ 等终端尺寸稳定（stty size ≥ 120×30）
        ├─ tmux new-session -x cols -y rows → 2×2 tiled，按需显示 pane 标题
        ├─ 从相邻 pane 坐标推导 CB2_MIDX / CB2_MIDY / CB2_TOPY
        ├─ 动态错峰：send-keys 各 pane，同时起线程等 ready_patterns → 写 ready 标记
        ├─ cb2-splash.py  (120fps 差量动画，读标记就绪)
        └─ exec tmux attach   ← 无清屏无缝交接
```

## 📦 环境要求

- macOS 12+（使用系统 Terminal.app；动画需要真彩色，不支持时自动 256 色）
- [`tmux`](https://formulae.brew.sh/formula/tmux)：`brew install tmux`
- `python3`（3.9+，标准库即可，无需第三方依赖）
- 已安装并登录好的四个 CLI（在 PATH 中即可，名字可自定义）：

| 命令 | 对应 CLI | 默认布局 |
|---|---|---|
| `pi` | pi coding agent | 左上 |
| `codex` | OpenAI Codex CLI | 右上 |
| `claude` | Claude Code | 左下 |
| `codebuddy` | Tencent CodeBuddy CLI | 右下 |

> 只有三个或两个 CLI 也没关系：在 `config.json` 里把对应 `command` 换成别的命令即可。默认值对不上的就绪提示只会让该 pane 等满 20 秒后自动放行，不影响启动。

## 🚀 安装

```bash
git clone https://github.com/xmgzxmgz/cli-quad.git
cd cli-quad
./install.sh            # 先看会做什么：./install.sh --dry-run
```

安装脚本会：

1. 把 `cb2-fullscreen.command`、`cb2-launch.py`、`cb2-restart-pane.sh`、`cb2-splash.py`、`cb2_badges.json`、`config.default.json` 复制到 `~/.local/bin/`，`bin/themes/` 复制到 `~/.local/bin/themes/`
2. **不覆盖已有配置**：`~/.config/cli-quad/config.json` 不存在时才写默认配置
3. 在 `~/Applications/CLI Quad.app` 生成 App（含图标、ad-hoc 签名，bundle id `io.github.xmgzxmgz.cliquad`）
4. 检查依赖：缺 `tmux` 时提示（交互模式可直接用 Homebrew 安装）；缺某个 CLI 会给出警告
5. 询问是否固定到 Dock（`y` 插入 Dock，原 Dock 配置备份到 `~/.local/share/cli-quad/`）

卸载：`./uninstall.sh` —— 删除 App、脚本、配置、缓存，并从 Dock 移除磁贴（Dock 原始备份保留在 `~/.local/share/cli-quad/`）。

### 首次点击需要授权

1. 「CLI Quad 想要控制 终端」→ **允许**（Automation）
2. 自动 `⌃⌘F` 进入全屏需要辅助功能权限：系统设置 → 隐私与安全性 → **辅助功能** → 勾选 `CLI Quad`（或 `osascript`）
   - 不授权也能用：会自动降级为把窗口 bounds 设为屏幕可见区域，铺满但不进 macOS 全屏空间；或手动按 `Ctrl + Cmd + F`

## 🎮 使用

- 点击 Dock 图标「**CLI Quad**」→ 全屏 2×2 四屏
- 切换 pane：鼠标点击，或 `Ctrl-b` 后方向键
- **重启当前 pane 的 CLI**：`Ctrl-b` 然后 `R`（会自动重发该 pane 的启动命令）
- 临时脱离 tmux：`Ctrl-b d`；再点图标会重建会话（旧会话先被 kill）
- 退出/中断启动（Ctrl-C）会自动清理本次建好的 tmux 会话、标记目录并恢复光标

### 配置 `~/.config/cli-quad/config.json`

```json
{
  "cwd": "~/code",
  "session": "cb2",
  "theme": "default",
  "animation": true,
  "fps": 120,
  "show_titles": false,
  "stagger": {
    "mode": "auto",
    "fallback_delays": {"pi": 0.95, "codex": 1.6, "claude": 1.65, "codebuddy": 0.0}
  },
  "panes": [
    {"key": "pi", "label": "pi", "command": "pi", "cwd": "~/code",
     "ready_patterns": ["Press ctrl+o"]},
    {"key": "codex", "label": "codex", "command": "codex", "cwd": "~/code",
     "ready_patterns": ["Ask Codex", "OpenAI Codex"]},
    {"key": "claude", "label": "claude", "command": "claude", "cwd": "~/code",
     "ready_patterns": ["auto mode on", "Claude Code v"]},
    {"key": "codebuddy", "label": "codebuddy", "command": "codebuddy", "cwd": "~/code",
     "ready_patterns": ["CodeBuddy Code v", "hy4flash"]}
  ]
}
```

| 字段 | 说明 |
|---|---|
| `cwd` | 默认工作目录（`~` 可展开）；每个 pane 也可单独覆盖 |
| `session` | tmux 会话名，默认 `cb2` |
| `theme` | `default`（品牌 Braille 徽章）或 `minimal`（纯几何），或 `~/.config/cli-quad/themes/<name>.json` 里的自定义主题名 |
| `animation` | `false` 直接跳过动画 attach（也可用 `--no-anim` 或 `CB2_NO_ANIM=1`） |
| `fps` | 动画目标帧率，默认 120；帧率迟到会自适应降到 60 |
| `show_titles` | 显示 pane 顶部标题（`pane-border-status top`），动画会自动计入顶部偏移 |
| `stagger.mode` | `auto` 用历史耗时自学习；`fixed` 用 `fallback_delays` |
| `fallback_delays` | 首次运行（还没有 timings）时的错峰秒数；最慢的给 0 先启动 |
| `panes[].key` | 主题/徽章 key：`pi` `codex` `claude` `codebuddy` |
| `panes[].command` | 在 pane 里执行的完整命令 |
| `panes[].ready_patterns` | `capture-pane` 文本里出现任一子串即视为就绪；配空数组则直接立即就绪 |

> 延迟算法：`delay[key] = max(0, max(历史平均耗时) + 0.1 − 该 CLI 平均耗时)`，所以实际耗时长的先发。timings 取最近 5 次，存在 `~/.cache/cli-quad/timings.json`，可随时删除重置。

### 主题 / 换肤

内置 `bin/themes/minimal.json`：无品牌几何徽章（圆 / 菱形 / 三角 / 方形）。切换：

```bash
# 编辑 ~/.config/cli-quad/config.json，把 "theme" 改成 "minimal"
# 自定义主题：复制任一主题文件到 ~/.config/cli-quad/themes/mytheme.json 后改 "theme": "mytheme"
```

主题文件格式：`{ "pi": [[[字符, "#rrggbb"], ...], ...], ... }`，字符为空格或 Braille（U+2800–U+28FF）；缺失的 key 回退到默认徽章，默认徽章也缺失则显示文字。徽章解析结果带 pickle 缓存（`~/.cache/cli-quad/badges-*.pkl`），首次生成后秒开。

### 命令行调试

```bash
# 看解析后的配置、命令、就绪关键字与当前启用延迟
python3 ~/.local/bin/cb2-launch.py --dry-run

# 用自定义配置 / 不开全屏 / 不播动画（在普通终端窗口里跑）
python3 ~/.local/bin/cb2-launch.py --config /tmp/test.json --no-fullscreen --no-anim

# 单独调动画：指定帧率、主题文件、输出统计
python3 bin/cb2-splash.py --fps 60 --theme bin/themes/minimal.json --debug
```

| 环境变量 | 作用 |
|---|---|
| `CB2_NO_ANIM=1` | 跳过启动动画（等价 `--no-anim`） |
| `CB2_WAIT_TMUX=1` | 无标记文件时的旧兼容模式：按 tmux pane 内容判断就绪 |
| `CB2_FPS_LOG=/tmp/fps.txt` | 追加一行 `frames= elapsed= fps= target= color=` 统计 |
| `CB2_MARKER_DIR` / `CB2_KEYS` | 标记目录与 `0_pi,1_codex,...` 列表（由启动器注入） |
| `CB2_MIDX` / `CB2_MIDY` / `CB2_TOPY` / `CB2_COLS` / `CB2_ROWS` | 布局几何（由启动器从 tmux 读取注入） |
| `CLI_QUAD_THEME_FILE` | 动画徽章 JSON 路径（启动器按 `theme` 解析后注入，也等价于 `--theme`） |
| `CLI_QUAD_REDUCE_MOTION=1` | 强制按「减弱动态效果」处理，跳过动画 |
| `CLI_QUAD_BACKEND` | 全屏目标终端，当前仅 `terminal`（Terminal.app） |
| `NO_COLOR` / `COLORTERM` | 动画据此决定是否着色 / 是否启用真彩色 |

## 🧪 测试与 CI

```bash
python3 -m unittest discover -s tests -v   # 6 项：徽章与配置校验、--no-anim、--dry-run 计划、标记就绪渲染、缺标记继续等待
bash -n install.sh uninstall.sh bin/cb2-fullscreen.command bin/cb2-restart-pane.sh
```

CI（`.github/workflows/ci.yml`，macOS runner）执行：`shellcheck -S error`、`py_compile`、单元测试、`--dry-run` 计划断言。本地开发时需要 `brew install shellcheck` 做同等检查。

## 📁 目录结构

```
cli-quad/
├── bin/
│   ├── cb2-fullscreen.command   # 入口：交给 cb2-launch.py
│   ├── cb2-launch.py            # 编排器：全屏/配置/tmux/错峰/就绪探测/主题/清理
│   ├── cb2-restart-pane.sh      # tmux 键位 R：重启当前 pane 的 CLI
│   ├── cb2-splash.py            # 120fps 启动动画 + 标记就绪 + 自适应帧率
│   ├── cb2_badges.json          # 72px 彩色 Braille 品牌徽章数据（默认主题）
│   ├── config.default.json      # 默认配置（安装时复制到 ~/.config/cli-quad/）
│   └── themes/minimal.json      # 几何徽章主题
├── docs/
│   ├── hero.png                 # 最终画面预览
│   ├── demo.gif                 # 启动动画演示
│   ├── architecture.svg         # 启动管线图
│   ├── icon.png / icon.icns     # App 图标
├── tests/test_cli_quad.py       # 冒烟测试（标准库 unittest + pty）
├── .github/workflows/ci.yml     # shellcheck + py_compile + unittest + dry-run
├── install.sh / uninstall.sh
├── CHANGELOG.md
├── LICENSE
└── README.md
```

## 🔧 工作原理

1. **tmux 先建好，动画后播**：启动器按终端真实尺寸建立 tmux 2×2，四个 pane 各自 `send-keys` 启动 CLI，同时每个 pane 起一个后台线程轮询 `capture-pane` 匹配 `ready_patterns` 并落标记文件；前台播放全屏动画，等四个标记都在后几十毫秒内 `exec tmux attach`，所以四个界面一起出现、边框与动画逐格对齐。
2. **为什么不是 10fps**：就绪检查放在独立线程和标记文件里（动画每帧只 `stat` 文件，不 spawn `tmux`）；徽章动效只重绘变化的格子（cell-level diff + 颜色量化 + 桶索引）；进度条只在填充格数变化时重绘；帧率迟到超阈值自动从 120 降到 60，并 `nice(10)`。
3. **为什么点完 Dock 先动窗口再出画面**：`cb2-launch.py` 先尝试 `⌃⌘F`（失败改窗口 bounds），再轮询 `stty size` 等终端真正进入全屏才开始定时与绘制，所以动画总是按全屏尺寸播放。
4. **为什么四个同时就绪**：启动耗时记入 timings，下一次用 `target − 各自平均耗时` 当延迟，慢的先发；全部就绪的信号由标记文件给出，不再靠猜屏幕文字，8 秒兜底避免卡死。

## 🗺️ Roadmap

- [ ] 多终端后端：iTerm2 / WezTerm / Ghostty（目前仅 Terminal.app）
- [ ] 布局预设：1×2 / 2×2 / 2×3，热键切换
- [ ] Raycast / Alfred 入口与会话恢复
- [ ] 状态栏额度显示（CodeBuddy / Claude / Codex 剩余积分）

## ⚠️ 品牌声明

- 徽章里的 OpenAI、Claude、CodeBuddy、π 图形仅用于标识对应 CLI，商标归各自公司所有；本项目与上述公司无关联，也未获其背书。
- OpenAI / Claude 图形来自 [Simple Icons](https://simpleicons.org/)（CC0）；CodeBuddy 图形来自其官网公开 logo 资源；π 为自绘矢量图。
- 代码部分以 MIT 许可发布，**不包含**任何品牌商标使用权。

## 📄 License

[MIT](LICENSE)
