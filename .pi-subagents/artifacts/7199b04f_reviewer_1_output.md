## Review — 直播工作台计划（SOLID + TikTok 可扩展性）

**审查范围**：`docs/superpowers/plans/2026-09-04-live-workbench.md`（Task 0–15 全文）、`src/` 全部 7 文件（565 行）+ 根目录 `main.py`（199 行）、`config/config.yaml`、`docs/tiktok-live-research.md` §2.2–2.3。任务给的 `plan.md`/`progress.md` 路径不存在（实际计划在上面的 docs 路径）。只读审查，未改任何文件。

### Blocker

- **B1 · Store 缺 platform 维度** — Task 2 Step 3（store.py schema）+ Task 12 查询
  - 问题：`viewers(user TEXT PRIMARY KEY)`、`viewer_sessions(user, session_id)` 以昵称做全局主键。TikTok 观众 ID 空间不同（websocket `unique_id` vs 小红书昵称），两平台同名即串档；SQLite 改主键无法 `ALTER TABLE`，届时需重建表+迁移全部历史档案——典型的「现在一行、以后一场迁移」。
  - 最小修改（现在就改 Task 2）：`sessions` 加 `platform TEXT NOT NULL DEFAULT 'xiaohongshu'`；`viewers` 主键改 `PRIMARY KEY(platform, user)`；`viewer_sessions` 主键改 `(platform, user, session_id)`；`record_comment/note_viewer_presence/get_viewer` 加 `platform='xiaohongshu'` 关键字默认参（Task 3/5 调用点零改动）；Task 12 报告 SQL 同步按复合键分组。约 +10 行，现有测试原样通过。

### Major

- **M1 · 驱动隐式接口应形式化为 Protocol** — Task 14 Interfaces + `main.py:148-173` 消费点
  - 问题：接口（`set_callback/setup_bridge/inject_script/is_active`）只存在于“同接口”注释和两处 if/else 分支里；finally 块用 `hasattr(self.listener,'stop')` 鸭子判断。TikTok Phase 2 要加第三个驱动（WebcastListener websocket，research §2.2），无契约则接口易漂移（LSP/DIP 缺口）。
  - 最小修改（Task 14 Step 4 顺手）：新建 `src/driver.py` 定义 `class CommentDriver(Protocol)` 含上述 4 方法 + `stop()`；给 `CommentListener` 补 no-op `stop()` 消掉 hasattr；`main.listener` 加类型注解；ReplayDriver/未来 WebcastDriver 显式实现。约 20 行。
- **M2 · selectors 单平台单文件，且被 Global Constraints 钉死** — Global Constraints 第 4 条 + Task 11 Step 2 + `src/config_loader.py:81`
  - 问题：全部平台选择器（含 Task 11 新增 `stream_key`）塞进同一平铺 dict；TikTok DOM 完全不同，届时要么污染同一文件要么改加载逻辑。research §2.3 MVP 自己都预言了 `config/selectors/{platform}.yaml`。
  - 最小修改（Task 0 或 Task 13）：现有 `selectors` 段原样平移到 `config/selectors/xiaohongshu.yaml`；`selectors` property 按 `platform` 键选文件，文件缺失时回退内联段（兼容）；Task 11 的 `stream_key` 直接落平台文件。约 30 分钟，OCP 收益最大的一处。
- **M3 · Prompt 与播报文案硬编码「小红书直播间」** — `src/reply_generator.py:43,44,74,86` + plan Task 5 Step 1 / Task 9 Step 1
  - 问题：AI persona（“小红书直播间的 AI 数字人助手”）、字数上限（“不超过30字”）、两条中文兜底话术写死在代码；本计划又把“老朋友来了…”“已经有 N 个人在问”中文模板直接写进 main.py 接线。TikTok 多语言时要翻 3 处代码而非改配置。
  - 最小修改（不做语言检测，只做文案外置）：Task 9 把 3 条播报模板进 config（`tts.templates.*`，`{user}/{count}/{text}` 占位）；`reply_generator` 的 persona 句与字数读 `ai.persona_template`/`ai.max_reply_chars`，缺省值=现文案，行为零变化。

### Minor

- **m1 · `live.url` 单平台假设** — `src/config_loader.py:62` + Task 10（launcher 用 `config.live_url`）+ Task 11（`live.stream_key_url`）。最小修改：Task 13 加顶层 `platform: xiaohongshu`，`live_url` property 读 `live.{platform}.url` 并回退 `live.url`；launcher 本身是通用 shell 命令，无需改。
- **m2 · 登录提示绑死小红书** — Task 0 Step 3 `ensure_logged_in`（“请登录小红书”）。改读 `browser.login_prompt`，缺省现文案，0.5 行。
- **m3 · 热指令别名硬编码 if/elif** — `main.py:47,54-63`。语法 `[\[【]` 本身中英兼容（research 明确“原样保留零成本迁移”），**不建议**抽象；可选把 `status→[status,状态]` 映射进 config `hot_commands:`，不强制。
- **m4 · `normalize()` 中式标点假设** — Task 4。英文去空格后 SequenceMatcher 基线相似度虚高（"how much is it" vs "how much is shipping"），TikTok 英文场景会过聚类。最小修改：`QuestionAggregator(normalize_fn=normalize)` 可注入，2 行，现在不实现英文版（embedding 归入 research Phase 2）。

### 应推迟到 TikTok 接入时（YAGNI，勿现在做）

1. `PlatformAdapter` 平台抽象类层级（research §2.2）——B1+M1+M2 已是全部便宜前置项，Adapter 等第二平台真接入再提炼。
2. `MessageSender.send_mode: auto|suggest`（TikTok 合规保险丝）——现在会伤害小红书核心价值，TikTok MVP 时加。
3. 语言检测、电商 prompt 模板、商品事实表注入——M3 的文案外置已使这些变成纯配置/单文件改动。
4. websocket 双通道监听抽象——Protocol（M1）已覆盖，TikTokLive 作为第三实现落地即可。
5. 跨平台 viewer 身份归一——远期议题，platform 复合主键已防数据混淆。
6. Store/Aggregator/TTS/Overlay/Report 的平台子类——这些组件本就平台无关，平台差异只应存在于 driver、selectors 文件、文案配置三处。
7. ConfigLoader 接口化/依赖注入框架——个人工具，直接依赖具体类足够。

### 结论

必改仅 **B1**（~10 行）；M1–M3 属顺手改（合计 <1 人天增量）；m1–m4 可选。修订后 TikTok 接入成本：**低→中**——工作台六组件（Store/Aggregator/TTS/Overlay/Report/launcher）近零改动，成本集中在 TikTok 监听通道本身（实测抓 DOM 或 TikTokLive websocket + 签名服务，research 估 MVP 3–5 人天），这是任何架构都省不掉的固有成本而非本计划的结构债。**若 B1 不改**，届时 viewers 重建迁移会把成本推高半档并冒档案丢失风险。