# TikTok 直播适配 MVP（第一批）设计

> 日期：2026-11-26 ｜ 状态：待评审
> 关联：`docs/tiktok-live-research.md` §6（2026-11 第五轮调研 + 同日补扫）、
> `docs/superpowers/plans/2026-09-04-live-workbench.md`（进行中，TikTok 明确不在其范围）

## 1. 背景与定位

**需求信号（两次独立来源）**：2026-08 观众反馈「TikTok 直播卖货的人需要这个功能」；2026-11 潜在意向客户主动询问能否用在 TikTok。

**定位**：第一用户是作者本人。作者尚无 TikTok 账号——L2 实测是外部依赖项（海外区账号 + 海外网络），就绪前本批交付到「L0 通过 + 待实测」状态。

**对意向客户的交付预期（对齐用）**：本批形态是本地 Python 项目（uv + Playwright），意向客户无法自助安装。能交付的是演示、录屏、远程帮跑。客户自助使用需 Chrome 扩展化，属产品化阶段（见 §13），不在本批。

**结论依据**：调研已确认——市场存在（拍卖直播为 r/TikTokshop 绝对主线）、技术可行（读公屏有成熟通道、建议模式是市场准入形态）、竞品窗口在（卖货问答层无头部）。详见调研 §6.2-§6.6。

## 2. 范围

**In**
- `platform` 配置分支（xiaohongshu | tiktok）
- TikTok 选择器集 + `comment_listener` 注入脚本重写（借鉴 social_stream，见 §6/§7）
- 建议模式发送：AI 填入 contenteditable 输入框即停，人工发送
- store 的 platform 传参接线（数据模型已预建，见 §9）
- 平台化 prompt 模板 / 回复长度 / 降级回复
- L0 单测 + L2 实测 checklist

**Out（各含理由）**
- auto 自动发送——YAGNI；实测通过后按需加（调研：建议模式是市场准入形态，自用亦同）
- TikTokLive websocket 双通道——第二批（§13）
- Seller Center / LIVE Center 页面接入——无 Shop 权限；LIVE Center 在实测时作为候选页面评估
- 语言检测库——prompt 指令「用评论同语言回复」替代
- 话术表实现——独立任务，小红书先行（§10），本批只定义复用边界
- Chrome 扩展化、多语言 UI——产品化阶段

## 3. 架构决策

**方案 A：config 驱动的平台分支**。理由：改动最小、与 workbench 冲突面最小。备选方案 B（提前抽象）已否——两条线并行改主链路，且第二批是否做取决于实测。

**实现形态（2026-11-26 顺序讨论后修订）**：开发顺序定为 workbench 收尾先行，`driver.py`（CommentDriver Protocol）在 workbench 内前置落地。因此**本批的 tiktok 监听/发送实现直接按 CommentDriver 接口编写**（接口现成，无需本批新造抽象）；config 平台分支仍按 §4/§5 承担选择器/prompt/降级回复的差异化。若届时 driver.py 未按序落地，回退为纯 config 分支形态（原方案 A）。

## 4. 配置结构

```yaml
platform: tiktok                # xiaohongshu | tiktok
live:
  url: https://www.tiktok.com/@handle/live
  leave_check_keyword: "/live"  # 替代 main.py 硬编码的 room_id=
reply:
  max_length: 200               # TikTok 建议回复长度上限（英文短句口径）
  fallbacks:                    # 平台化降级回复（AI 超时/异常时）
    - "Thanks for hanging out! The host will reply shortly."
behavior:
  send_mode: suggest            # 本批唯一实现；auto 不实现
```

selectors 整套换 `data-e2e` 锚点为主、`live-shared-ui-*` 类名回退（来源：social_stream `sources/tiktok.js`，2026-11 活代码；实测时重核）。xiaohongshu 平台默认值：`leave_check_keyword: "room_id="`（保持现状行为）、现模板/现降级回复原样迁入配置。

## 5. 代码改动清单

