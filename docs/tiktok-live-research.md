# 调研报告：捧哏 Penggen 适配 TikTok 直播卖货场景

> 调研时间：2026-08 ｜ 背景：观众反馈"在 TikTok 上直播卖货的人需要这个功能"
> 本报告回答两个问题：① 这个市场值不值得做、难在哪、谁在做；② 捧哏怎么改、改多少。

---

## TL;DR

1. **市场真实且在涨**：TikTok Shop 2025 全球 GMV $643 亿（+94%），美国 $151 亿，直播占美国 GMV 的比重从 10% 涨到 14%，直播 GMV 同比 +140%。中国跨境卖家是工具付费主力人群。
2. **需求成立**：直播卖货的核心痛点就是"主播没空看公屏，买家的提问（尺码/物流/价格）划走就丢单"。已有 3-4 家融资级竞品验证了付费意愿（$20–89/月/店铺）。
3. **但形态要变**：小红书版捧哏 = AI 以主播身份自动发评论；TikTok 上**头部竞品全部刻意不做"自动发评论"**，只做"读公屏 + 给主播提示/TTS 播报"。原因是 TikTok 明令打击虚假互动和自动化行为，卖家不敢拿主账号冒险。
4. **技术上可行，读比发容易**：读公屏有成熟方案（浏览器注入同款方案 / TikTokLive 开源库）；发评论无官方 API，只能浏览器自动化，属于灰色地带。
5. **建议的适配路线**：MVP 直接复用现有"浏览器注入 + AI 生成"架构，新增"建议模式（自动填入、人工点发送）"；二期换 websocket 监听 + 问题聚类；三期接 TikTok Shop 官方 API（商品目录 + DM 官方自动回复）。核心代码（565 行）质量不错，改造成本低，估 MVP 3–5 人天。

---

## 一、市场与技术评估

### 1.1 市场规模

| 指标 | 数据 | 来源 |
|---|---|---|
| TikTok Shop 2025 全球 GMV | $643 亿，同比 +94%，16 个市场 | Momentum Works / Tabcut, 2026-02 |
| 美国 GMV | $151 亿，同比 +68%（2024: $90 亿） | 同上 |
| 东南亚 GMV | $456 亿（翻倍），印尼 $131 亿为全球第二大市场 | 同上 |
| 直播占美国 GMV | 10%（2024）→ 14%（2025）；H1 2025 直播 GMV 同比 +140% | Momentum Works × 特看科技 |
| 美国生态规模 | 47.5 万店铺、1530 万带货达人 | 同上 |
| 标志性案例 | CozyNest 137 小时马拉松直播单场 GMV 破 $100 万；泡泡玛特开播 10 小时 $600 万 | 行业报道 |

**关键趋势**：
- 美国直播电商渗透率仍远低于东南亚和中国（14% vs 国内直播约占电商 20-30%），**增长空间大**，平台也在主动扶持直播。
- "马拉松式直播"（超长时长）成为美国特色打法 → 主播更需要自动化辅助，工具的"长时间稳定运行"成为硬需求。
- 用户画像：大量**中国跨境卖家**（POP 自运营 + 全托管）在美区/东南亚直播，中文工具的天然目标客户。

**风险提示**：TikTok 美国政策风险从"可能被封"降级为"治理结构变化"（合资方案落地），平台运营正常，但政策面仍是长期变量。

### 1.2 用户需要什么（产品规格）

对标竞品功能，这个场景下的"完整形态"产品应该有：

| 功能 | 优先级 | 说明 |
|---|---|---|
| 实时读公屏 + AI 分析 | P0 | 买家提问聚类（尺码/物流/价格/售后）、购买意向信号（多人问同一问题=即将爆单） |
| AI 生成回复/话术 | P0 | 用观众的语言回复（英语/西语/印尼语…多语言）、符合商品事实、不出禁语 |
| 回复触达 | P0（形态见 §1.4） | 三种：建议面板人工发 / 自动发公屏评论 / 官方 DM 自动回复 |
| 商品上下文 | P0 | "现在讲到哪个 SKU"，AI 回答价格库存才有依据；小黄车/讲品同步 |
| 主播热指令 | P1 | 捧哏已有的 `[status]`/`[prompt]` 机制在 TikTok 同样适用（手机上打字改状态） |
| TTS 语音播报 | P1 | TikTok 生态已有习惯（TikFinity），把 AI 建议念给主播听，主播腾不出手看屏幕 |
| 问题聚合限频 | P1 | 美区直播评论量远大于小红书，同类问题只答一次 |
| 直播后复盘 | P2 | GMV/峰值/漏掉的问题（ZIG/Streamsync 都有） |
| 多直播间管理 | P3 | 代运营/MCN 场景（Opsique、Streamsync Agency 档在做） |

**付费意愿基准**：ZIG 免费版（每周 2 小时）/$20/$50；Streamsync $39/$89/$249（按店铺）；TikFinity 免费+高级订阅。单人卖家 $20–50/月是主流价位，代运营 $250+/月。

### 1.3 竞品地图

**A. AI 副驾驶（读公屏、不发言）— 和捧哏定位最接近**

| 产品 | 定位 | 关键差异 |
|---|---|---|
| **ZIG** (getzig.live) | "AI co-host"，监视 TikTok Live + Whatnot 公屏 | 购买意向检测、问题聚类、AI coach 建议、Pro 档 TTS 语音念给主播、100+ 语言；**只读公开聊天流，不碰账号凭证，不代发评论**；浏览器打开自己直播间接入，手机开播+电脑看屏 |
| **Streamsync** (streamsync.dev) | TikTok Shop 直播全流程 copilot | **纯官方 API 路线**（Shop Partner API + 商品讲品 webhook + DM webhook）+ Claude：直播前 AI 写脚本、目录同步、直播中手机提词器+买点信号、买家 DM 官方通道自动回复、直播后复盘切片；明确宣称"no scrapers, no desktop installs" |

**B. 直播运营平台**：Opsique — 面向团队/代运营的直播中控（AI 写脚本、管评论、置顶商品、排期），卖点是省运营人力。

**C. 观众互动娱乐工具**：TikFinity（TTS 念评论、自动感谢礼物/关注、事件触发，免费 75 条/天）；国内同类"超人直播助手"（弹幕玩游戏+AI 自动回复，宣称支持 TikTok）。这类偏娱乐，不做卖货问答。

**D. 直播挂车成交工具**：SoldLive（FB/IG/TikTok + Shopify，观众评论关键词锁单）。

