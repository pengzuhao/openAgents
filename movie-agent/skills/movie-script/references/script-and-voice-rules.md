# 剧本分镜与台词语音规范

本文件是 `movie-script` 的唯一细则来源。所有分集改编、分镜 JSON 与口播台词必须遵守下列约定。

## 1. 长叙事完整性规范

- 按自然戏剧段落拆集，典型目标为 **单集约 15–25 分钟**（约 150–300 个动态镜头，视节奏而定），整季可延伸至数小时。
- **分集时长与镜头数防缩水核算公式**：`预计镜头数 ≈ 目标时长(秒) / 单镜有效时长(秒)`。例如目标 `20` 分钟（`1200` 秒）、单镜有效时长约 `5` 秒时，预计需要约 `230–250` 个动态镜头；若分镜总覆盖时长 **低于目标时长 `70%`**，自动判定为“浓缩剪辑/跳剧情蒙太奇”并打回重拆，禁止缩水开拍。
- 每个核心冲突、人物关系转折与因果伏笔必须有独立镜头承接，禁止用“一句话旁白 + 静止插画”跳过关键剧情。
- 避免连续超过 3 个无动作纯环境静镜；纯氛围镜亦须写明光线变化、风/雨/烟尘或缓慢推拉摇移等真实视觉运动。

### 物理动作避坑禁令

AI 视频生成对高速小物体运动与剧烈机位晃动极易出现穿模、融化与人脸畸变，分镜撰写时必须主动规避：
- **禁止高速抛掷/接住小物体**（如抛硬币、甩飞钥匙/卡片、快速丢出道具），改用稳态递交、桌面推近或动作起止分镜切接。
- **禁止复杂手指微操特写**（如高速打字、系细绳/穿针、翻找多件细碎道具），改用中景手势、关键结果特写或遮挡剪辑。
- **禁止剧烈手持剧晃与急甩运镜**（易触发面部形变与背景撕裂），优先采用稳定电影调度（slow dolly、锁定机位、平缓横摇/跟移）。

## 2. 镜头清单 JSON 推荐结构

```json
{
  "episode": "EP01",
  "title": "Episode 01",
  "target_duration_sec": 1200,
  "characters": [
    {
      "id": "CHAR_A",
      "ref_image_id": "REF_CHAR_A_01",
      "visual_anchor": "short dark coat, warm tungsten side light, realistic cinema texture",
      "voice_lock": {
        "gender": "female",
        "age_band": "mid-20s",
        "timbre": "clear, slightly husky, natural breath",
        "default_emotion": "restrained"
      }
    }
  ],
  "shots": [
    {
      "id": "S001",
      "scene": "SC01",
      "pilot_candidate": true,
      "ref_images": ["REF_CHAR_A_01", "REF_ENV_STATION_01"],
      "camera": "medium close-up, slow dolly in",
      "action": "character looks up toward the platform clock, exhales lightly in cold air",
      "speaker": "CHAR_A",
      "emotion_polarity": "tense-restrained",
      "dialogue": "雨停了，我们现在走。",
      "dialogue_en": "The rain stopped. We leave now.",
      "max_frames": 121
    }
  ]
}
```

## 3. 台词长度与呼吸节奏

- **硬上限**：单镜中文口播 `≤ 15` 字（仅统计汉字与字母数字，不计标点与空格）。英文对白建议对应 `≤ 10` 个单词。
- 超过上限时优先按意群拆镜（正反打、听众反应镜、动作切镜），不要强行加速语音。
- 保持真实口语停顿：拒绝机械播音腔、拒绝长篇书面语硬塞单镜。

## 4. 高风险中文多音字回避策略

TTS 与语音克隆模型在上下文较短时极易误读多音字。`scripts/polyphone_check.py` 会扫描以下常见高风险字（包括但不限于）：

`重`、`行`、`长`、`还`、`得`、`着`、`乐`、`数`、`差`、`朝`、`降`、`传`、`调`、`量`、`弹`、`泊`、`藏`、`系`、`觉`、`应`、`模`、`血`、`露`、`曾`、`空`、`当`、`更`、`度`、`处`、`盛`、`角`、`干`、`校`、`为`、`落`、`背`、`散`、`卷`、`舍`、`载`、`供`、`削`、`塞`

处理优先级：
1. **改写同义词**（首选，最稳）：例如“重新开始”→“再次开始”；“银行”→具体语境若可避免则避开，否则显式注明拼音覆写。
2. **明确上下文或 SSML/拼音标注**：若剧情名词不可替换，须在人工确认后通过 `--allow` 豁免并把读音标注写入配音提示词。
3. **禁止静默跳过**：不得未核查就带着高风险多音字进入批量配音。

## 5. 说话人性别 / 年龄 / 情绪极性锁定模板

每条配音/音画联合提示词必须显式写入：

```text
[Speaker Lock] gender={female|male|neutral}; age={child|teen|20s|30s|40s|elder}; timbre={concise acoustic cue}; emotion_polarity={calm-warm|tense-restrained|urgent-fearful|grief-subdued|determined-bright}; pace={natural conversational, no robotic cadence}.
```

- 禁止省略 `gender` 与 `age` 依赖模型猜字面推断。
- 同一场戏内相邻镜头的 `emotion_polarity` 必须逻辑连贯，情绪突变需有画面动作或台词铺垫。
- 明确排斥词：`no flat narrator tone, no robotic TTS cadence, no static slideshow feel`。
