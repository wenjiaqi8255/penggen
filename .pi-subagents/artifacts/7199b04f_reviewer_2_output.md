所有验证已完成。以下是评审意见。

## 评审：docs/superpowers/plans/2026-09-04-live-workbench.md（对照 main.py / src/*.py 现状）

### 阻塞性问题（不修无法按计划开工/验收必失败）

**B1. Task 14 Step 5 ② — replay 模式首次 inject 无人触发，app 秒退**
- 位置：Task 14 Step 5 ②（run() 接线）
- 问题：inject 触发点加在 `_monitor_and_reinject` 开头，但 replay 分支用 `wait_finished()` **替换**了 `asyncio.gather(..., self._monitor_and_reinject())`，该协程从未被调度 → `ReplayDriver._task` 永远是 None → `wait_finished()` 立即返回 → `run()` 直接走 finally，一条评论都不回放。
- 修复（replay 分支改为）：
```python
        if self.config.get('driver', 'real') == 'replay':
            await self.listener.inject_script()   # 首次播放在这里触发
            await self.listener.wait_finished()
        else:
            await asyncio.gather(self._report_metrics(), self._monitor_and_reinject())
```
（`_monitor_and_reinject` 开头的 early-return 可保留为防御，但不再是唯一触发点。）

**B2. Task 15 Step 1 cmd_replay — overlay 查询晚于 app 退出，连接拒绝崩溃**
- 位置：Task 15 Step 1 `run_all()`
- 问题：replay 脚本实际播放仅需 ~1.1s（speed=20），6 条评论串行处理（每条 ≥2s sleep + AI 延迟，无 key 时 ~12.6s）后 `run()` 返回、finally 停掉 overlay；而 urlopen 固定在 16.1s 才发起 → `URLError: Connection refused`，断言全部不执行。
- 修复（改为轮询、且在 task 存活期间取状态）：
```python
    async def run_all():
        task = asyncio.create_task(app.run())
        await asyncio.sleep(max(c.get('delay', 0) for c in script) / speed + 3)
        state = None
        while state is None and not task.done():
            try:
                state = json.loads(urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/state", timeout=2).read())
            except Exception:
                await asyncio.sleep(0.3)
        await task
        return state or {}
```

**B3. Task 12 Step 1 vs Step 3 — 报告文案与测试断言不匹配，测试永远红**
- 位置：Task 12 Step 1（test_report_content）vs Step 3（generate_report 的 lines）
- 问题：实现输出 `- 发言观众: 2 人（新观众 1 / 回头观众 1）`；测试断言 `"本场观众: 2"`、`"回头观众: 1"`、`"新观众: 1"`（带冒号）。实测三个子串均为 False。
- 修复：断言改为 `"发言观众: 2"`、`"回头观众 1"`、`"新观众 1"`（或统一实现文案，二选一，保持一致即可）。

**B4. Task 8 Step 3 vs Step 1 — 注入的 player 从未生效，test_speaks_and_throttles 必挂**
- 位置：Task 8 Step 3 `_worker` vs Step 1 fake_player
- 问题：`proc = await asyncio.create_subprocess_shell(self._player(path))` 把注入的 async 函数返回的 coroutine 传给 create_subprocess_shell → TypeError → 被 except 吞掉 → `played` 恒为空。接口宣称"player 可注入"与实现矛盾。
- 修复：
```python
            try:
                await self._synth(text, self.voice, path)
                result = self._player(path)
                if asyncio.iscoroutine(result):
                    await result
                else:
                    proc = await asyncio.create_subprocess_shell(result)
                    await proc.wait()
```

**B5. Task 6 Step 1 — TestClient 未 start_server，测试必挂（已实测）**
- 位置：Task 6 Step 1 test_state_endpoint
- 问题：`uv add aiohttp` 将装到 aiohttp 3.14.x；实测 `TestClient(TestServer(app))` 后直接 `await client.get(...)` 抛 `AssertionError`（server 未启动），`async with` 写法则通过。
- 修复：
```python
    async with TestClient(TestServer(server.create_app())) as client:
        resp = await client.get("/api/state")
        ...
```
（`asyncio_mode = "auto"` + pytest-asyncio 本身兼容，无需改。）

**B6. Task 10 Step 1 — 测试引用未导入的名字，NameError**
- 位置：Task 10 Step 1 test_port_open_true_false / test_chrome_command_only_for_attach
- 问题：只 `from src.launcher import build_commands`，`port_open`、`build_chrome_command` 裸用 → NameError。
- 修复：`from src.launcher import build_commands, build_chrome_command, port_open`

### 主要问题

**M1. main.py 路径系统性写错（src/main.py ≠ 实际根目录 main.py）**
- 位置：File Structure 树、Task 3/5/9/12/14 的 Files 与 `git add src/main.py`
- 问题：main.py 在仓库根目录（`from src.config_loader import ...` 即证）。照抄会新建 `src/main.py` 造成双 main，`import main` 与运行入口分叉。
- 修复：全部改为 `main.py`（根目录）；提交命令 `git add main.py`。

**M2. 配置文件被 .gitignore 忽略，计划却反复 `git add config/config.yaml`**
- 位置：Task 0 Step 6、Task 7 Step 5、Task 9 Step 4、Task 10 Step 5、Task 14 Step 8；现状 .gitignore 含 `config/config.yaml`
- 问题：git add 被拒/静默跳过，新 clone 缺 browser/overlay/tts/launcher 配置 → AC2/AC3 复现失败。
- 修复：提交命令一律改为同步 `config/config.yaml.example`（Task 13 已有该文件），或 `git add -f config/config.yaml`（不推荐，含房间 URL）。