**E. 官方自带能力（最容易被忽视的"竞品"）**：TikTok Shop Seller Center 的 Customer Messages 已内置 FAQ 卡片、关键词匹配辅助回复、Chatbot 自动回复、AI 回复建议；LIVE Manager（网页中控台）可看评论、置顶商品、排期。**平台免费送了"客服 DM 自动化"，但没有做"直播公屏 AI 问答"** —— 这正是空位。

**F. 国内对标**：多元AI直播助手（抖音/B站/快手，FAQ 语义匹配 + 通义/DeepSeek 兜底生成 + TTS 的"双路回复"架构，和捧哏思路几乎一致，可参考其产品形态）。

**竞争格局小结**：读公屏+提示这条路线已有 2 家成熟玩家（ZIG 便宜轻量、Streamsync 绑定官方 API 深度大）；**"以主播口吻自动回公屏评论"没人敢做**（合规原因），但这恰是捧哏在小红书验证过的核心能力——机会在于做一个**合规优先、可切换自动程度**的版本，切中文跨境卖家（上述竞品全英文界面，中国卖家服务是短板）。

### 1.4 技术通道评估（读/发/官方）

**读公屏（容易，两条路）**：

| 方案 | 原理 | 优点 | 缺点 |
|---|---|---|---|
| ① 浏览器注入（捧哏现有方案） | Playwright 打开 `tiktok.com/@用户名/live` 或 Seller Center LIVE Manager，MutationObserver 抓 DOM | 与现有代码 100% 同构，零新依赖 | 抓取用的登录态就是主播账号，自动化行为挂在主账号上；DOM 混淆 class、虚拟列表、频繁改版 |
| ② TikTokLive 开源库（websocket） | 连接 TikTok 内部 Webcast 推送服务（protobuf），只需直播间用户名，**无需登录** | 结构化事件（评论/礼物/进场/点赞）、不吃账号风险、比 DOM 稳 | 逆向工程非官方，需第三方签名服务 Euler Stream（免费档有限流，生产要付费），有断供风险 |

**发公屏评论（难，无官方 API）**：
- 官方**没有**发直播评论的 API。TikTok Shop Open API 的直播能力仅限 GMV/观看等分析数据（Growi 等都是包这层）。
- 唯一途径 = 浏览器自动化：LIVE Manager（Seller Center 网页中控，有评论面板）或直播页聊天框，模拟输入+点击发送（即捧哏的 `message_sender.py` 同款逻辑）。**可行但灰色**。
- 官方允许的自动回复只有 **DM**：TikTok Shop Customer Service API（`Send Message` 202309 端点 + webhook）可全自动回买家私信，需卖家授权+审核开通。

**合规红线（原文要点，TikTok Shop 政策中心 2025-09 版）**：
- "Artificial Engagement"：禁止"用软件人为增加订单/浏览/点赞/评论/关注"，禁止"修改代码人为提升互动指标"。
- "Spam"：禁止"过度重复的评论/消息"。
- 处罚：违规积分制，累犯加重，可封号。
- **解读**：AI 替主播回答买家提问本身不等于虚假互动（回答是真实的、有价值的），但"机器人自动批量发评论"的模式会被平台风控盯上。这就是 ZIG/Streamsync 都只做只读的原因。捧哏若上 TikTok，自动发送必须做成**限频 + FAQ 白名单 + 可人工审核**，且默认建议模式。

### 1.5 难点与坑清单

1. **账号安全是第一坑**：卖家主账号（挂着店铺）被封 = 生计问题。任何自动化都要按"最坏情况被封号"设计，宁可通过建议模式让人类点最后一下。
2. **TikTok 网页反自动化较强**：登录态网页有设备指纹/验证码风控。Playwright 默认指纹易识别 → 应复用用户真实 Chrome 配置（捧哏"手动登录一次"的模式对了），避免 headless。
3. **DOM 改版频率高于小红书**：TikTok 前端混淆 class 名经常变 → 选择器外置（已做）+ 运行时自检告警（已有 `is_active`/重注入机制，可复用）。
4. **评论量大几个数量级**：美区热门直播每分钟几十上百条评论 → 必须加**问题聚类**（同题只答一次）和优先级（购买意向 > 闲聊），否则 AI 成本爆炸且刷屏。
5. **多语言**：观众用英语/西语/印尼语/泰语提问，AI 需检测语言并用同语言回复（ZIG 把 100+ 语言当核心卖点）。跨中国卖家常用"中文知识库→英文回复"，要处理好。
6. **电商话术合规**：不能虚假承诺（疗效/收益/绝对化用语）、不能报错价格库存 → AI prompt 需注入商品事实表 + 禁语清单，回复限缩在知识库范围内。
7. **第三方签名服务断供风险**：若走 TikTokLive 路线，Euler Stream 挂了/收费变化直接影响产品 → 浏览器方案做保底双通道。
8. **长直播稳定性**：8 小时+马拉松直播，内存泄漏/断线重连要专门测（现有 `_monitor_and_reinject` 是好底子）。
9. **无人直播红线别碰**：TikTok 明令禁止录播/无人直播（"Repetitive and Non-Engaging Content"），营销时注意话术，捧哏是"辅助真人主播"，不是"代播"。

---

## 二、实现方案：捧哏怎么适配

### 2.1 现有架构与复用度

```
现状（小红书）：
  BrowserManager(Playwright+Chromium)
    → CommentListener(MutationObserver注入, expose_function桥)
    → CommentProcessor(去重/主播过滤/5条上下文)
    → ReplyGenerator(OpenAI兼容API: 智谱/SiliconFlow)
    → MessageSender(fill输入框+点发送+验证)
  特色：选择器全外置config / [status][prompt][reset]热指令 / 限频5条每分
```

**复用度估计 70%**：调度循环、热指令、去重过滤、AI 生成、限频、日志、重注入监控全部直接复用。需要新写的是"平台抽象层"和 TikTok 的选择器/策略。

### 2.2 目标架构改动

```
                    ┌─ PlatformAdapter (新接口)
                    │    ├─ xiaohongshu.py  (现有逻辑平移)
                    │    └─ tiktok.py       (选择器+策略差异化)
                    │
main.py ────────────┤
                    │
ReplyGenerator ─────┼─ 增加：语言检测 / 电商prompt模板 / 知识库注入 / 问题聚类
MessageSender ──────┼─ 增加：send_mode: auto | suggest(自动填入不点发送)
CommentProcessor ───┘   增加：评论聚合窗口（同类问题合并）
[Phase 2] WebcastListener（TikTokLive websocket 双通道）
[Phase 3] ShopAPIClient（商品目录 / Customer Service DM 自动回复）
```

