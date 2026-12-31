---
name: movie-shoot
description: 解耦并发 AI 影视拍摄与云端 GPU 调度技能。涵盖参考图锚定批处理限流、CLI 503 浏览器接管、180s 配额节流探测、WebSocket 断线 nohup 轮询恢复、VAE tile 不变性硬断言、尾队列重试与 GPU 归零核验。
---

# movie-shoot — 解耦并发拍摄与 GPU 流水线调度

当分镜脚本已通过 `movie-script` 校验，需要调度参考图生成与云端/免费 GPU 视频拍摄时使用本技能。

## 核心规则入口

- 完整故障恢复与运行手册见：`references/gpu-pipeline-runbook.md`
- 镜头状态机与尾队列 CLI 见：`scripts/shot_manifest_tool.py`

## 执行步骤

1. **初始化唯一状态清单**  
   ```bash
   python3 skills/movie-shoot/scripts/shot_manifest_tool.py init \
     --manifest work/ep01_manifest.json \
     --shots work/ep01_shots.json \
     --episode EP01 \
     --max-retries 1
   ```
   禁止靠内存列表或零散笔记追踪镜头状态。
2. **参考图批量锚定与限流**  
   - 所有镜头优先完成参考图绑定与落盘（拒绝无锚点盲抽）。
   - 生图请求控制在 **3–4 并发/批**，遇 `429`/`503` 自动指数退避并记账。
3. **建立持久化云端 GPU 作业（无人值守）**  
   - 优先使用云端持久会话执行，确保本地休眠/断网不影响拍摄。
   - **CLI 分配遇 `503`**：回退浏览器 UI 连接并接管既有会话（session adopt）。
   - **配额探测节流**：探测间隔保持 **`180s`**，且每次仅探测 **单个目标 GPU**，避免触发快速拒单冷却。
   - **WebSocket `exec` 断线**：立刻切到无头 `nohup` 启动 + HTTP 日志/产物文件轮询。
4. **开拍前安全硬断言**  
   - 强制校验 **VAE tile 尺寸与训练配置完全一致**；如遇显存 OOM，**改为单 tile 分批解码（batch=1 tile），绝不篡改训练期 RoPE tile 尺寸**。
   - 强制校验每镜帧数上限在安全区间内，防止非法显存访问与马赛克/撕裂伪影。
5. **解耦并发拍摄与尾队列**  
   - 持续从主队列拉取待拍批次（让 GPU 始终满载）；多卡并行时传入 `--worker <id>` 标记归属（省略则默认为 `default`）：
     ```bash
     python3 skills/movie-shoot/scripts/shot_manifest_tool.py next-batch \
       --manifest work/ep01_manifest.json --size 4 --claim --worker gpu-1
     ```
   - 若某 worker 失联留下 `shooting` 僵尸镜，执行回收（支持 `--worker` 与 `--older-than-sec` 过滤，`main` 镜回 `pending`，`tail` 镜回 `requeued`）：
     ```bash
     python3 skills/movie-shoot/scripts/shot_manifest_tool.py recover-stale \
       --manifest work/ep01_manifest.json --worker gpu-1 --older-than-sec 600
     ```
   - 单镜一旦生成完成：**立即校验可读性/时长/无坏帧并下载落盘**，马上更新清单：
     ```bash
     python3 skills/movie-shoot/scripts/shot_manifest_tool.py mark \
       --manifest work/ep01_manifest.json --id S001 --status done \
       --output renders/S001.mp4 --duration-s 4.02 --rms-dbfs -21.4
     ```
   - **单镜失败绝不阻塞后续主队列镜头**：将其压入尾队列等待主队列空闲时热缓存重拍（默认最多 1 次重试）：
     ```bash
     python3 skills/movie-shoot/scripts/shot_manifest_tool.py requeue \
       --manifest work/ep01_manifest.json --id S002 --error "oom_or_corrupt"
     ```
     若 `requeue` 返回非零退出码（`3`，已达重试上限），立即执行 `mark --status quarantined` 并上报，**禁止死循环重试**。
     处于终态（`done` / `quarantined`）的镜头默认拒绝 `requeue`（退出码 `1`）；仅在确认需人工重拍时显式传入 `--force-terminal`。
   - 如处于 **Mode A（样片校准）**，仅投喂标记 `pilot_candidate: true` 的样片批次，完成即移交 `movie-post` 与 `movie-qc` 锁定黄金样片基准。
6. **汇总与强制关机归零**  
   - 输出清单汇总：
     ```bash
     python3 skills/movie-shoot/scripts/shot_manifest_tool.py summary \
       --manifest work/ep01_manifest.json
     ```
   - 确认 `gpu_safe_to_shutdown == true`（或本批次已全部收口/隔离）后，关闭全部云端 GPU 分配，实测核验活跃 GPU 实例数 **`== 0`**，保留命令输出作为交付证据。

## 交付检查清单

- [ ] 全过程由 `shot_manifest_tool.py` 状态清单驱动，原子写入无损坏。
- [ ] 参考图批处理限流 3–4 并发并带 `429`/`503` 退避。
- [ ] VAE tile 尺寸不变性断言与安全帧数上限均已生效。
- [ ] 失败镜头均走尾队列且遵守 `max_retries` 上限（无无限重试）。
- [ ] 已执行云端 GPU 释放并核验活跃实例数为 `0`。
