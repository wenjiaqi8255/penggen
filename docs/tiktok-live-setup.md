# TikTok 直播实测：从零配置指南

> 日期：2026-11-27 ｜ 状态：待执行（操作者侧）
> 关联：`docs/superpowers/specs/2026-11-26-tiktok-mvp-design.md` §11（实测 checklist）、
> `docs/tiktok-live-research.md` §6（调研结论）
> 代码侧已全部就绪（第一批 0c02c44..a9400c7）。本文只覆盖外部条件的搭建和实测流程。

## 0. 现状：缺的是什么

| 项 | 状态 |
|---|---|
| 代码（监听/建议发送/校准工具） | ✅ 已完成并验收 |
| TikTok 账号 | ❌ 无 |
| 海外网络 | ❌ 待确认 |
| 开播权限 | ❌ 无（账号都没有） |

## 1. 海外网络

- 需要一个能稳定访问 `tiktok.com` 的网络出口（非中国大陆 IP）。注册、日常使用、开播、
  本机监听全部走同一出口——**中途换出口/换地区是风控触发项**（调研结论：权限说丢就丢，
  误判封号是卖家第一恐惧）。
- 本机（macOS）跑捧哏，浏览器监听走的也是这个出口。全程不断线。

## 2. 注册账号

- 中国大陆 +86 手机号不能注册 TikTok；用邮箱注册即可（Google 邮箱最顺）。
- 注册后**先正常使用几天**（刷视频、点赞、关注），不要新号当天开播——风控敏感期。
- 年龄要求：**年满 18 岁**才能开播（官方门槛）。

## 3. 开播权限

- 官方门槛：**1,000 粉丝 + 18 岁**（各地有波动，有 200 粉解锁的个案；不要用网上「绕过
  1000 粉」的方法，违规风险直接封号）。
- 养粉没有捷径：固定内容方向发短视频。第一批实测只要求「能开播」，粉丝量本身不影响
  捧哏功能。
- 开播端三选一（实测时确定，推荐顺序）：
  1. **手机 App 直接开播**（保底，人人可用）；电脑浏览器打开直播间网页看公屏——捧哏
     监听的是网页公屏，与开播端无关。
  2. **TikTok LIVE Studio**（PC 官方推流软件，登录后右上角看权限状态，无权限按页面申请）。
  3. Seller Center 中控台——需要 Shop 权限，第一批明确不做（spec §2 Out）。

## 4. 电脑端登录（enrollment）

- **实测结论（2026-11-27）：自动化浏览器里登录两条路都被拦**——Google OAuth 报「此浏览器
  或应用可能不安全」；TikTok 网页自身的扫码/登录流程也会被字节反爬挑战。TikTok 反爬比
  小红书激进得多。**业界标准做法：全程真实 Chrome，自动化只通过调试端口外挂（attach
  模式）**——`navigator.webdriver` 为 false，页面看到的就是普通 Chrome，登录/公屏/注入
  全部正常。
- 该模式项目现成支持（workbench AC1）：`browser.mode: attach` + `uv run launch.py` 用真实
  Chrome 打开独立 profile（`~/.penggen/chrome-profile`，与小红书 cookie 按 domain 共存）。
- **attach 标准流**：
  1. `browser.mode: "attach"`（cdp_port 9222）
  2. `uv run launch.py` → 真实 Chrome 弹出
  3. 在里面登录 TikTok（Google OAuth / 扫码 / 邮箱密码都行，真实 Chrome 无拦截）
  4. **保持这个 Chrome 开着**——calibrate 与 main.py 都通过调试端口连它
  5. calibrate 已支持 attach（f23fbdf）：检测到调试端口即连真实 Chrome 校准，结束不关浏览器
- persistent（自开浏览器）模式对 TikTok 只剩兜底用途：登录会被拦，仅在「已登录 profile +
  页面不触发风控」时碰运气。
- 观众视角**必须登录**才能看到聊天（调研 §6.6 一手证据）——用主播账号或小号，建议主播
  账号（后续提取主播徽标锚点需要）。

## 5. 本地配置清单（`config/config.yaml`，gitignored 本地文件）