### 2.3 分阶段落地

**MVP（约 3–5 人天）— 验证需求，纯浏览器方案**

1. `config.yaml` 加 `platform: xiaohongshu | tiktok`；selectors 拆成 `config/selectors/{platform}.yaml`（现有机制不动，只是按平台选文件）。
2. `comment_listener.py` 目标页面换成 TikTok 两选一：
   - **Seller Center LIVE Manager**（`seller-*.tiktok.com` 网页中控台，最像小红书控制台，有评论区+输入框）；
   - 或 `tiktok.com/@handle/live` 直播页聊天框。
   MutationObserver 注入逻辑原样可用。⚠️ 两者的真实 DOM 都需要开一次直播实测抓取（小红书的选择器就是这么来的）。
3. `message_sender.py` 加 `send_mode: suggest`：AI 生成后**自动填入输入框但停在那里**，主播瞄一眼点发送（或回车）。这一步是合规与账号安全的保险丝，也是和竞品"只提示不代填"的差异化（我们连填都帮你填好）。`auto` 模式保留但默认关，且加 FAQ 白名单开关。
4. `reply_generator.py` 换电商 prompt 模板：角色=直播带货助播；输入=商品事实表（config 里手填 SKU/价格/尺码/物流，即 `[status]` 机制的扩展）+ 最近评论；要求=检测观众语言并用同语言回答、只依据事实表、禁语约束、超过知识库范围就引导"私信客服"。
5. `comment_processor.py` 加简单聚合：30 秒窗口内相似问题（关键词/编辑距离）合并只答一次。
6. 热指令 `[status] 正在讲2号链接` / `[prompt]` / `[reset]` 原样保留——主播手机上打字即可用，零成本迁移。

**Phase 2（1–2 周）— 稳定性与产品化**
- 接入 `TikTokLive`（Python 库）做 websocket 只读通道：不占账号登录态、拿到礼物/进场/点赞事件，浏览器通道做保底；Euler Stream API key 进配置。
- TTS 播报建议（复用系统 TTS 或接 minimax/azure），对齐 TikTok 生态习惯。
- 问题聚类升级为 embedding 相似度；购买意向信号面板（"4 个人在问能不能发英国"）。
- 长直播压测：8h+ 内存/重连/改版自愈。

**Phase 3（视验证结果）— 官方化与商业化**
- TikTok Shop Partner API：OAuth 后自动拉商品目录（不用手填 SKU）、直播后 GMV 复盘。
- Customer Service API（DM 自动回复）：完全合规的自动回复场景，和直播公屏方案组成"公屏引导+私信成交"闭环。
- 多直播间管理（代运营版），对标 Opsique/Streamsync Agency。
- 目标客户切**中文跨境卖家**（现有竞品全是英文产品，这是捧哏的天然差异化）。

### 2.4 定位建议（重要）

- **主打的不是"自动回复"，而是"AI 助播"**：建议模式 + 填好待发 + 购买意向提醒 + TTS。自动发送作为高级选项存在，不做营销卖点。
- **不要用小号冒充观众刷互动**（"捧哏"字面意思在 TikTok 语境下有虚假互动风险），AI 只以主播身份应答买家的真实提问。
- 报价可对齐 ZIG/Streamsync（$20–89/月），但用中文服务+本地支付切跨境卖家群。

---

## 三、补充调研（2026-08 第二轮）：竞品深挖与社区信号

### 3.1 对首轮结论的修正

首轮报告称"头部竞品全部刻意不做自动发评论"——**不够准确**，修正为：
- **轻量卖家工具（ZIG、Streamsync）确实不做**：ZIG 只读公屏给提示；Streamsync 纯官方 API（技术上也拿不到聊天流）。
- **但全自动路线有人在尝试**：
  - **Opsique**（团队直播中控平台，客户跑 100+ 场/周）明确宣称 "AI Chat Moderation — Automatically respond to sizing questions, pricing inquiries, shipping timelines, and product availability, in real time"，卖点是砍 Moderator 人力成本（1 人管 3 间房，$18/hr 模特率测算 ROI）。demo 制，无公开定价，成熟度存疑。
  - **BuzzChat**（开源 Chrome 扩展，github.com/JakeLiuMe/BuzzChat）：真的在直播公屏自动回复（"Is the Jordan 4 still available?" → 自动答价格+库存）、自动欢迎、定时发促销口播（每 5 分钟刷 "LIVE10"——典型垃圾信息模式，风控高危）。Manifest V3 扩展 + DOM selectors + Claude Haiku BYOK，免费/$4.99/$12.99/$29.99。**尚未上 Chrome 商店（waitlist），提交记录里的用户评价疑似虚构，是 AI 辅助生成的独立项目，未经验证**——但它证明了全自动路线技术上可行。
- 所以准确的市场表述是：**自动化档位两极分化**——要么只提醒（ZIG），要么全自动（Opsique/BuzzChat），"AI 填好、人确认"的中间档无人占据。

### 3.2 竞品补充细节

| 竞品 | 形态/成熟度 | 关键新信息 |
|---|---|---|
| ZIG | **Chrome 扩展 v0.1.0**（2026-04 更新），独立开发者（美国 Plano TX 个人），商店几乎无评论 | 新功能：Seller Mic（听主播说过什么，已答过的不再提醒）、30 秒聊天摘要、赛后报告含 response rate；**没有商品目录集成**（检测到 "how much?" 也答不了价格）；隐私页明确"聊天会发送到我们的 AI 分析" |
| Streamsync | 官网完整但**社区零足迹**：Product Hunt 上同名产品是不相关的 Python UI 框架，无任何用户讨论 | 判定：非常早期/可能 pre-launch；其 "live talking points" 依赖官方讲品 webhook 而非读聊天 → **自由聊天里的长尾问题（尺码、比价、奇葩提问）它覆盖不了**，这是结构性盲区 |
| TikFinity | 社区口碑标杆：App Store 4.7（1.8K 评）、GP 4.6（8.4K 评），社区 newsletter 称其为"TikTok LIVE 唯一全功能 alerts 平台" | 移动端口碑差：崩溃、功能比桌面缩水（聚合评分 2.7）；只做娱乐互动不做卖货问答——**留下的位置正是 penggen 的**；验证了 freemium+消息条数上限模式和应用商店分发在本品类可行 |
| BuzzChat | 开源扩展，8 平台主张，CWS 未上架，营销文案齐备（PH/Reddit/YouTube 脚本都写好） | 全自动+超低价（$4.99 起）搅局者姿态；README 自称"竞品都收 $50-150/月" |

