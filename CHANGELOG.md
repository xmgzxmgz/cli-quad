# Changelog

## v2.0.0 — 2026-12-18

### Added

- `cb2-launch.py` 编排器：全屏（`⌃⌘F`，失败自动降级为窗口 bounds 铺满）、读取配置、tmux 2×2、错峰启动、就绪探测、主题解析、信号清理、`exec tmux attach` 一站式完成。
- `~/.config/cli-quad/config.json` 配置化：`cwd`、`session`、`theme`、`animation`、`fps`、`show_titles`、`stagger`、`panes[4]`（命令 / 目录 / 就绪关键字）。`config.default.json` 为内置默认值，用户配置浅合并。
- 显式就绪标记：每个 pane 一个后台线程轮询 `tmux capture-pane` 匹配 `ready_patterns`，命中写 `/tmp/cli-quad-<session>/<idx>_<key>.ready`；动画只认标记文件，20s/8s 兜底。
- 自学习错峰：记录每个 CLI 最近 5 次启动耗时到 `~/.cache/cli-quad/timings.json`，自动计算 `target − avg` 延迟，修正 `pi/codex/claude/codebuddy` 的固定延迟。
- `bin/themes/minimal.json` 几何徽章主题；支持 `~/.config/cli-quad/themes/<name>.json` 自定义主题。
- `cb2-restart-pane.sh` + tmux 键位 `prefix + R`：重启当前 pane 的 CLI。
- `show_titles` 选项：显示 pane 顶部标题，动画自动计入 `CB2_TOPY` 顶部偏移。
- 自适应帧率：120fps 目标，迟到帧超阈值自动降为 60fps；`os.nice(10)` 降低动画 CPU 优先级；徽章 pickle 缓存。
- 终端降级：`NO_COLOR` / 非真彩色（`COLORTERM`）→ 256 色映射；检测 reduce motion 后自动跳过动画。
- `--dry-run` / `--no-fullscreen` / `--no-anim` / `--config`；`cb2-splash.py` 支持 `--no-anim --fps --theme --debug`；`CB2_FPS_LOG` 输出 `frames=/elapsed=/fps=/target=/color=`。
- 测试与 CI：`tests/test_cli_quad.py`（6 项，标准库 unittest + pty）、`.github/workflows/ci.yml`（macOS：shellcheck / py_compile / unittest / dry-run）。
- `install.sh --dry-run`、`config.json` 不覆盖、`tmux`/CLI 依赖检查、App codesign；`uninstall.sh` 清理 Dock 磁贴。
- README 重写：配置字段表、主题格式、调试参数、Roadmap；新增 CHANGELOG。

### Changed

- `bin/cb2-fullscreen.command` 精简为入口，把全屏/tmux/错峰/清理全部交给 `cb2-launch.py`，退出（Ctrl-C）自动清理 tmux 会话与标记目录。
- `cb2-splash.py` 主入口加 SIGPIPE 处理并在成功退出时 `os._exit(0)`，不再出现 `Exception ignored on flushing sys.stdout`。
- 动画副标题统一为通用文案（`π · PI CODING AGENT` / `OPENAI · CODEX CLI` / `ANTHROPIC · CLAUDE CODE` / `TENCENT · CODEBUDDY`）。
- 安装目录：新增 `~/.local/bin/cb2-launch.py`、`cb2-restart-pane.sh`、`config.default.json`、`themes/`。

### Fixed

- tmux pane 边界在奇偶尺寸与 `show_titles` 下的坐标偏移（由相邻 pane 的 `pane_left / pane_top` 推导边框位置）。
- 就绪判定依赖每帧 spawn `tmux` 的卡顿与竞态。
- 测试 pty 未 `wait` 导致的 `ResourceWarning`；打开文件未关闭的告警。
- 本地 `shellcheck` 未安装时 CI 仍可用 `-S error` 拦截 shell 错误。

## v1.0.0 — 2026-12-17

### Added

- 初版：Dock 一键全屏，Terminal + tmux 2×2 四宫格（左上 pi、右上 codex、左下 claude、右下 codebuddy）。
- 四家品牌 Braille 徽章启动动画（72px 彩色点阵）、120fps 差量渲染、全局等齐后无缝 `attach`。
- `install.sh` 生成 `~/Applications/CLI Quad.app` 并可选固定 Dock；README 配图（hero / demo.gif / architecture / icon）、MIT 许可、Release v1.0.0。
