# 小红书直播 AI 助手 —— 捧哏Penggen

这是一个基于 Python 和 Playwright 的小红书直播间 AI 自动化助手。它能实时监听直播间评论，并通过统一 AI 网关生成回复自动发送。

## 核心特性

- **非侵入式**: 使用浏览器自动化技术，无需插件。
- **实时监听**: 基于 `MutationObserver` 的高效评论抓取。
- **智能回复**: 支持上下文感知（保留最近 5 条评论作为背景）。
- **安全可靠**: 内置双重去重机制、频率限制和主播过滤。
- **易于维护**: 核心选择器外置于配置文件，适配小红书改版。

## 快速开始

### 1. 环境准备

确保已安装 [uv](https://github.com/astral-sh/uv)。

### 2. 安装依赖

```bash
uv sync
uv run playwright install chromium
```

### 3. 配置助手

1. **环境变量**:
   在项目根目录创建 `.env` 文件，填入你的 API Key：
   ```bash
   AI_API_KEY=your_api_key_here
   ```

2. **核心配置**:
   修改 `config/config.yaml`:
   - `live.url`: 填入你的小红书直播控制台 URL（包含 `room_id`）。
   - `ai.base_url`: 统一 AI 网关地址，默认 `http://127.0.0.1:4000/v1`（本机运行需先开隧道，见下）。
   - `ai.model`: 网关能力别名（`chat-default` / `chat-think` 等），不要写真实模型名。
   - `host.name` 和 `host.status`: 描述主播身份和当前状态，帮助 AI 生成个性化回复。

3. **开网关隧道**（本机运行时必须，网关不暴露公网）:
   ```bash
   ssh -L 4000:127.0.0.1:4000 aliyun -N
   ```

### 4. 启动

```bash
uv run main.py
```

1. 程序将自动打开 Chromium 浏览器并跳转到直播页。
2. **手动登录**小红书（如果尚未登录）。
3. 程序会自动检测登录状态并开始实时监听。

## 实时指令控制 (Hot Command Control)

你可以直接在直播间通过**主播账号**发送特定格式的评论来实时控制助手，无需操作电脑：

| 指令 | 示例 | 说明 |
| :--- | :--- | :--- |
| `[status] 内容` | `[status] 正在展示新款连衣裙` | 更新主播当前状态，AI 会据此调整话术。 |
| `[prompt] 内容` | `[prompt] 请用高冷的语气回复。` | 给 AI 增加额外的回复要求或修改风格。 |
| `[reset]` | `[reset]` | 清除所有运行时修改，恢复到 `config.yaml` 初始状态。 |

> **提示**：支持中英文括号（`[]` 或 `【】`）。只有主播本人发送的指令才会生效，观众发送会被视为普通评论。

## 直播工作台（Workbench）

| 功能 | 开关 | 说明 |
|---|---|---|
| 登录持久化 | `browser.mode` | `persistent` 免重复登录；`attach` 连常驻 Chrome（launch.py 自动拉起） |
| 热点问题 overlay | `overlay.enabled` | OBS 添加浏览器源：`http://127.0.0.1:8787/overlay?max=5` |
| TTS 朗读 | `tts.enabled` | `mode: hot` 只读热点和老朋友；`all` 逐条读 |
| 观众档案 | 始终开启 | 数据在 `data/penggen.db`，回头观众自动播报 |
| 场后报告 | 始终开启 | 结束时写入 `reports/session_*.md` |
| 一键开播 | — | `uv run launch.py`（Chrome+OBS+音乐+捧哏） |
| Agent 验收 | — | `uv run uat.py preflight / replay / live-watch` |

数据边界：仅记录公屏可见内容（昵称/评论/时间），不推断粉丝身份与观看时长。

## 配置详解

### AI 网关配置

AI 调用统一走自建网关（LiteLLM，OpenAI 协议兼容），不再直连任何模型厂商：

- `base_url`: `http://127.0.0.1:4000/v1`（本机，先开隧道）；服务器容器内为 `http://ai-gateway:4000/v1`
- `model`: 只用网关能力别名——`chat-default`（默认对话）、`chat-think`（深度推理）等，背后由网关路由与回落
- `AI_API_KEY`: 网关虚拟 key（按项目发放，`~/deploy/ai-gateway/virtual-keys.env` 登记处可查），不写进 git

用量与预算在网关后台（`ssh -L 4000:127.0.0.1:4000 aliyun` 后开 `http://127.0.0.1:4000/ui`）按 key 查看。

## 项目结构

- `main.py`: 主程序入口，负责整体调度。
- `src/`: 核心逻辑代码。
  - `browser_manager.py`: 浏览器控制。
  - `comment_listener.py`: 评论监听与 JS 注入。
  - `comment_processor.py`: 评论去重、过滤与上下文管理。
  - `reply_generator.py`: AI 回复生成。
  - `message_sender.py`: 自动填充发送回复。
  - `config_loader.py`: 配置读取。
- `config/`: 配置文件。
- `logs/`: 运行日志。

## 注意事项

- **频率限制**: 默认每分钟最多回复 5 次，可在 `config.yaml` 中修改 `max_replies_per_minute`。
- **降级回复**: 当 AI API 超时或出错时，助手会自动发送预设的温馨提示。
- **安全**: 助手会自动过滤主播本人的评论，避免循环回复。