### 3.3 社区信号（痛点侧证据）

- 公屏速度："chat flying by at 100 messages a minute"、错过 SOLD/提问是普遍抱怨（ZIG/Mynde AI 营销文案引用的卖家语言；r/TikTokshop 有"没有内部主播怎么做直播"的代运营需求讨论）。
- **回复率=流量杠杆**：多个行业博客（MomentIQ、Syntopia）称"评论回复速度与一致性是 TikTok 直播算法衡量的最重要互动指标"——⚠️ 均为营销博客，可信度打折，但方向与国内抖音直播"互动率换流量"的共识一致。
- 未管理的评论直接伤转化：67% 用户称商品评论影响购买决策；未管理店铺退货率高 35%（FeedGuardians，二手数据慎用）。
- **卖家对自动化又爱又怕**：Business Insider 报道 TikTok 平台 AI 大量误判违规（卖家用钓鱼类目被反复下架），卖家对"AI 替账号做动作"的警惕性很高。
- 独立开发者正围猎这个空间：r/Startup_Ideas 有人做"评论关键词→DM 发购买链接"（Linkup），与 BuzzChat 同期出现。
- 中文/SEA 卖家视角：Tokoflow（SEA 卖家工具博客）描述中等卖家 2 小时直播要同时处理公屏+DM+"再展示一遍"请求，评论划走即不可回溯——无任何竞品提供中文界面/中文知识库→外语回复。

### 3.4 对捧哏策略的影响（在 §2.4 基础上追加）

1. **最大短板是分发形态，不是功能**：ZIG/BuzzChat 都选 Chrome 扩展（零安装门槛、天然能读直播页）；penggen 目前是本地 Python 项目（uv+Playwright+配置文件），普通卖家装不了。MVP 验证后应尽快包装成 Chrome 扩展或 Tauri/Electron 应用，这一条优先级高于多数新功能。
2. **信任叙事是可打的差异化**：BYOK（用户自己的 AI key）+ 本地处理 + 回复留审计日志 + "人点最后一下"——正好回应社区对"聊天上传到厂商 AI"和"平台 AI 误判"的双重焦虑。
3. **把 response rate 做成核心指标**：实时显示本场回复率/漏答数/答后 GMV 变化，让价值可量化——没有竞品这么做（ZIG 只有赛后）。
4. **中文跨境卖家是获客侧差异化**（详见 §1.3 F），竞品全英文界面+Stripe 收款。

## 四、补充调研（第三轮）：用户原声、热门工具生态与移动端实现

### 4.1 用户反馈：按证据强度分级（修正此前"按我认为的价值排序"）

**A 级：有真实用户原声支撑**

| # | 需求/痛点 | 用户原声（来源） |
|---|---|---|
| A1 | 公屏太快，看不过来 | "It helps me focus on the game, not the chat."（TikFinity 商店好评，厂商页展示、疑似真实）；r/smallstreamers："After 2 hours on TikTok Live, you feel like you ran a 10k"（直播耗竭讨论） |
| A2 | 漏答问题直接丢单 | 折叠收纳箱案例：视频爆了几十万播放，"how much?" "do you ship to Malaysia?" 在评论区挂了两天没人答；DM "I want 3, any discount?" 周六发周一才回且已读（SocialEcho 博客案例，细节具体） |
| A3 | TTS 念弹幕是刚需 | "The read-aloud function reads everything properly… 如果能增加朗读次数上限就好了"、"One of the best chat readers on the market"（TikFinity 真实评论；免费额度限制朗读次数是它的核心收费点，用户主动要求多付钱换更多朗读） |
| A4 | 工具可靠性是生死线 | "2026-05-02 这个 app 停止服务了。我们是按这个 app 排直播计划的，年费都交了，赶紧恢复吧"（TikFinity 真实差评）——用户把生意建立在工具上 |
| A5 | 移动端质量普遍差 | "让手机发烫、吃内存"、"一半以上礼物音效不生效"、"停止工作"（TikFinity 移动端差评集中区：190 条抽样里 1 星 70 条） |
| A6 | 对厂商不信任 | "It forces annual payment"、"Android 端收费更贵"、"所有好评都是 bots"（TikFinity 差评）；ZIG 隐私页承认聊天上传其 AI；BuzzChat README 评价疑似编造 |

**B 级：市场行为/平台机制证据（无单条用户原声，但可观测）**

- 直播间标配"助理主播/场控"岗位：Syntopia 直播间搭建指南明确定义 Assistant Host（盯评论、筛问题、喂给主播）和 Moderator 两个角色；Opsique 按 $18/hr 场控人力算 ROI——**这个需求现在是真人在付费干**。
- 平台自己在训练卖家自动化：Seller Center 内置 FAQ 卡片、关键词辅助回复、Chatbot，并有官方"24h response rate"考核指标。
- 行业博客（MomentIQ 等）在教卖家配置"关键词触发自动回复"，并强调泛泛的"感谢观看"式自动回复无价值。

**C 级：我的结构性推断（无用户原声，靠产品逻辑，需访谈验证）**

- 商品知识接不进实时回答（检测到问题≠能回答）；回复率没有产品化成实时指标；中文知识库→外语回复空缺；DM 售后追单闭环。
- ⚠️ 诚实说明：此前报告按"我认为的价值"排序混入了 C 级推断；正确做法是 A 级做 MVP 优先级，C 级先拿 5-10 个种子用户访谈验证再排期。

### 4.2 热门工具生态（回应"TikFinity 挺热门"）

TikFinity 确实是品类头部：App Store 4.7（1.8K 评分）+ Google Play 4.6（8.4K 评分），社区 newsletter 称其为"TikTok LIVE 唯一全功能 alerts 平台"。且已形成竞争生态：**BetterTok**（$9.99/月，200+ overlay 主题，直接做"TikFinity alternative" SEO 页）、**TIKTORY**、**TikOps** 等多家都在抢它的位置。

按层看整个生态的使用量级：

