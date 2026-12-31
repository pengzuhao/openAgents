# 云端 GPU 解耦拍摄与容错运行手册

本手册固化 AI 影视批量拍摄中的真实故障应对策略，供 `movie-producer` 在 `movie-shoot` 阶段严格执行。

## 1. 解耦并发拓扑

三个环节独立推进、通过状态清单与落盘目录解耦：

1. **参考图与准备线**：保持 `3–4` 并发/批的限流速率，遇 `429`/`503` 按 `2s -> 4s -> 8s -> 16s` 指数退避（带随机抖动），提前为后续镜头备齐锚定参考图。
2. **GPU 拍摄主线**：持续从 `main` 队列领取 `pending` 镜头连续拍摄。**严禁**在第 `N` 镜拍完后停等人工审查或 QC 才启动第 `N+1` 镜。
3. **落盘校验与尾队列**：每镜落盘即做轻量硬检查（文件存在、可被 `ffprobe` 解析、时长正常、非黑帧/静态冻结、基础音频 RMS 检查）。不合格镜头立刻 `requeue` 压入 `tail` 队列；仅在主队列推进完毕或批间空隙消费尾队列，单镜默认最多热缓存重拍 **1 次**。

## 2. 多卡并发分片认领与断线僵尸回收

- **多卡并发分片认领**：多台 GPU/worker 并行消费同一份清单时，领取批次必须带上 `--worker` 标识，避免重复认领与归属混淆：
  ```bash
  # gpu-1 与 gpu-2 各自原子认领互不重叠的分片
  python3 skills/movie-shoot/scripts/shot_manifest_tool.py next-batch \
    --manifest work/ep01_manifest.json --size 4 --claim --worker gpu-1
  python3 skills/movie-shoot/scripts/shot_manifest_tool.py next-batch \
    --manifest work/ep01_manifest.json --size 4 --claim --worker gpu-2
  ```
  当镜头被 `mark` 更新为 `done` / `failed` / `quarantined` / `pending` 时，工具会自动清空 `worker` 与 `claimed_at`。
- **断线僵尸回收**：某台 worker 崩溃、失联或被抢占后，先核验远端是否已有完整成片并补记 `mark --status done`，再将残留的 `shooting` 僵尸镜回收回原队列（`main` → `pending`，`tail` → `requeued`）：
  ```bash
  python3 skills/movie-shoot/scripts/shot_manifest_tool.py recover-stale \
    --manifest work/ep01_manifest.json --worker gpu-1 --older-than-sec 600
  ```
- **防本机关机断流**：主拍摄循环与唯一持久化状态清单必须托管在云端持久节点或对象存储上，由远端无头守护进程驱动执行；**严禁**依赖本地笔记本保持常亮/不断网来维持长耗时拍摄流水线。

## 3. 云端/免费 GPU 无人值守与断线恢复

| 故障现象 | 根因特征 | 标准应对动作 |
| --- | --- | --- |
| 本地笔记本休眠/合盖/网络抖动 | 本地前台进程断流 | 优先在持久化云端环境运行主任务，本地仅作为轻量调度与产物同步端 |
| CLI 申请 GPU 返回 `503` | 调度接口瞬时拥塞或排队限制 | 回退到浏览器 UI 建立/查看连接，并采用既有会话接管（session adopt），不要连续猛撞 CLI |
| 配额探测被拒单冷却 | 短时间多卡并发探测触发风控 | **节流探测间隔至 `180s`**，且每次仅探测 **1 个目标 GPU** 型号 |
| WebSocket `exec` 意外中断 | 长连接超时/代理重置 | 立即切换为 **无头 `nohup` 后台启动 + HTTP 日志/产物文件轮询**，把 stdout/stderr 与 PID 写入独立日志文件 |
| 某批次跑一半连接丢失 | 单镜已出片但清单未同步 | 重连后先扫描远端与本地已落盘视频，校验完整性后补记 `mark --status done`，仅继续未完成镜号 |

## 4. VAE Tile 与帧数安全硬护栏

### VAE Tile 不变性断言（防 RoPE 错位与马赛克）
- **绝对禁令**：遇到显存 OOM 时，**严禁**通过缩小/修改训练时固化的 VAE tile 尺寸（或 RoPE 空间窗口维度）来凑显存——这会导致严重的块状拼接伪影与空间错位。
- **唯一正确降显存手段**：保持训练期 VAE tile 尺寸硬断言不变，改用 **单 tile 分批解码（1 tile / batch）**、清理无关缓存或启用安全 offloading。
- 伪代码级开拍前断言：
  ```python
  assert runtime_vae_tile_size == model_trained_vae_tile_size, (
      "Refusing to alter trained RoPE VAE tile size; decode 1 tile per batch instead."
  )
  ```

### 单镜帧数安全上限
- 为每类模型与显存档位设定并断言安全最大帧数（例如 `max_frames <= safe_limit`）。
- 宁可把长动作拆成两镜剪接，也不强行拉长单镜帧数触发非法显存访问（illegal memory access）、画面崩坏或时间一致性漂移。

## 5. 逐镜即刻落盘与清账

- 每拍完一镜立即执行：
  1. 校验远端文件大小 > 0 且可正常解码；
  2. 立刻拉回持久存储（本地或对象存储），避免云端实例意外回收丢失整批成果；
  3. 同步执行 `shot_manifest_tool.py mark --status done` 记录 `output_path`、`duration_s`、`rms_dbfs`；
  4. 失败且未超重试上限 → `shot_manifest_tool.py requeue`；若返回退出码 `3` → `shot_manifest_tool.py mark --status quarantined` 并上报人工复核。

## 6. 收工释放与归零核验

无论本轮是正常完工还是异常止损，**必须**执行收尾三步：
1. 调用 `shot_manifest_tool.py summary` 检查 `pending`、`shooting`、`requeued` 计数与隔离镜列表；
2. 关闭/释放全部云端 GPU 会话与后台任务；
3. 再次查询活跃分配列表，实测确认 **`active_gpu_count == 0`**，并将查询结果原样附在回传报告中。