| 文件 | 改动 |
|---|---|
| `config_loader.py` | 加 `platform` 属性；selectors 按平台取值 |
| `main.py` | ① `"room_id="` 判断 → `live.leave_check_keyword`；② store 各调用传 `platform=config.platform`（现为默认值） |
| `reply_generator.py` | prompt 按 platform 分支（xiaohongshu 保留现模板；tiktok 模板：识别评论语言→同语言短回复、只依据 `host.status`、禁语约束）；「30 字」→ `reply.max_length`；`max_tokens` 按平台默认（tiktok 150）；降级回复 → `reply.fallbacks` |
| `message_sender.py` | 建议模式：定位 contenteditable 输入框 → `page.fill` 主路径（Playwright 原生支持）→ 失败回退 focus + `keyboard.type` → 以 `textContent` 验证填入 → **不点发送、不做清空验证**，填入即成功。`send_button` 选择器不再需要。`reply_delay` 在 suggest 下跳过 |
| `comment_listener.py` | 注入脚本按 §6 重写（本批最大单点改动） |
| `config.yaml.example` | 加 tiktok 示例段 |

## 6. 注入脚本规格（坑清单全部折入，来源标注见 §14）

**范围声明：本节仅针对 tiktok 注入脚本。xiaohongshu 注入脚本保持现状不动**（workbench 计划依赖其现有行为），按 platform 分支选择脚本。

1. **观察目标定位**：6 层回退链（`chat-room` 容器+subtree → 首条消息父节点上溯 ≤8 层 → `live-chat-container` → `data-index` 虚拟槽父节点+subtree=off → 精确 class 链 → `[data-index].w-full` 末槽父节点），每层带 subtree 开关
2. **批量保护**：单批 `addedNodes > 295` 整批丢弃（虚拟列表初始化/翻页的历史灌入）
3. **挂载时历史处理**：区分两场景——初次进入聊天面（现存消息全标记跳过 + 预登记去重器）vs 列表重建（历史登记、新消息放行）
4. **消息 ID 提取**：React fiber 沿 `__reactFiber*` 向上 ≤8 层找 `memoizedProps.message.msgId`，作为去重主键；提取失败回退 `user:content` 拼接键。**DOM 复用下禁止用 `data-*` 标记判断新旧**（TikTok 复用元素，`data-index` 是 0-299 回收槽位号不是 ID）
5. **characterData 监听**：subtree 模式开启——消息先占位后填文本（React 异步渲染），只看 childList 会拿到空文本
6. **排除非聊天行**：礼物榜置顶行（`DivTopGiverContainer`）
7. **用户名三级回退**：`textContent` → `title` 属性 → `innerText`
8. **错误即重启**：observer 回调内异常 → 立即 disconnect + 置空，交由健康检查重建

## 7. 自愈与健康检查（升级 `_monitor_and_reinject`）

- **三查**：现有标志位 + `target.isConnected`（防挂死节点）+ 目标一致性（重算目标与所挂是否同一节点，防目标漂移——React 重渲染会替换容器）
- **静默断流**：见过消息后连续 ≥5 分钟无消息 → 强制重启（SSN 用 2 分钟，放宽以避免低流量误重启）
- **诊断分级**（各配明确文案，20 秒启动宽限期内不报警）：
  - captcha iframe 可见（`[id*='captcha'], iframe[src*='captcha|verify'], [data-e2e*='captcha']`）→ ERROR + 暂停
  - 登录墙（登录提示 + 无聊天行 >12 秒）→ ERROR + 提示登录
  - `div[contenteditable][disabled]` → ERROR（聊天被禁/账号受限信号）
- 第一批只检测+日志，不做自动恢复

## 8. 建议模式行为

- 主链路不变：监听 → 去重/过滤 → AI 生成 → **填入即停** → 人工发送
- 限频语义变为「填入频率上限」（防打断主播节奏）
- 热指令 `[status]`/`[prompt]`/`[reset]` 保留；**TikTok 公屏上指令内容观众可见**——文档标注，本地控制留后续