| 层 | 玩家 | 热度 |
|---|---|---|
| 官方开播工具 | LIVE Studio / LIVE Companion / LIVE Manager | 装机量最大 |
| 娱乐互动层（TikFinity 品类） | TikFinity、BetterTok、TikOps、TIKTORY | **当前第三方工具里最热的一层**，但全是为礼物/娱乐主播设计，无卖货问答 |
| 直播基础设施 | Social Stream Ninja（开源，聚合 100+ 平台聊天进 OBS，支持 TikTok 读且有回复通道）、tiktok-live-connector / TikTokLive 开发者库、Euler Stream 签名服务 | 开发者生态的事实标准，SSN 文档甚至教用户"不行就用 TikFinity OBS Dock 兜底" |
| 数据分析层 | FastMoss、Kalodata、EchoTik 等 | 中国跨境卖家侧渗透最高的品类（卖货的人先买数据） |
| **卖货问答/助播层** | ZIG（v0.1.0）、Streamsync（零足迹）、BuzzChat（未上架）、Opsique（demo 制） | **全部极早期，没有 TikFinity 量级的玩家** |

解读：生态里"热"的工具全在娱乐层和数据层；**卖货问答层还没有长出头部**。两种可能：需求没到量级（风险），或没人做对（机会）。TikFinity 的评分量证明"主播愿意为直播辅助工具付费下载"这件事成立——但 entertainment ≠ selling，不能直接外推。

### 4.3 iOS（手机）开播时捧哏怎么同时用

**标准架构 = 双设备，捧哏不装在手机上：**

```
iPhone（TikTok App 开播：摄像头+麦克风+推流）
        │  视频流
        ▼
   TikTok 云（直播间）──公屏评论实时分发给所有观看端──┐
        ▲                                            │ 几秒延迟
  电脑浏览器（登录同一主播账号）                        │
    ├─ 打开自己直播间页（观众视角）或 LIVE Manager（中控台）│
    └─ 捧哏住在这里：MutationObserver 读公屏 → AI → 填输入框/发送
```

- **读**：直播间评论由 TikTok 服务器分发给所有观看端，电脑浏览器看到的公屏和手机上看到的是同一份（各有几秒延迟）。这不是黑科技，ZIG 官方 FAQ 教的就是这个姿势："Stream from your phone and open your own live stream in your browser on your laptop." 双设备本来就是 TikTok LIVE 的成熟玩法（LIVE Manager 就是为手机开播+电脑中控设计的）。
- **发**：捧哏在电脑浏览器里以主播（或场控）账号填写发送，观众看来就是主播打的字，手机端同样可见。
- **延迟账**：TikTok Live 链路本身延迟偏高（r/TikTokLive 常见抱怨"比 Twitch 慢 15-20 秒"，官方为移动弱网牺牲延迟换流畅）。观众提问→两端可见约需数秒，AI 生成 1-3 秒，答案上公屏总延迟约 5-15 秒。FAQ 型回答无所谓；快节奏甩货有感知——"问题聚合等 20-30 秒再答"恰好把这个延迟变成了功能。
- **只有 iPhone 没电脑怎么办**（真实存在的移动端-only 人群）：iOS 不允许第三方做 UI 自动化，捧哏没法跑在手机里。现实选项：① 任何便宜电脑/Chromebook 当"副屏机"（多数卖货主播本就配了）；② 云端版捧哏（服务器读 websocket+云端浏览器发送，手机网页点确认）——技术上可行，但要解决云 IP 风控，属于后期路线。这同时是产品机会：移动-only 卖家是现有竞品都没伺候好的人群。

## 五、补充（第四轮）：需求方原声（用户本人）与产品方向收敛

### 5.1 用户本人（捧哏作者，小红书个人主播）的真实痛点

> 以下来自与作者的访谈式对话，是最可信的一手需求来源：

1. **念弹幕/漏弹幕**：公屏刷太快、看不到漏掉，对此"挺有感觉"——与 TikFinity 用户付费点（朗读次数上限）交叉验证。
2. **Apple 生态无客户端**：小红书无 Mac 客户端，OBS 连麦不可用，弹幕相关操作只能在电脑上做（即现有捧哏的使用姿势）。
3. **开播流程繁琐**：每次要开 OBS、填推流码、开音乐……希望"双击就能开播"，AI 把这套仪式自动化。
4. **老观众无处维护**：常来看直播的人，没有一个地方记录是谁、看了多少、问了什么。
5. **观众数据太粗**：官方报告只有场次 aggregate（多少人看），想知道：多少人持续在看？粉丝还是路人？提问动机？转化者画像？
6. **OBS overlay 想象**：把高频问题固定展示在直播画面上（OBS 浏览器源），以及更多外观设计。
7. **对 TikTok 的判断**：不了解、不同市场不同、不应该一开始找一个放之四海皆准的 TikTok 应用，应该先找具体痛点。

### 5.2 使用证据重排（回应"别人做得挺好了"）

| 工具 | 真实使用证据 | 结论 |
|---|---|---|
| TikFinity | 双端 1万+ 评分，可查 | 真实头部 |
| BetterTok | 自称 10,000+ creators（营销口径，无第三方验证） | 中等可信，至少是活跃生意 |
| Social Stream Ninja | 开源、v3.50、2026-08 仍在更新，社区在 Discord | 活跃的基础设施，用户数未知但被广泛引用 |
| ZIG | v0.1.0，商店几乎无评论 | 极早期 |
| Streamsync / BuzzChat / Opsique | 无任何公开使用证据（BuzzChat 未上架、评价疑似虚构） | "做得很好的样子"≠有人用 |

判断标准应只有一个：**有没有真实使用证据**（评分量/Discord 活跃/更新频率），而不是产品页完成度——AI 时代 landing page 的"合理感"是通胀的。

另一个结构性信号：SSN 免费开源且支持回复通道 → **"读公屏"这层已经 commoditized**。新产品的价值必须长在它之上（理解、决策、工作流），而不是重新发明读。

### 5.3 收敛后的产品方向：不做"ZIG 平替"，做"个人直播工作台"

把 5.1 的痛点映射到捧哏现有架构（均为小工程量）：

