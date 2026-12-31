# Open Music (`open-music`) v0.1.0

面向端到端、开源优先 AI 音乐制作的 Antigravity 插件套件：覆盖真实歌单核对与口味聚类、去模板化双语作词、远端 GPU 上的 Phase 0 开源模型盲测与止损、声明式多轨分轨工程，以及发烧级 **24-bit 96 kHz / 192 kHz 无损 FLAC** 母带与只读质检。

## 核心设计原则

- **远端开源优先，拒绝强制付费锁定**：重型神经音频推理不压在轻薄本地笔记本上，按需放到远端或云端 GPU 执行；默认不强推商业闭源 SaaS 工具。个人创意资产、原始提示词、歌单导出与分轨文件应放进 `.gitignore`，严禁混入公共代码仓库。
- **Step 0「真实歌单核对与口味确认闸门」**：在规划专辑或动笔作词前，先回显真实解析到的歌单曲目样本与口味画像摘要，拿到用户显式确认（“没读错歌单、口味对味”）后才允许往下推进。
- **Phase 0 开源模型盲测 +「源模型能力天花板止损阀」**：绝不拿未经验证的模型直接批量出歌。若连未分轨的原始直出音频都带有明显 Auto-Tune 机械颤音、情绪扁平或节奏僵硬，严禁在后期死磕 EQ、降噪、去齿音超过 **1 轮**（过度处理只会毁掉人声电平稳定性）——应直接宣告触发源模型天花板，重开 Phase 0 测试更新的开源模型，或诚实建议用户暂缓。
- **口味聚类与人性化歌词**：多曲目专辑必须拆分为情绪、风格、BPM、调式与配器明显拉开的聚类；封杀空洞 AI 套话（霓虹、星尘、月食等凑字意象），用具体场景与感官细节撑起叙事，支持中英双语与逐字 `.lrc` 时间轴。
- **自然编曲与抗伪影声学选择**：采用 `[intro-medium]`、6 行两段式递进 `[verse]`、富有变化的 `[inst-medium]`/`[bridge]` 与 `[outro-medium]` 收尾；优先选用建模成熟、温暖的棚录乐器，避开刺耳的神经编解码高危音色。
- **声明式多轨 + 无损 FLAC 母带**：通过声明式 JSON 工程统一管理分轨、同步 `.lrc` 与 MIDI/和弦配置；默认交付 **96 kHz / 192 kHz 24-bit 无损 FLAC** 母带，而非体积庞大的未压缩 WAV。

## Agent 与权限矩阵

| Agent | 主控 / 子代理 | 模型 | 执行策略 | 工具权限 | 职责 |
| --- | --- | --- | --- | --- | --- |
| [`music-composer`](agents/music-composer.md) | 主控 + 子代理 | `pro` | `sandbox` | `read_file`, `write_file`, `edit_file`, `search_web`, `ask_question`, `invoke_subagent`, `send_message` | Step 0 真实歌单核对与口味确认、口味聚类、专辑多样性矩阵、去模板化双语作词、编曲标签与 `.lrc` 初稿。 |
| [`music-producer`](agents/music-producer.md) | 子代理 | `inherit` | `sandbox` | `read_file`, `write_file`, `edit_file`, `run_command`, `search_web`, `invoke_subagent`, `send_message` | Phase 0 开源模型同题盲测、源模型能力天花板止损、远端 GPU 任务编排、声明式多轨 JSON 组装、分轨导出与 FLAC 母带脚本执行。 |
| [`music-master-qc`](agents/music-master-qc.md) | 子代理 | `pro` | `sandbox` | `read_file`, `run_command`, `invoke_subagent`, `send_message`（只读：无写/改权限） | 独立质检评审：核查 `.lrc` 单调同步与时长一致性、WAV/FLAC 文件头、静音/削波、F0/性别漂移、机械颤音、串音、刺耳频段及母带规范合规性。 |

## Skills 流水线

1. **[`music-compose`](skills/music-compose/SKILL.md)**（[`taste-and-songwriting.md`](skills/music-compose/references/taste-and-songwriting.md)）  
   Step 0 真实歌单核对闸门、口味画像聚类、专辑 BPM/调式/配器多样性矩阵、AI 套话黑名单、双语感官作词，以及 6 行两段式主歌与自然过渡结构。
2. **[`music-produce`](skills/music-produce/SKILL.md)**（[`open-model-shootout.md`](skills/music-produce/references/open-model-shootout.md)）  
   Phase 0 开源模型盲测协议、源模型能力天花板止损阀、远端 GPU 任务设计、盲听评分标准、抗伪影配器选型与声明式多轨 JSON 规范。
3. **[`music-master`](skills/music-master/SKILL.md)**（[`mastering-flac-spec.md`](skills/music-master/references/mastering-flac-spec.md)、[`audio_qc.py`](skills/music-master/scripts/audio_qc.py)）  
   24-bit 96 kHz / 192 kHz FLAC 母带链规范、零依赖 Python 3 质检 CLI（`audio_qc.py`），以及由 `music-master-qc` 执行的独立只读放行。

## 24-Bit 无损 FLAC 母带链要点

- **22 Hz** 高通清理次低频直流与隆隆声
- 轻柔 **Mid/Side** 厅堂声场展宽（超低频保持居中单声道）
- **55 Hz** 受控低频下潜与冲击力
- **240 Hz** 浑浊频段清理
- **3.4 kHz** 平滑去刺耳（压制 2.8–4.5 kHz 神经编解码齿音与毛刺）
- **12.5 kHz** 丝滑空气感高架提升
- 透明低压缩比黏合压缩（glue compression）
- **-1.0 dBTP** 真峰值限幅器
- **`libsoxr`** 线性相位重采样至 **96 kHz 或 192 kHz / 24-bit FLAC**

## 辅助 CLI：`audio_qc.py`

纯 Python 3 标准库实现（本机安装 `ffmpeg`/`ffprobe` 时自动增强解码校验）：

```bash
python3 skills/music-master/scripts/audio_qc.py \
  --lrc path/to/track.lrc \
  --audio path/to/master.flac
```

输出结构化 JSON 报告，覆盖 `.lrc` 单调性与逐字时间戳、非空歌词行、WAV/FLAC 文件头魔数、采样率、位深、声道、时长、WAV PCM / FLAC `ffmpeg volumedetect` 静音与削波检测，以及 `.lrc` 末句与音频时长的交叉校验。全部通过退出码为 `0`，发现阻断性问题退出码为 `2`。

## 范围与边界

`open-music` 严格聚焦于 AI 音乐创作、开源模型制作编排、声明式多轨分轨与无损母带质检。它**不**负责通用产品立项、SaaS PRD 撰写、UI/UX 评审或元项目编排。

## 许可证

MIT — Copyright (c) openAgents.
