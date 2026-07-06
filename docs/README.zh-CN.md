# NightPilot / 夜航员

> 一个轻量的 Codex 长时间无人开发增强层。它不替代 Codex，不绕过 Codex 底层机制，而是围绕原版 Codex 的权限、沙盒、工具、目标、线程和执行逻辑做更稳的排布。

[English README](../README.md) · [快速开始](QUICKSTART.md) · [架构](ARCHITECTURE.md) · [FAQ](FAQ.md) · [可发现性](DISCOVERY.md)

你也可以把它理解为：Codex 无人开发、Codex 长时间托管任务、Codex 全自动目标模式、
Codex 夜间开发、Codex 网络重试、Codex 上下文接续和 Codex worktree 隔离的轻量增强层。

## 解决什么问题

NightPilot 面向长时间开发时最常见的中断源：

- 授权提醒导致无人值守中断；
- 网络波动、超时、包源失败导致整个任务停住；
- 长对话上下文变脏，任务方向漂移；
- 多个任务在同一工作区互相覆盖；
- 日志、缓存、运行产物不断膨胀；
- 旧对话想接管当前项目但启动成本太高；
- 发布插件时误带本机路径、状态文件、缓存或日志。

NightPilot 的目标是让 Codex 更适合“人去睡觉，设备继续跑”的开发场景，但它不会承诺不可能的事。

## 一句话启动

在任意项目的 Codex 对话里说：

```text
使用 NightPilot / 夜航员（$codex-autonomous-dev）接管当前项目，进入全自动无人开发模式。目标是：<你的目标>。请直接执行，不要只给步骤。
```

如果 skill 已加载，Codex 应该执行：

```powershell
python <controller> activate --goal "<你的目标>"
```

如果你明确要开始长时间无人运行：

```powershell
python <controller> activate --goal "<你的目标>" --start-loop
```

## 核心能力

| 能力 | 说明 |
| --- | --- |
| 旧对话低成本接管 | 一句话触发项目检查、状态初始化、权限硬化、目标采纳、就绪审计和可选长跑循环。 |
| 旧工作流改造 | `retrofit-state` 会把最新运行安全栏写进队列任务，让旧 loop 后续拉起的 worker 也能看到。 |
| 权限硬化 | 对 NightPilot 自己拉起的 Codex 子进程使用非交互设置；只有显式使用 `--harden-global` 时才设置未来 Codex 默认值。 |
| 授权诚实处理 | 真正的登录、OAuth、支付、密钥缺失会被停靠为阻塞项，不会假装绕过。 |
| 网络恢复 | 对 DNS、超时、限流、连接重置等问题做分类、退避、重试；必要时只停靠受影响任务。 |
| 防幻觉恢复 | 网络失败绝不能变成修改系统网络、重启/重装 Codex、重新打开父 Codex、重写一个 Codex。 |
| 长上下文管理 | 记录关键需求、决策、阻塞和下一步，并导出交接包。 |
| 分支/工作区隔离 | Git 项目优先使用每任务一个 branch/worktree。 |
| 单控制器所有权 | 同一项目默认只有一个 NightPilot 状态 owner，避免多任务并行抢同一个队列。 |
| 资源边界 | 检查内存、磁盘和活跃 worker 数量；资源压力高时暂停。 |
| Codex 原生适配 | 优先使用 `codex exec`、`codex review`、`codex sandbox`、MCP/plugin 和 Codex 线程/子 agent 能力。 |
| 保留策略 | 控制运行目录和日志体积，避免长跑变成垃圾文件堆积。 |
| 发布隐私门禁 | 发布前扫描本机路径、运行状态、缓存、日志和疑似密钥。 |

## 真实边界

NightPilot 可以显著减少中断，但不能改变 Codex 或外部平台的底层事实。

它不能：

- 修改已经在运行的父 Codex 回合的审批策略；
- 绕过真实登录、OAuth、支付、验证码、缺失密钥或外部账号权限；
- 让休眠或关机的电脑继续运行；
- 保证外部平台永远可用；
- 在没有明确授权时发布、支付、大规模删除、重置或输入凭据；
- 通过改系统网络或重写 Codex 来“修复”网络波动。

## 推荐使用方式

先运行：

```powershell
python <controller> activate --goal "<你的目标>"
python <controller> sleep-ready
python <controller> retrofit-state
```

如需同时硬化未来普通 Codex 会话，显式加上：

```powershell
python <controller> activate --goal "<你的目标>" --harden-global
```

确认就绪后再长跑：

```powershell
python <controller> run-loop --max-cycles 0
```

如果你已经明确要无人值守：

```powershell
python <controller> activate --goal "<你的目标>" --start-loop
```

## 设计原则

- 文件状态优先于聊天记忆。
- 小任务优先于一次性大改。
- 可验证优先于口头完成。
- 退避重试优先于重启世界。
- 资源上限优先于无限并发。
- 发布前隐私扫描优先于事后补救。
