# Open AGI（`open-agi` v0.2.0）

轻量**跨夜护栏 + 断点账本 + 2 轮熔断**插件。不教强模型怎么思考，只负责防半夜卡死、防死循环烧配额与跨套件清晰委托。

## 什么时候用 / 什么时候别用

- **别用**：日常问答、修 bug、常规功能开发 → 直接用原生 Gemini + `/swarm`，别套 `/agi-run` 给强模型加仪式感。
- **才用**：跨夜/长程无人值守工程，需要睡前一次授权预检、`.agi/STATE.json` 断点续跑和 2 轮熔断止损。

## 职责边界（只路由不复制）

| 套件 | 归属职责 | 入口 |
| --- | --- | --- |
| **`open-agi`** | 睡前预授权、并行切片隔离、`.agi/STATE.json` 账本、客观校验与 2 轮熔断、发版卫生 | `agi-commander`, `agi-builder`, `agi-verifier`, `/agi-run`, `/agi-resume`, `/agi-ship` |
| **`open-pm`** | 需求定型、旧仓体检、原型拍板、盲测 UX 与契约验收 | `/pm-kickoff`, `/pm-refactor`, `/pm-review` |
| **`open-movie`** | 分集剧本、GPU 解耦拍摄、后期合成与验片 | `/movie-script`, `/movie-shoot`, `/movie-post` |
| **`open-music`** | 歌单核对作词、开源模型盲测、FLAC 母带与质检 | `/music-compose`, `/music-produce`, `/music-master` |

## 角色与命令

- **Agents**：[`agi-commander`](agents/agi-commander.md)（主控护栏） · [`agi-builder`](agents/agi-builder.md)（隔离切片实现） · [`agi-verifier`](agents/agi-verifier.md)（只读客观验测，无写权限）
- **Skills**：[`/agi-run`](skills/agi-run/SKILL.md)（长程任务） · [`/agi-resume`](skills/agi-resume/SKILL.md)（断点续跑/解锁熔断） · [`/agi-ship`](skills/agi-ship/SKILL.md)（卫生与本地打包）

## 核心账本命令

[`state_ledger.py`](skills/agi-run/scripts/state_ledger.py)（纯 Python 3 标准库）：

```bash
python3 skills/agi-run/scripts/state_ledger.py init --project demo --mode greenfield
python3 skills/agi-run/scripts/state_ledger.py record-round --round 1 --verdict FAIL --failed F-001 --summary "构建失败"
python3 skills/agi-run/scripts/state_ledger.py check-breaker   # exit 0 正常 / exit 2 已熔断
python3 skills/agi-run/scripts/state_ledger.py reset-breaker --reason "已批准新方案"
```

MIT — Copyright openAgents.