| 痛点 | 方向 | 实现路径 | 工作量 |
|---|---|---|---|
| 念弹幕 | TTS 朗读 + 问题聚合后朗读（不逐条） | 评论流已有 + edge-tts/azure TTS + 本地播放/音频路由进 OBS | 1-2 天 |
| OBS 热门问题 overlay | 本地 web server 渲染一页聚合结果，OBS 加浏览器源 | 复用聚合逻辑 + 一个 HTML 页；"OBS overlay"本质就是 OBS 内嵌网页 | 2-3 天 |
| 老观众小本本 | 跨场观众档案：出现场次、累计发言、常问话题、首次/最近出现，开播时提醒"第 N 次来了" | 每场评论已拿 username，SQLite 入库跨场聚合。⚠️ 诚实边界：公屏可见的只有昵称/评论/进场提示，粉丝与否、观看时长官方不暴露，只能做代理指标 | 2-3 天 |
| 一键开播 | launcher：拉起 OBS（带场景）+ 打开控制台 + 启动捧哏 + 起音乐；推流码可从控制台页面自动抓 | 脚本 + 已有浏览器会话；不性感但每天省 10 分钟+消除"懒得起播"的心理成本（开播频率本身是平台算法信号） | 0.5-1 天 |
| 观众数据 | 场后报告：留存代理、提问者 Top、老面孔占比 | 同上数据库，出周报 | 1-2 天 |
| TikTok | 缓一缓：先把自己版本做爽，用自己的直播间当实验田，观众/同行当种子用户与调研对象，再选具体市场切入 | — | — |

竞争逻辑：ZIG/Streamsync 做的是"直播中的 AI 应答"（单点、炫）；没人在做"直播这场工作的全部摩擦"（胶水、烦）。烦的活大公司不爱做——个人开发者的缝在这里。且作者本人就是日活用户，dogfooding 提供产品判断和真实内容素材。

## 六、补充调研（第五轮，2026-11-26）：技术通道升级与市场修正

> 距第四轮 3 个月。本轮两路核实：① 技术通道（TikTokLive/签名服务/DOM/风控）现状；② 官方 API、政策、竞品、市场的 8-11 月变化。调研方法限制：搜索配额中途耗尽，Reddit 论坛扫描未做成，Seller Center 登录墙后功能细节未直接核验（经搜索引擎索引间接确认），已在对应条目标注。

### 6.1 技术通道：三个实质变化

**① 发评论有了库级 API（本轮最大变化）**

TikTokLive 7.0（2026-08-18 发布，9-10 修复至 7.0.1）新增原生 `client.send_room_chat()`：库内直接发直播评论，不再必须 Playwright 模拟填框点按钮。条件：主播账号的 `sessionid` + `tt-target-idc` 两个 cookie；发送链路经 Euler 的 chat endpoint，需购 "Premium Webcast Routes" 附加包（$50/月）。读公开直播仍免登录。

→ 对捧哏的意义：发送从"DOM 模拟点击"变成"官方网页同款接口的库封装"。仍是未公开接口，风控定性不变，但稳定性高于模拟点击，失败模式可捕获。

**② 读公屏的 DOM 选择器有现成清单（可直接抄）**

social_stream 的 `sources/tiktok.js`（4541 行，2026-11 仍在更新）是当前最完整的公开 TikTok DOM 选择器来源：

| 元素 | 选择器 |
|---|---|
| 聊天容器 | `[data-e2e="live-chat-container"]`、`[data-e2e="chat-room"]` |
| 聊天项 | `[data-e2e="chat-message"]` |
| 用户名 | `[data-e2e="message-owner-name"]` |
| 正文 | `[class*='-DivComment']` 等多套回退 |
| 输入框 | `[data-e2e="live-chat-input-container"]` |
| 礼物 | `[class*='DivTopGiverContainer']`、`[class*='SpanGiftCount']` |

2026 年 TikTok 聊天列表迁移过一次组件库（出现 `live-shared-ui-*` 新类名），`data-e2e` 锚点未变。social_stream 的做法是多套回退选择器 + 每分钟健康检查重连，与捧哏已有的"选择器外置 + `is_active` 重注入"机制同构，可直接落配置。

→ **修正第三轮一处错误**：BuzzChat 仓库里没有 TikTok 抓取代码（平台列表只有 Whatnot/YouTube/eBay/Twitch/Kick；仓库 2026-09-29 归档，Chrome 商店从未上架）。第三轮引用的 BuzzChat TikTok 自动回复案例不成立，不可作为 TikTok DOM 参考。

**③ Euler Stream 单点断供真实发生（双通道从可选变必需）**

2026-09-09 起 Sign API 全量返回 ws-fallback 桩地址、所有 WebSocket 连接失败，9-10 修复（TikTokLive issue #377/#378）。8 月报告列的"第三方签名服务断供风险"从假设变成发生过一次的事实——读通道必须有 DOM 备份，不能单挂 WebSocket。

Euler 现行价格（eulerstream.com/pricing，2026-11 查）：免费档 1500 请求/天、100 直播间/天、25 并发 WebSocket、10 次 CAPTCHA 协助/天；付费 $50/月（1 万请求/天）至 $250/月（20 万/天）；发评论的 Premium Webcast Routes 另加 $50/月。单直播间常态连接的请求粒度需实测，免费档是否够用不能只按评论条数折算。

### 6.2 政策精确化：「自动回复」三个字要拆开说

8 月报告说"自动发送属于灰色地带"。11 月的执法证据支持更精确的分层：

| 行为 | 定性 | 依据 |
|---|---|---|
| AI 生成、以主播身份发**文字**评论回问答 | 未见禁止条款；未查到封店案例 | 2026 下半年执法集中在下两行 |
| **AI 语音**讲解（合成语音/预录音频占屏 >50%） | 明令禁止 | 美区 2026-05-23 新规，06-22 生效 |
| **无人直播/录播** | 明令禁止，8 月起执法收紧 | 9 月三级风险模型：Tier 2 违规 90 天内 3 次升级审查可永久封店 |
| Beauty/Health 短视频 AI 展示产品效果 | 2026-10-19 起禁止 | 平台新规 |

新变量：**TikTok 官方在美区内测 AI 直播**（2026-11 报道，邀请制），含"AI 自动抓取商品信息实时回复评论区提问"模式，准入：美妆时尚类目 + 商家等级 T4+ + 稳定真人直播团队；AI 无人直播模式要求 T3+、近 90 天开播、累计 GMV 超 $500。解读：官方把"AI 回公屏问题"当正当功能在做（方向被平台背书），但门槛把中小卖家挡在外面——第三方工具的目标人群不变。

### 6.3 市场修正与竞品变化

