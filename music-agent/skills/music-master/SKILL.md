---
name: music-master
description: 发烧级 24-bit 96k/192k 无损 FLAC 母带链规范、零依赖 Python .lrc/WAV/FLAC 质检 CLI，以及由 music-master-qc 执行的只读终审闸门。
---

# music-master

使用本技能将过审分轨或混音处理为 **96 kHz 或 192 kHz / 24-bit 无损 FLAC** 母带，执行零依赖自动化质检，并交由只读的 `music-master-qc` 完成独立终审。

## 参考文档与工具

- [`references/mastering-flac-spec.md`](references/mastering-flac-spec.md) — 完整母带链参数、`libsoxr` 线性相位重采样指南与 `ffmpeg` 参考命令。
- [`scripts/audio_qc.py`](scripts/audio_qc.py) — Python 3 标准库 CLI（安装 `ffmpeg`/`ffprobe` 时自动增强解码校验），检查 `.lrc` 单调性/非空行、WAV/FLAC 文件头、采样率、位深、声道、时长、WAV PCM / FLAC `ffmpeg volumedetect` 静音与削波检测，以及 `.lrc` 末句与音频时长的交叉校验。
- 质检评审员：[`../../agents/music-master-qc.md`](../../agents/music-master-qc.md)

## 工作流

1. **母带前分轨与歌词审计**  
   在执行母带 DSP 前，先对 `.lrc` 和待处理混音/分轨运行 `audio_qc.py`：
   ```bash
   python3 scripts/audio_qc.py --lrc path/to/track.lrc --audio path/to/premaster.flac
   ```
   先修复乱序/空行歌词、末句超长、损坏文件头或静音轨，再进入母带链。
2. **执行 24-bit 无损 FLAC 母带链**  
   严格按 `references/mastering-flac-spec.md` 的信号流顺序处理：
   - `22 Hz` 次低频高通清理
   - 轻柔 Mid/Side 厅堂声场展宽（低频保持单声道居中）
   - `55 Hz` 受控低频冲击
   - `240 Hz` 浑浊频段清理
   - `3.4 kHz` 平滑去刺耳（压制 2.8–4.5 kHz 神经编解码齿音）
   - `12.5 kHz` 丝滑空气感高架
   - 透明低压缩比黏合压缩
   - `-1.0 dBTP` 真峰值限幅
   - `libsoxr` 线性相位重采样至 **96 kHz 或 192 kHz / 24-bit 无损 FLAC**
3. **避免默认输出超大未压缩 WAV**  
   最终母带统一交付为无损 **FLAC**（`sample_fmt s32` / `bits_per_raw_sample 24` 或原生 24-bit FLAC 流）。仅当外部工具不支持 FLAC 读写时，才在临时目录短时保留中间 WAV。
4. **母带后自动化质检**  
   对导出的 FLAC 母带与定稿 `.lrc` 再次运行 `audio_qc.py`。确认退出码为 `0`，并逐项检查告警信息（例如削波风险、采样率 < 96 kHz、位深 < 24-bit、`ffmpeg`/`ffprobe` 可用性）。
5. **独立只读终审**  
   调用 `music-master-qc` 并附上 `audio_qc.py` JSON 报告、母带命令与产物路径。请明确说明：自动化 CLI 校验无法替代最终人工听感复核（如情绪感染力、微妙的 F0 漂移或细微机械颤音）。

## 退出标准

- `audio_qc.py` 对定稿 `.lrc` 与母带音频均返回退出码 `0`（确认非静音且 `.lrc` 末句未超出音频时长 `+ 1.0s`）。
- 母带输出为 **96 kHz 或 192 kHz / 24-bit 无损 FLAC**，严格遵守 `-1.0 dBTP` 真峰值上限。
- `music-master-qc` 给出 `PASS`（或明确列出仍处于 `unverified` 的人工听感复核项）。
