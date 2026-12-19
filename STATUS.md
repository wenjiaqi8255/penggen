# STATUS — 捧哏 penggen（直播 AI 助手）

> 接力文件：每段工作结束后更新。重启工作 = 读这一个文件。
> 三栏：做到哪 / 下一步 / 在等谁。

- 更新：2026-12-19

## 现在做到哪

- 项目根新增 `AGENTS.md`（2026-12-12）：固化三条跨会话铁律——STATUS.md 同轮同步、无主产物归档门禁、PII 与密钥门禁。
- TikTok 第一批已实现并提交（2026-11-27，master）：平台配置分支、TikTok 评论注入、语言跟随 prompt、suggest 填字模式、`uat.py calibrate` 选择器校准命令；小红书路径保持零行为变化。
- 测试：42 个全部通过（33 单元 + 9 Playwright 集成），2026-12-19 已跑绿（`uv run pytest`，42 passed）；此前集成测试失败只因本机缺 Chromium，已用 `uv run playwright install chromium` 补齐对应版本。
- L2 真机实测未做：需要海外区 TikTok 账号 + 海外网络，按 spec §11 checklist 3–7 执行。

## 下一步（一次能做完的动作）

- [x] `uv run playwright install chromium`，把 9 个集成测试跑绿（2026-12-19 完成，42 passed）。
- [ ] 账号 / 网络就绪后：`uv run uat.py calibrate` 校准选择器 → 修订 `config/selectors/tiktok.yaml` → 开播实测 checklist 3–7。
- [ ] 实测通过后启动第二批（TikTokLive websocket 双通道）。

## 在等谁

- 主人 / 操作者：海外区 TikTok 账号与网络。