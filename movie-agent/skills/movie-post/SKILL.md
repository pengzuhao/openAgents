---
name: movie-post
description: AI 影视后期母带合成与双轨 QC 技能。执行 -14 LUFS 响度母带（loudnorm 后紧接 aresample=48000）、<0.02s 声画对齐、RMS > -40 dBFS 断言、真实语音边界双语字幕，并按 Mode A / Mode B 组织验片交付。
---

# movie-post — 后期母带、双语字幕与双轨验片

当单镜视频与配音落盘后，需要合成整集/样片并提交 `movie-qc` 独立验片时使用本技能。

## 核心规则入口

- 全部技术阈值、ffmpeg 滤镜顺序规范与 Mode A / Mode B 双轨裁决标准见：`references/post-and-qc-rubric.md`

## 执行步骤

1. **逐镜音频质检前置过滤**  
   - 用 `ffprobe`/`ffmpeg` 检查每镜有效音频轨道，确认无静音坏镜、无爆音。
   - **硬断言**：每镜有声片段 **`RMS > -40 dBFS`**；低于阈值且本应有对白/音效的镜头标为失败，回退尾队列或重新配音。
2. **响度母带与 48kHz 防截断顺序（硬规）**  
   - 音频母带目标统一为 **`-14 LUFS`**（建议真峰值 `-1.0 dBTP`）。
   - **必须**在 `loudnorm` 滤镜之后**紧接 `aresample=48000`**，再接 `atrim` / `afade` 等裁切与淡入淡出滤镜：
     ```text
     loudnorm=I=-14:TP=-1.0:LRA=11,aresample=48000,atrim=0:<target_dur>,afade=t=out:st=<fade_start>:d=0.05
     ```
     原因：`loudnorm` 内部会上采样至 `192000 Hz`，若未先显式降回 `48000 Hz` 就接 `atrim`/`afade`，易引发采样率错算与尾音截断。
3. **声画时长精确对齐**  
   - 对每镜与拼接后成片执行实测对比：`ffprobe` 读取视频流与音频流真实时长。
   - **硬断言**：**`|video_dur - audio_dur| < 0.02s`**。如超差，优先校正音频尾静音填充/裁切或对齐视频帧数，禁止带着肉眼可察的音画错位交片。
4. **基于真实 RMS 语音边界的高对比双语字幕**  
   - 依据实际音频波形的 RMS 能量起止边界切分字幕时间戳（拒绝按字数均分或盲猜固定秒数）。
   - 双语字幕（例如主语言上行、英文下行）须具备清晰高对比描边/半透明底衬、安全边距与合理换行，确保在亮暗场景下均易读。
5. **整集拼接与验片包准备**  
   - 汇总：成片路径、字幕文件（SRT/ASS）、`shot_manifest_tool.py summary`、各镜 `duration_s` / `rms_dbfs` / 声画差明细、整体 LUFS 实测结果、抽帧检查与 GPU 活跃归零证明。
   - 派发只读 `movie-qc` 执行双轨裁决：
     - **Mode A（`pilot`）**：严格校准，锁定黄金样片基准（如需要可由 `movie-director` 提议桥接外部独立影评插件复审）。
     - **Mode B（`production`）**：对照已获批黄金样片快速验收，硬故障阻断，主观微调不卡批处理。

## 交付检查清单

- [ ] 音频响度实测达 `-14 LUFS`（容差 `±1.0 LU`）。
- [ ] `loudnorm` 后已显式接 `aresample=48000` 再做 `atrim`/`afade`，无尾音截断。
- [ ] 全部单镜与整片 `|video_dur - audio_dur| < 0.02s`。
- [ ] 有声镜头 `RMS > -40 dBFS`。
- [ ] 双语字幕基于真实 RMS 语音边界对齐且高对比可读。
- [ ] 已由只读 `movie-qc` 出具对应模式（Mode A 或 Mode B）的 5 段式验片报告。
