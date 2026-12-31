# Open Movie (`open-movie` v0.1.0)

面向长篇叙事 AI 影视生产的 Antigravity 插件套件。把真实片场踩坑沉淀为可执行的**三智能体 + 三技能 + 标准库校验脚本**：完整分集叙事覆盖、图生视频与质检解耦并发流水线、云端/免费 GPU 无人值守容错、声画对齐母带规范，以及双轨 QC 门禁。

## 核心设计原则

1. **完整长叙事覆盖**：按完整故事弧线拆分为连贯分集（例如单集约 20 分钟、整季可跨多小时），严禁把长篇故事缩水成几张静态图拼成的“精华快剪”。
2. **解耦并发流水线**：参考图生成、GPU 视频拍摄与尾队列质检并行推进。GPU 持续吃料，绝不因第 `N` 镜等待人工或 QC 审片而阻塞第 `N+1` 镜；失败镜头进尾队列重拍（默认单镜最多 1 次热缓存重试，防无限卡死与成本失控）。
3. **云端 GPU 无人值守韧性**：优先持久化云端执行，不受本地休眠/断网影响；CLI 申请遇 `503` 时回退浏览器连接并接管会话；配额探测节流至 `180s` 间隔（单目标 GPU）；WebSocket `exec` 断线回退无头 `nohup` + HTTP 日志/文件轮询；每镜完成立即校验落盘、更新状态清单，收工前强制释放全部 GPU 并核验活跃实例归零。
4. **硬指标守门**：拒绝僵硬程序化/静态幻灯片假视频与机械 TTS；强制参考图锚定、批量并发限流（3–4 并发 + 429/503 退避）；硬断言 VAE tile 尺寸不变（OOM 时改为单 tile 分批解码，禁止篡改训练时 RoPE tile 维度）；单镜中文口播 `≤ 15` 字且排查高风险多音字；音频母带 `-14 LUFS`、`loudnorm` 后紧接 `aresample=48000` 再做 `atrim`/`afade`、声画误差 `< 0.02s`、单镜 `RMS > -40 dBFS`、基于真实 RMS 语音边界生成高对比度双语字幕。

## 双轨 QC 模式

| 模式 | 适用阶段 | 裁决强度 | 典型动作 | 退出标准 |
| --- | --- | --- | --- | --- |
| **Mode A · 样片校准（Pilot Calibration）** | 新剧目开拍前、更换底模/音色/画风后 | 严格（可按需桥接外部独立影评插件复审） | 围绕少量代表镜逐项打磨画风一致性、表演自然度、音色极性、字幕可读性与母带指标 | 锁定 1 份获批的 **黄金样片基准（Golden Pilot Benchmark）** |
| **Mode B · 全片量产（Full-Feature Production）** | 黄金样片获批后的全集批量拍摄与合成 | 实用快速（严格对照黄金样片基线，避免影院级主观否决阻断批处理） | 自动化技术校验（时长、RMS、响度、黑帧/马赛克）+ 尾队列单次重拍，仅硬故障挂起 | 技术门禁全过、无未决阻断故障、活跃 GPU 归零 |

## 智能体角色与权限矩阵

| 智能体 | `mainAgent` | `model` | 核心职责 | 工具权限 |
| --- | --- | --- | --- | --- |
| `movie-director` | `true` | `pro` | 统筹全剧叙事、分集拆解、角色/音色锁定、样片校准拍板、按阶段派发拍摄与验收 | `read_file`, `write_file`, `edit_file`, `search_web`, `ask_question`, `invoke_subagent`, `send_message` |
| `movie-producer` | `false` | `inherit` | 执行制片：维护状态清单、批量参考图生成、云端 GPU 并发调度、断点恢复、后期母带合成与 GPU 归零核验 | `read_file`, `write_file`, `edit_file`, `run_command`, `invoke_subagent`, `send_message` |
| `movie-qc` | `false` | `pro` | 只读独立验片官：基于真实产物与量化证据按 Mode A / Mode B 裁决（**无写入/编辑工具**） | `read_file`, `run_command`, `invoke_subagent`, `send_message` |

## 三阶段技能流水线

1. **`movie-script`**（`skills/movie-script/SKILL.md`）  
   长篇分集改编、镜头表生成、角色参考图提示词与性别/年龄/情绪极性锁死、台词口播规范。  
   - 规范：`skills/movie-script/references/script-and-voice-rules.md`  
   - 脚本：`skills/movie-script/scripts/polyphone_check.py`（纯 Python 3 标准库；检查高风险中文多音字与 `≤ 15` 字单镜台词上限；支持 JSON、纯文本、`--stdin`、`--max-chars`；输出 JSON；洁净退出 `0`，命中问题退出 `2`）
2. **`movie-shoot`**（`skills/movie-shoot/SKILL.md`）  
   解耦并发拍摄、参考图批处理退避、云端 GPU 分配/接管/`nohup` 容错、VAE tile 安全断言、单镜落盘校验、尾队列重试与关机核验。  
   - 规范：`skills/movie-shoot/references/gpu-pipeline-runbook.md`  
   - 脚本：`skills/movie-shoot/scripts/shot_manifest_tool.py`（纯 Python 3 标准库；状态机与尾队列 CLI，支持 `init`、`next-batch`、`mark`、`requeue`、`summary`；强制单镜最大重试次数，超限返回非零退出码 `3`）
3. **`movie-post`**（`skills/movie-post/SKILL.md`）  
   `-14 LUFS` 音频母带（含 `aresample=48000` 顺序硬规）、`< 0.02s` 声画对齐、`RMS > -40 dBFS` 断言、真实语音边界双语字幕、整集拼接与双轨 QC 交付包。  
   - 规范：`skills/movie-post/references/post-and-qc-rubric.md`

## 边界说明

- 本插件专注于 **AI 影视创作与视频生产流水线**，不承担通用软件产品立项、PRD 评审、代码库重构或跨项目元编排职责。
- 如在 Mode A 样片校准阶段需要更严苛的外部独立审美评审，可由 `movie-director` 按需桥接外部影评/验收插件；Mode B 批量量产阶段严禁引入阻断流水线的主观否决回路。
- 所有辅助脚本仅依赖 Python 3 标准库，无第三方 `pip` 依赖。