- **直播占美区 GMV 比重下滑**：14%（2025）→ 8.2%（2026 H1），货架占 51.4%。大盘仍高增：Momentum Works 预测 2026 全年 $112B-124B，美国 $20B+，但增量主要在货架与拍卖直播。→ 产品叙事应绑定"拍卖直播 + 高互动场次"，不能讲"直播大盘涨所以工具涨"。
- **竞品格局 3 个月后更空**：BuzzChat 归档（0 star）；ZIG 更新止于 2026-05-12，定价 Free/$20/$50 不变；Opsique 官网公开但订阅未开卖（"No plans available right now"）；Streamsync 已上线收费（$39/$89/$249）但仍无用户证据。8 月"卖货问答层没有头部"的判断仍成立，窗口在扩大。
- **拍卖直播是新场景**：ZIG、TikOps 已跟进拍卖 overlay。拍卖节奏快、问题密度高（出价/成色/尺码），AI 助播匹配度比泛直播高。
- **相邻赛道有动静但不同形态**：Veonib AI 数字人（宣称 LLM 回复评论 <2s）、全能播、群控脚本——都偏代播/数字人，不是"辅助真人主播"。捧哏定位未被人占。

### 6.4 基于当前代码的适配路线（2026-11 更新）

8 月 §2.3 MVP 方案对照当前代码进度（browser 三模式、store/sqlite、pytest 已落地；workbench 的 aggregator/overlay/tts/driver 尚未落地）：

**第一批：浏览器方案直改（约 2-3 人天，不动架构）**

1. `config.yaml` 加 `platform: xiaohongshu | tiktok`；TikTok 选择器直接抄 §6.1② 清单（`data-e2e` 锚点优先，`live-shared-ui-*` 类名做回退）；`browser.login_prompt` 已留覆盖口，配 TikTok 文案即可。
2. `main.py` 的 `"room_id="` 离开直播间判断改成配置驱动（如 `live.leave_check_keyword`），一处小改。
3. `reply_generator.py` prompt 平台化：去掉写死的"小红书直播间"，改从配置读；回复字数上限从硬编码 30 字改配置（英文回复 30 tokens 不够，`max_tokens` 相应上调）；两条中文降级回复按平台配置。
4. 目标页面二选一：`tiktok.com/@handle/live`（观众视角，通用）或 Seller Center LIVE Manager（`seller-us.tiktok.com/live`，仅 Shop 卖家，有场控发评权限）。
5. 必做：开一次真实 TikTok 直播抓 DOM 验证选择器（小红书选择器当年也是实测来的；social_stream 的清单是 2026-11 活代码，可信度高但 TikTok DOM 会变）。

**第二批：TikTokLive 双通道（约 1-2 周）**

- 读：TikTokLive WebSocket 为主通道（免登录、结构化事件 chat/gift/like/进场、不吃账号登录态风控），现有浏览器 MutationObserver 降级为备份通道（9-09 断供的教训）。
- 发：`send_room_chat()`（Euler 附加包 $50/月）与浏览器填框两条路都保留、配置切换；默认仍是 suggest 模式（AI 填好、人点发送）。
- 落点：workbench 计划预留的 `CommentDriver` Protocol——TikTokLive 读通道实现为第三驱动，浏览器驱动保留。

**不做的（维持 8 月判断，政策证据反而更硬了）**

- 不碰 AI 语音直播、无人直播（执法红区，且偏离"辅助真人主播"定位）。
- 不做小号刷互动。

### 6.5 第五轮结论

1. 8 月核心判断全部经受住 3 个月检验：需求真实、读易发难、建议模式是正确形态、中文跨境卖家是差异位。
2. 三个变化全部对捧哏有利：发送有了库级 API、选择器有现成清单、竞品更空、官方 AI 直播内测背书了方向。
3. 新增两个必答项：直播 GMV 占比下滑 → 叙事绑定拍卖/高互动场景；Euler 断供 → 双通道是必需不是可选。
4. MVP 成本比 8 月估计更低（选择器不用从零摸），浏览器版 2-3 人天；建议 workbench 计划收尾后启动，避免两条改造线打架。



### 6.6 同日补扫（2026-11-26 下午）：Reddit 卖家信号与官方文档一手核实

> 第五轮正文有两处标注"未核验/单源"：① partner.tiktokshop.com 8-11 月 release notes；② Reddit 社区信号。当日内置搜索/抓取工具配额耗尽（2026-11-27 09:29 重置），本轮全部经免费公开通道补扫完成。方法与限制如下，结论按证据强度标注。

**方法**：
- Reddit：Arctic Shift 公开镜像 API（arctic-shift.photon-reddit.com）按时间游标翻页拉取 r/TikTokshop 2026-08-01 → 11-26 全部帖子共 2,333 条，本地正则过滤（AI/自动化/拍卖/封号/竞品名等）得相关帖 189 条，人工复核高热帖。
- 官方文档：从 partner.tiktokshop.com 文档前端 bundle 提取内容 API（`/api/v1/document/tree`），取得全站 265 个文档节点的真实 `update_time`，筛选 8 月后更新项。
- 库版本：PyPI JSON API（pypi.org/pypi/TikTokLive/json）。
- 存档检索：Wayback Machine CDX API（newsroom.tiktok.com、seller-us.tiktok.com、partner.tiktokshop.com 8-11 月快照枚举）。
- **覆盖限制**：Arctic Shift 对 r/TikTokLive（收录止于 2021-06）与 r/Tiktokhelp（止于 2025-09）滞后，主播侧/用户侧社区信号本轮缺失，仅有卖侧。Exa 等付费搜索未配置 key，未使用。

**发现 1：官方 API 8-11 月直播相关零更新（一手数据，强证据）**
文档树 265 节点中 50 个在窗口内更新，全部是物流（Ship Package 系列）、促销（Promotion 系列）、商品类目（Get Categories 等）端点；LIVE 相关、Customer Service 相关无一变动。不止"没有新的读评论 API"，连既有端点都没动。第五轮 §6.2 的"Customer Service API 仍是 202309 版"由间接核实升级为一手核实。

**发现 2：拍卖直播是 r/TikTokshop 的绝对主线（社区一手信号，强证据）**
189 帖中拍卖相关占比最高，四个子主题反复出现：
- **拍卖权限说丢就丢**：违规即移除拍卖功能且恢复极难（11-16 "Live Auction feature gone"、11-11 "Live Auction Removed"、09-01 "Suspension of temporary auction"、11-01 新账号被禁拍卖）；
- **Whatnot 卖家迁移入场**（09-21 "successful seller on whatnot trying to leave to come here"、11-12），新人"注册就为拍卖功能"（10-21）；
- **10 月起多个拍卖主播报告流量/销量大幅下滑**（11-14 "huge drop in viewers/sales since around October"、11-12 "ALL TRAFFIC has stopped"）；
- **拍卖履约痛点**：合并订单 20 单/运单上限、运单创建费、发货延期规则（09-27、10-29、11-10）。
→ 强化 §6.3"绑定拍卖直播"的判断，且价值点更聚焦：拍卖场景公屏信息密度最高（出价确认、成色提问、拼单），正是 AI 助播的目标场景。