## 9. 数据模型

已就绪：`store.py` 的 `viewers`/`viewer_sessions` 均为 `(platform, user)` 复合主键（架构评审 B1 预建），API 全带 platform 参数。本批仅接线：`main.py` 传 `config.platform`，消除默认值依赖。

## 10. 话术表（后续任务，本批不实现）

双路架构：问题聚类发现高频问题 → 沉淀话术条目（问题→答案对，可手工修订）→ 同类问题优先命中话术、AI 只做兜底。**平台无关资产**：小红书积累的话术 TikTok 直接复用。

落点：小红书场景先行实现（作者有真实开播场景验证交互与内容积累），独立 spec。TikTok 第一批在其就绪前行为 = 全部走 AI 生成，不阻塞、不预留接口。

## 11. 测试与验收

**L0（单测）**
- config 平台分支（selectors/prompt/长度/降级回复按 platform 取值）
- prompt 参数化（tiktok 模板含语言跟随指令、长度约束进 prompt）
- sender 建议模式（fill 后不点击、textContent 验证、回退路径、限频语义）
- 注入脚本 JS：历史跳过、批量保护、msgId 提取（以 JS 单元片段或 fixture DOM 测试）
- 现有测试更新（sender 行为变化）

**L2 实测 checklist**（外部依赖：海外区 TikTok 账号 + 海外网络；就绪后执行）
0. 实测工具：`uat.py calibrate`（选择器/DOM 校准命令，参照 xiaohongshu 版 surface/preflight 模式，随第一批实现）——开播状态下抓真实 DOM、逐个验证 §6 选择器、失效项输出候选结构
1. 实测前重核选择器（TikTok DOM 可能已变，以当日 social_stream tiktok.js 为准；calibrate 是执行手段）
2. 候选页面对比：`tiktok.com/@handle/live` vs `livecenter.tiktok.com/common_live_chat`（官方网页聊天中控），选定后固化 `live.url` 推荐
3. 登录（主播账号或小号——观众视角**必须登录**才能看到聊天）→ 开播 → 接入 → 注入成功
4. 另一设备发测试评论 → 抓到入库
5. AI 建议填入输入框 → 人工发送成功 → 公屏可见
6. 热指令生效
7. 结束后账号功能正常（无风控异常）；查看有无疑似风控日志（captcha/disabled composer）

**通过标准**：3-7 全过 → 启动第二批；任一不过 → 记录回调研文档，重新评估。

## 12. 与 workbench 的协调

**开发顺序（2026-11-26 已定）**：
1. ~~收尾工作区~~（已完成：网关迁移、计划修订、调研文档分别提交）
2. workbench 收尾（`driver.py` 前置于 main.py 接线落地）
3. 本批 TikTok 第一批（按 CommentDriver 接口实现，见 §3）
4. 账号/网络就绪 → L2 实测（与 workbench 的 L3 真场彩排互不依赖，谁先就绪跑谁）

本批不再触碰 `main.py` 主链路的 workbench 接线段；两处小改（URL 判断、store 传参）在 workbench 接线完成后进行，避免同段二次修改。

## 13. 后续阶段

- **第二批**（实测通过后）：TikTokLive websocket 读主通道 + 浏览器读备份；发通道评估 `send_room_chat()`（Euler 附加包 $50/月）vs 维持人工发送；落位 workbench 的 `CommentDriver`
- **产品化**（有意向客户转化信号后）：Chrome 扩展化（分发形态）、话术表+聚类双路回复、多语言 UI、BYOK 信任叙事、中文服务

## 14. 主要借鉴来源

- social_stream `sources/tiktok.js`（4541 行，2026-11 活代码）：§6 全部 8 条、§7 三查/诊断分级/批量保护、composer 定位与清理模式
- social_stream `messageLog` 去重器：LRU + 时间窗双逐出、`contextKey` 原生 ID 覆盖
- 调研 §6.1②（选择器清单）、§6.6（坑 1 登录墙一手证据）