**M3. Task 3 Step 1 插入锚点错误 → NameError**
- 位置：Task 3 Step 1「`user = comment.get('user')` 之后」
- 问题：现码中 `content`/`is_host` 在 user 之后两行才定义，字面照插则 `record_comment(..., content, is_host, ...)` 抛 NameError（每条评论必崩）。
- 修复：锚点改为「`is_host = comment.get('is_host', False)` 之后」。

**M4. AC4「禁用组件」变体无任何具体测试**
- 位置：AC4 / Task 15
- 问题：uat replay 恒开 overlay+tts；没有"overlay.enabled=false / tts.enabled=false 时入库与回复链路不变、无未捕获异常"的验证手段。
- 修复：给 `cmd_replay` 加 `--no-overlay/--no-tts` 开关（uat_cfg 强制 `overlay.enabled=False` / `tts.enabled=False`），跑一遍并断言评论入库数不变、进程 exit 0。

**M5. AC5 声称 L1 可测，实际工具链测不到；播报接线零测试**
- 位置：AC 表 / Task 15 Step 2 Expected
- 问题：uat 每次删除 uat_replay.db → 永远单场次，`note_viewer_presence` 跨场事件在 L1 无法触发；Task 5 的 presence→tts.speak 接线在 L0/L1 均无断言（"老朋友来了…"文案无人验证）。计划自己也承认退到 L0，与 AC 表矛盾。
- 修复：cmd_replay 增加 `--seed-returning` 选项：建库后预插一条历史 session + viewer_sessions 行，断言 uat_tts.log 含 `老朋友来了`。

**M6. Task 11（排在 Task 14 之后）的接线在 replay 模式会崩**
- 位置：Task 11 Step 2（main.py run() 中加 goto/copy_stream_key/go_back）
- 问题：插入点在 if/else 浏览器分支之后的话，replay 模式 `browser_manager.page` 为 None → `page.goto` AttributeError → 未捕获异常，破坏 AC4 与 B1/B2 修好后的 replay。
- 修复：整段包进 `if self.config.get('driver', 'real') != 'replay' and key_url:`（或放入 else 分支内）。

**M7. Task 15 回放时序 — 入库断言 flaky**
- 位置：Task 15 cmd_replay `check("AC3/AC4 评论入库", n_comments == len(script), ...)`（在 16.1s 固定时刻查）
- 问题：评论处理串行（每条 ≥2s + AI 延迟 0–30s），慢 AI 时 16.1s 时入库数 < 6 → 偶发红。
- 修复：把 DB 断言移到 `await task` 之后（run() 结束、连接已关）再查，B2 补丁中已含 `await task`。

### 次要问题

- **m1.** Task 15 preflight overlay 端口检查是恒真式：`check("overlay 端口", not in_use or in_use, ...)` 永远 ✅。改为：被占用时 `skip(...)`，否则 `check(..., True)`。
- **m2.** AC6「Playwright 截图 + 视觉模型验收」没有任何实现步骤/工具，纯人工。补一个 uat 子命令或注明降级为纯人工判定。
- **m3.** Task 5/7/9（main.py 接线）无 L0 测试，仅靠 L1 兜底；AC5 文案因此完全无断言（并入 M5）。
- **m4.** Task 0 Step 2 预期失败信息写 `'cdp_endpoint'`，实际先抛 `'mode'` AttributeError；描述微误，不影响执行。
- **m5.** main.py 各任务对 finally 块多处「最前面/同一锚点之后」插入（listener.stop vs end_session；tts.stop vs 报告 vs store.close），相对顺序无说明。按"listener.stop → overlay.stop → tts.stop → 报告 → store.close"落实即可；end_session 在报告之前（Task 3「最前面」）成立。

### 细枝末节

- Task 3 给 main.py 加 `import os` 但无处使用，删。
- Task 2 `__import__("time").time()` 改为顶部 `import time`。
- `build_chrome_command` 的 profile 未 `os.path.expanduser`（shell=True 下 `~` 恰好可用，但显式展开更稳）。
- uat `expect_seconds = max(delay)/speed + 15` 建议注释说明 15s 是处理余量（M7 修复后此值只影响等待下限）。

### 依赖与顺序核验（通过项）

- 上线顺序 1→0→2-3→4-5→8-9→6-7→10→12→14-15→11→13 内部自洽；Task 0 的 `browser.mode/cdp_port/chrome_profile` 被 Task 10 正确消费 ✅
- (d) SequenceMatcher：("这个多少钱","这个多少钱啊")=0.909≥0.75 聚类 ✅，("这个多少钱","可以发顺丰吗")=0 不聚类 ✅，数学成立
- (e) test_store 时序无墙钟依赖，presence/record 顺序敏感性与断言一致 ✅；(h) total_comments 在播报文案中未被使用，无冲突 ✅
- (f) test_tts 节流：`_last_spoke` 基于 monotonic 且 `asyncio.sleep` 不提前唤醒，gap≥0.19，断言阈值 0.15 余量充足，CI 稳定 ✅
- Task 3/5/7/9/12/14 对 main.py 的锚点式编辑除 M1/M3 外互不冲突 ✅

### 「必须修才能开工」清单

1. B1 replay 首次 inject 触发点（Task 14）
2. B2 uat overlay 查询改轮询（Task 15）
3. B3 Task 12 测试/实现文案对齐
4. B4 Task 8 player 注入分支
5. B5 Task 6 TestClient `async with`
6. B6 Task 10 测试补 import
7. M1 全部 `src/main.py` → `main.py`
8. M2 配置提交策略（example 或 -f）
9. M3 Task 3 插入锚点后移到 `is_host` 行后