**发现 3：误判封号是卖家的第一恐惧（建议模式从"合规选择"升级为"市场准入条件"）**
高频误判封店/封权限帖贯穿全窗口：counterfeit 误判（08-02、10-12）、"Risky Behavior" 误判（09-21）、0 销量新店被封（11-18、11-02）、关联封号（08-11、10-17）、申诉自动驳回成常态。10-03 有帖称平台开始给流失卖家发挽留邮件（"realized they're losing sellers?"）。
→ 卖家主账号被封 = 生计问题，且他们普遍经历或目睹过误判。任何挂账号的自动化行为在目标客群眼里默认是风险源。建议模式（AI 填好、人点发送）不再是可选项——没有这个设计，产品进不了这个市场。§2.3/§6.4 的 send_mode 默认值维持 suggest，营销文案应把"不替账号做动作"放在功能清单第一条。

**发现 4：平台自带 AI 支持体验差（双刃证据，中等强度）**
多帖抱怨工单无人回、客户经理失联、AI 客服循环答非所问（10-13 等）。一方面，卖家对"AI 替账号做事"警惕更高；另一方面，平台短期内不会把"直播公屏 AI 问答"做好，第三方窗口仍在。

**发现 5：卖货问答工具在卖家社区零渗透（空白再证实）**
189 帖相关样本中，无一条讨论 ZIG/Streamsync/TikFinity 或任何直播问答工具的使用体验，也无第三方自动化工具被封号的执法案例帖（与 §6.2"未见文字自动回复执法案例"互证）。竞品格局结论不变：没有头部，暂无反例。

**发现 6：勘误与置信度更新**
- **PyPI 一手核实**：TikTokLive 7.0.0 上架 2026-08-18、7.0.1 上架 2026-09-10，依赖含 `EulerApiSdk==0.1.0`——§6.1① 全部数字确认。
- **Newsroom 无 AI 直播公告**：Wayback CDX 枚举 newsroom.tiktok.com 8-11 月快照，无相关发布；命中的 "Enhancing the LIVE community experience" 为 2022 年旧文重归档。§6.2 的"官方 AI 直播内测"仍为单一中文转述信源（锦品出海/搜狐），**置信度下调标注：单源待证**。
- **Seller Center LIVE Manager**：Wayback 中 seller-us.tiktok.com 8-11 月快照全部是登录重定向页，控制台功能细节外部通道到头，维持"首次登录实测"安排（与选择器实测同一动作完成）。

## 附：主要信息来源

- 市场：Momentum Works《TikTok Shop US 2025》及 2025 全年报告（thelowdown.momentum.asia / momentum.asia）；Technode Global；ContentGrip
- 竞品：getzig.live（含 FAQ/定价）、streamsync.dev（含功能/定价）、opsique.com、soldlive.ai、tikfinity.zerody.one、dyhelp.com（多元AI直播助手）
- 技术：github.com/isaackogan/TikTokLive + eulerstream.com/docs（签名服务/限流）；npm tiktok-live-connector；partner.tiktokshop.com（Send Message 202309 / Customer Service API overview / Methods & Endpoints）；TikTok LIVE Studio/LIVE Manager 官方说明（tiktok.com/live/creators、seller-us.tiktok.com/university 7629311634736942）
- 政策：TikTok Shop 政策中心《Artificial Engagement, Spam, and Other Inauthentic Engagement Practices》（seller-ph.tiktok.com/university essay 1489970716739329，2025-09 版）；support.tiktok.com《Moderating on TikTok LIVE》
- 第二轮补充：ZIG Chrome Web Store 页（bgggkeiklnbjnneomihlbkjbjaihcajj）；github.com/JakeLiuMe/BuzzChat（含源码结构）；opsique.com；live-success.beehiiv.com（TikFinity 社区评测）；bemomentiq.com / tokoflow.polsia.app / feedguardians.com（行业博客）；reddit r/TikTokshop、r/Startup_Ideas；businessinsider.com（平台违规误判报道）
- 第三轮补充：TikFinity 移动端真实评论（mwm.ai 聚合 190 条抽样 + App Store/Google Play 页）；socialstream.ninja 文档（TikTok 连接模式/回复支持）；bettertok.app、tiktory.com、tikops.io（TikFinity 替代品对比页）；ttwise.live（TikTok 直播延迟分析）；socialecho.net（折叠收纳箱漏答案例）；syntopia.ai（Assistant Host 角色定义）
- 第五轮补充（2026-11）：PyPI TikTokLive 7.0.1 + github.com/isaackogan/TikTokLive（v7.0 release、issue #377/#378、docs/guides/send-chat.md、docs/configuration/authentication.md）；eulerstream.com/pricing；github.com/steveseguin/social_stream（sources/tiktok.js、docs/agents/08-platform-sources/tiktok.md）；github.com/JakeLiuMe/BuzzChat（2026-09-29 归档，证实无 TikTok 代码）；github.com/zerodytrash/TikTok-Chat-Reader；seller-us.tiktok.com/live（302 验证）；tiktok.com/studio/download；partner.tiktokshop.com（LIVE 分析端点 202508/202510、Customer Service API overview——JS 渲染页经搜索索引间接核实，8-11 月 release notes 全文未验）；getzig.live、streamsync.dev、opsique.com、bettertok.app、tikops.io；thelowdown.momentum.asia（2026-08 H1 报告）、emarketer.com、zhikuai.com；sohu.com 锦品出海（官方 AI 直播内测报道）；kaldon.io、auditsocials.com、pymnts.com、chatarmin.com、aliteq.com（2026 政策时间线）
- 第五轮补扫（2026-11-26 同日，§6.6）：arctic-shift.photon-reddit.com/api（r/TikTokshop 2026-08-01→11-26 全量 2,333 帖）；partner.tiktokshop.com/api/v1/document/tree（文档树 265 节点 update_time，一手核实 API 更新）；pypi.org/pypi/TikTokLive/json（版本时间线一手核实）；web.archive.org/cdx（newsroom.tiktok.com、seller-us.tiktok.com、partner.tiktokshop.com 快照枚举）；扫描脚本与摘要存 /tmp/penggen_reddit/（scan.py、digest.md、posts.jsonl，会话临时目录）
