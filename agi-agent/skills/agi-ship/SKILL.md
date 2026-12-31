---
name: agi-ship
description: 发版前开源卫生检查与本地打包门禁：查熔断清零、隐私/密钥/路径、一键 verify.sh 与本地产物，禁止擅自强推或自动发布。
---

# `/agi-ship` — 卫生检查与本地打包

1. **熔断清零**：若存在 `.agi/STATE.json`，先确认无未决 `P0`/`P1` 且 `check-breaker` 退出 `0`：
   ```bash
   python3 ../agi-run/scripts/state_ledger.py check-breaker
   ```
2. **开源卫生**：核查无硬编码个人路径、私钥/Token/`.env`、缓存垃圾；确认 `LICENSE` 与 `.gitignore`（含运行态目录）齐全。
3. **一键验收绿**：确认仓库根目录 `verify.sh`（或等价入口）可执行且退出 `0`，严禁 `|| true` 掩盖失败；文档相对链接与 manifest 版本一致。
4. **本地收口汇报**：仅在本地生成分发包并更新台账（`python3 ../agi-run/scripts/state_ledger.py set-phase --phase COMPLETED --note "本地检查通过"`）。**未经明确确认，严禁 `git push --force` 或公开发布。**