```yaml
platform: "tiktok"                      # 平台路由总开关

browser:
  mode: "attach"                        # TikTok 全程 attach（真实 Chrome，见 §4）
  cdp_port: 9222

live:
  url: "https://www.tiktok.com/@任意直播间handle/live"   # 验证期先用别人的直播间，开播后换成自己的
  leave_check_keyword: "/live"          # 替代 xhs 的 room_id= 判断

host:
  name: "你的英文主播名"                 # tiktok prompt 是英文模板，host 字段设英文
  status: "live"

ai:
  max_tokens: 150                       # 或删除此行用 tiktok 平台默认（见 example 注释）

tts:
  enabled: false                        # 默认模板是中文，英文直播间先关；要开需改英文模板

behavior:
  send_mode: suggest                    # 可省略——tiktok 平台默认就是 suggest
```

- `reply.fallbacks.tiktok` 英文降级句已在 example 里，复制过来即可（必须是 YAML 列表，
  不是单个字符串）。
- AI 网关照旧：`base_url` 127.0.0.1:4000，直播当天先开隧道
  `ssh -L 4000:127.0.0.1:4000 aliyun -N`——网关不通时回复会静默降级成中文兜底话术。
- 改完跑 `uv run python uat.py preflight` 体检（AI key / 存储可写 / 回放剧本）。

## 6. 验证流程（开播权限不是前提——先用别人的直播间）

> 原理：捧哏读的是网页公屏、填的是网页输入框，对任何直播间 DOM 一样。「你自己开播」
> 只影响实战，不影响验证。以普通观众身份在任何房间测试是正常行为；建议模式填入即停，
> 不发送就没有任何对外动作。

1. 开隧道 → `uv run uat.py preflight` 全绿。
2. `uv run launch.py` → 真实 Chrome 弹出 → 里面登录 TikTok（§4），**保持开着**。
3. 找一个热闹的英文直播间（聊天公开、消息快），`live.url` 指向它（§5）。
4. 另开终端 `uv run uat.py calibrate` —— attach 连上真实 Chrome，打开 live.url，按回车后
   逐个选择器校验 + DOM 快照落 `logs/tiktok_dom_<ts>.html`。
   - `captcha_markers` / `composer_disabled` / `gift_row` 三项未命中属正常（缺席探针），
     EXIT=1 不代表失败；其余未命中项是真失效。
   - 顺带把 `livecenter.tiktok.com/common_live_chat`（官方网页聊天中控）也作为 live.url
     试一遍，与 @handle/live 对比哪个选择器命中全，选定后固化（spec §11 第 2 项）。
5. **把 calibrate 输出 + DOM 快照贴回给 agent**，修订 `config/selectors/tiktok.yaml`
   （含迁移 JS 内 `[data-index]` 槽位锚点、登录探测选择器两处字面量入配置）。
6. 验证全链路：手机往同一房间发条评论 → `uv run python main.py`（attach 连同一 Chrome）
   → 日志出现 New comment → AI 建议填入输入框即停。想验证发送环节，以观众身份手动发
   一条普通回复即可。
7. 你的直播间能开播后（§3），live.url 换成 `@你的handle/live`，再走一遍 calibrate →
   spec §11 checklist 3-7（另一设备发评论 → 抓到入库 → 建议填入 → 人工发送 → 公屏可见
   → 风控观察）。

## 7. 已知限制（开播前须知）

- **输入框是 AI 的**：建议 `page.fill` 整体覆盖框内内容（默认每分钟 5 条上限）；自己要发
  的话先复制再离开输入框。
- **主播自言按观众评论处理**（is_host 恒 false，本批无主播徽标锚点）：自己打的字会入库、
  会触发建议；热指令 `[status]`/`[prompt]`/`[reset]` 不会触发，本批用改配置代替；且公屏上
  指令内容对观众可见。
- 主播徽标锚点：calibrate 时在 DOM 快照里找主播消息的特殊标识，贴回给 agent 提取——补上后
  热指令与主播过滤即恢复。

## 8. 通过标准与后续

- checklist 3-7 全过 → 启动第二批（TikTokLive websocket 双通道）；任一不过 → 记录回
  `docs/tiktok-live-research.md` 重新评估。
- 实测中发现的风控迹象（captcha 弹窗、composer 被禁）会出现在捧哏日志
  （`⚠️ TikTok 监听诊断: ...`）——出现即停，人工处理后再继续。
