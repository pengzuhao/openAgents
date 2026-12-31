# 24-Bit 无损 FLAC 母带链规范

## 1. 默认母带格式策略

- **默认交付格式**：**96 kHz 或 192 kHz / 24-bit 无损 FLAC**（`.flac`，推荐压缩级别 `8`，在不改变任何解码 PCM 采样的前提下获得最小无损归档体积）。
- **禁止把未压缩 WAV 当默认母带**：超大体积的 96k/192k WAV 会平白浪费磁盘与传输带宽，相比位精确的 24-bit FLAC 没有任何音质优势。仅在外部工具缺乏 FLAC I/O 时将其用作临时中间文件。

## 2. 标准母带信号链

在最终编码为 24-bit FLAC 之前，请在浮点精度（内部 `64-bit` 或 `32-bit float`）下按以下顺序处理：

| 环节 | 目标频点/指标 | 参数参考 | 作用 |
| --- | --- | --- | --- |
| 1. 次低频清理 | `22 Hz` | 高通滤波，缓坡（`12 dB/oct` / Butterworth） | 去除直流偏置与吞噬动态余量的不可闻隆隆声 |
| 2. Mid/Side 展宽 | 轻柔厅堂宽度 | `< 120 Hz` 保持单声道居中；Side 轻推（`+0.5` 至 `+1.5 dB`） | 打开自然厅堂纵深，不掏空中央人声 |
| 3. 低频冲击 | `55 Hz` | 偏窄钟形提升（`+0.8` 至 `+1.8 dB`，`Q ≈ 1.4–2.0`） | 给底鼓/贝斯/大提琴提供受控的低频根基 |
| 4. 浑浊清理 | `240 Hz` | 轻柔钟形衰减（`-1.0` 至 `-2.5 dB`，`Q ≈ 1.6–2.2`） | 清理密集神经混音常见的箱体闷响 |
| 5. 平滑去刺耳 | `3.4 kHz` | 平滑钟形/动态衰减（`-1.0` 至 `-3.0 dB`，`Q ≈ 1.5–2.2`） | 驯服 2.8–4.5 kHz 神经齿音、编解码毛刺与拉弦乐刮耳感 |
| 6. 空气感高架 | `12.5 kHz` | 轻柔高架提升（`+0.5` 至 `+1.8 dB`，平滑斜率） | 带来丝滑高频通透感，避免拉起底噪嘶声 |
| 7. 黏合压缩 | 总线轻压 | 低压缩比（`1.5:1`–`2:1`），慢启动（`20–35 ms`），自动/中速释放，`1–2 dB` GR 上限 | 透明凝聚感，保留主歌到副歌的自然动态起伏 |
| 8. 真峰值限幅 | `-1.0 dBTP` | 过采样真峰值上限（`limit=-1.0 dB` / 线性 `0.891`） | 防止跨 DAC 与流媒体转码时产生采样间削波 |
| 9. 重采样 | `96 kHz` 或 `192 kHz` | `libsoxr` 线性相位（`precision=28`，线性相位） | 干净的抗混叠高解析输出，避免异常振铃 |
| 10. 无损编码 | `24-bit FLAC` | `sample_fmt=s32`（24-bit 容器 / `bits_per_raw_sample=24`），压缩级别 `8` | 位精确发烧级母带，体积紧凑 |

> 请结合每首歌的实际听感微调 EQ 增益与压缩阈值——切勿对本已均衡的原声混音机械套用过猛的提衰。

## 3. `ffmpeg` + `libsoxr` 参考流水线

要求本机 `ffmpeg` 已启用 `libsoxr` 支持（可通过 `ffmpeg -filters | grep aresample` 确认）。导出后用 `ffprobe` 与 `audio_qc.py` 校验 24-bit 打包、静音检测与时长一致性：

```bash
ffmpeg -i input_mix.flac \
  -af "\
highpass=f=22:p=2,\
stereotools=mlev=1.0:slev=1.10:softclip=0,\
equalizer=f=55:width_type=q:width=1.6:g=1.2,\
equalizer=f=240:width_type=q:width=1.8:g=-1.5,\
equalizer=f=3400:width_type=q:width=1.8:g=-1.8,\
highshelf=f=12500:g=1.0,\
acompressor=threshold=-16dB:ratio=1.8:attack=25:release=180:makeup=1.0,\
alimiter=level_in=1:level_out=1:limit=0.89125:attack=5:release=50:level=0,\
aresample=96000:resampler=soxr:precision=28:cheby=0:dither_method=triangular" \
  -c:a flac -sample_fmt s32 -bits_per_raw_sample 24 -compression_level 8 \
  output_master_96k24b.flac
```

如需输出 **192 kHz / 24-bit FLAC**，将 `aresample=96000` 改为 `aresample=192000` 即可。提示：面对低频厚重的曲目，使用 `stereotools` 时建议配合分频处理（或确保 Side 通道做 ≥ 120 Hz 高通），让超低频严格保持单声道。

## 4. 伪影排查与母带能力边界

EQ 与限幅只能给底子过硬的成品锦上添花——它们**无法修复**：
- 跨主歌/副歌的严重**人声性别/F0 漂移**
- 明显的**机械 Auto-Tune 颤音**或相位涂抹共振峰
- 已经焊死在干声里的**分轨串音**（人声与密集鼓组粘连）
- 原始分轨内部就已经削波的尖锐金属独奏拉弦乐

一旦遇到上述问题，请退回 `music-producer` 更换种子、调整配器或重跑 Phase 0 开源模型盲测；若连未分轨的原始直出音频都存在明显缺陷，严禁死磕后期超过 **1 轮**，直接触发「源模型能力天花板止损阀」。
