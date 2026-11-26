import asyncio
import json
from playwright.async_api import Page
from src.config_loader import ConfigLoader
from src.logger import setup_logger
from src.comment_processor import CommentProcessor

class CommentListener:
    def __init__(self, page: Page, config: ConfigLoader, processor: CommentProcessor):
        self.page = page
        self.config = config
        self.processor = processor
        self.logger = setup_logger("CommentListener", 
                                  level=config.get('logging.level', 'INFO'),
                                  file_path=config.get('logging.file_path', 'logs/assistant.log'))
        self.callback = None
        self._bridge_setup = False  # Track if expose_function has been called

    def set_callback(self, callback):
        """
        Callback signature: async def callback(comment: dict)
        """
        self.callback = callback

    async def setup_bridge(self):
        """
        Sets up the Python-JS bridge. This should be called once per Page object.
        """
        if self._bridge_setup:
            return True
            
        try:
            await self.page.expose_function("onNewComment", self._on_js_comment)
            self._bridge_setup = True
            return True
        except Exception as e:
            if "already registered" in str(e):
                self._bridge_setup = True
                return True
            self.logger.error(f"Failed to setup bridge: {e}")
            return False

    async def inject_script(self) -> bool:
        """
        Injects or re-injects the JS MutationObserver.
        Returns True if successful.
        """
        try:
            # Ensure bridge is ready
            if not self._bridge_setup:
                await self.setup_bridge()

            if self.config.platform == "tiktok":
                js_code = self._tiktok_js(self.config.selectors)
            else:
                # xiaohongshu 注入脚本字节冻结：下面 f-string 的内容行（含缩进）不许改动
                selectors = self.config.selectors
                js_code = f"""
            () => {{
                // Prevent multiple observers from running simultaneously
                if (window.__AI_ASSISTANT_ACTIVE__) {{
                    console.log('♻️ AI Assistant listener already active.');
                    return;
                }}

                let retries = 0;
                const maxRetries = 15;

                const initializeObserver = (container) => {{
                    console.log('🚀 Initializing MutationObserver on:', container);
                    const observer = new MutationObserver((mutations) => {{
                        for (const mutation of mutations) {{
                            if (mutation.type === 'childList') {{
                                for (const node of mutation.addedNodes) {{
                                    if (node.nodeType === 1 && node.matches('{selectors['comment_item']}')) {{
                                        if (node.getAttribute('data-ai-processed')) continue;
                                        
                                        try {{
                                            const userEl = node.querySelector('{selectors['user_span']}');
                                            const contentEl = node.querySelector('{selectors['content_span']}');
                                            const isHost = !!node.querySelector('{selectors['host_tag']}');
                                            
                                            if (userEl && contentEl) {{
                                                node.setAttribute('data-ai-processed', 'true');
                                                const user = userEl.innerText.replace('：', '').trim();
                                                const content = contentEl.innerText.trim();
                                                
                                                window.onNewComment({{
                                                    user: user,
                                                    content: content,
                                                    is_host: isHost
                                                }});
                                            }}
                                        }} catch (e) {{
                                            console.error('Error parsing comment node:', e);
                                        }}
                                    }}
                                }}
                            }}
                        }}
                    }});
                    observer.observe(container, {{ childList: true, subtree: true }});
                    window.__AI_ASSISTANT_ACTIVE__ = true;
                }};

                const tryInitialize = () => {{
                    const container = document.querySelector('{selectors['comments_container']}');
                    if (container) {{
                        initializeObserver(container);
                    }} else if (retries < maxRetries) {{
                        retries++;
                        console.log('Waiting for comments container... retry ' + retries);
                        setTimeout(tryInitialize, 1000);
                    }} else {{
                        console.error('❌ Could not find comments container: {selectors['comments_container']}');
                        window.__AI_ASSISTANT_ACTIVE__ = false;
                    }}
                }};

                tryInitialize();
            }}
            """
            await self.page.evaluate(js_code)
            return True
        except Exception as e:
            self.logger.debug(f"Injection failed: {e}")
            return False

    def _tiktok_js(self, selectors: dict) -> str:
        """
        TikTok 直播间注入脚本：八条坑清单 + 健康诊断。
        选择器（含嵌套回退数组）全部来自 config/selectors/tiktok.yaml，
        经 JSON 注入 JS 对象 SEL，Python 侧不硬编码任何 TikTok 选择器。
        坑清单对照（实现位置）：
          1. 观察目标 6 层回退链          -> findTarget()
          2. 单批 addedNodes > 295 丢弃   -> observer 回调 added 求和
          3. 挂载时历史全跳过             -> attach() 开头 data-tt-initial 标记 + 登记去重器
          4. msgId：React fiber 上溯≤8 层 -> fiberMsgId()；失败回退 user:content 键；禁用 data-* 判新旧
          5. characterData 监听           -> observe 选项 + characterData 分支
          6. 礼物榜行排除                 -> isGiftRow()
          7. 用户名三级回退               -> userName()
          8. observer 回调异常断开置空     -> observer 回调 catch，交由 1s 健康循环重建
        健康诊断（healthPass）：captcha 可见 / 登录墙（登录提示+无聊天行>12s）/ composer 被禁 /
        5 分钟无消息 → 写 __AI_LISTENER_HEALTH__.diag；注入后 20s 启动宽限期内不告警。
        __AI_LISTENER_STATE__ 暴露 bootTs/lastMsg/noRowsSince 计时器（供测试拨表与巡检观测）。
        """
        sel_json = json.dumps(selectors, ensure_ascii=False)
        js = """
() => {
  if (window.__AI_ASSISTANT_ACTIVE__) return;
  const SEL = __TT_SELECTORS__;
  const FB = SEL.comments_container_fallbacks || [];
  const CB = SEL.composer_fallbacks || [];

  const state = { bootTs: Date.now(), lastMsg: Date.now(), noRowsSince: null, silentRestart: false };
  window.__AI_LISTENER_STATE__ = state;
  window.__AI_LISTENER_HEALTH__ = { active: false, diag: null };

  let observer = null, target = null, subtree = true;
  const seen = new Map();                 // key -> ts，容量 5000 LRU 逐出
  const SEEN_MAX = 5000;

  function q(sel) {
    if (!sel) return null;
    try { return document.querySelector(sel); } catch (e) { return null; }
  }
  function anyVisible(sel) {
    if (!sel) return false;
    let els;
    try { els = document.querySelectorAll(sel); } catch (e) { return false; }
    for (const el of els) {
      if (el.isConnected && (el.offsetParent !== null || el.getClientRects().length > 0)) return true;
    }
    return false;
  }

  // 坑4：React fiber __reactFiber* 上溯 ≤8 层取 memoizedProps.message.msgId
  function fiberMsgId(row) {
    let el = row, hops = 0;
    while (el && el.nodeType === 1 && hops < 8) {
      const fk = Object.keys(el).find(function(k) { return k.indexOf('__reactFiber') === 0; });
      if (fk) {
        let f = el[fk], n = 0;
        while (f && n < 8) {
          const mid = f.memoizedProps && f.memoizedProps.message && f.memoizedProps.message.msgId;
          if (mid !== undefined && mid !== null) return String(mid);
          f = f.return; n++;
        }
      }
      el = el.parentElement; hops++;
    }
    return null;
  }

  // 坑7：用户名三级回退 textContent -> title -> innerText
  function userName(row) {
    const el = row.querySelector(SEL.user_span);
    if (!el) return '';
    let u = (el.textContent || '').trim();
    if (!u) u = (el.getAttribute('title') || '').trim();
    if (!u) u = (el.innerText || '').trim();
    return u;
  }

  // 坑4：去重键 = fiber msgId，失败回退 user:content 拼接键；占位行（无正文）返回 null
  function dedupKey(row) {
    const id = fiberMsgId(row);
    if (id !== null) return id;
    const contentEl = row.querySelector(SEL.content_span);
    const content = contentEl ? (contentEl.textContent || '').trim() : '';
    if (!content) return null;
    return userName(row) + ':' + content;
  }

  // 坑4：新旧判断只走 seen 去重器（禁止 data-*，DOM 复用会换内容），命中刷新位次，超容量逐最旧
  function isDup(key) {
    if (seen.has(key)) {
      const ts = seen.get(key);
      seen.delete(key); seen.set(key, ts);
      return true;
    }
    seen.set(key, Date.now());
    while (seen.size > SEEN_MAX) {
      const oldest = seen.keys().next().value;
      seen.delete(oldest);
    }
    return false;
  }

  // 坑6：礼物榜行排除（行自身或祖先命中 gift_row 即丢）
  function isGiftRow(row) {
    if (!SEL.gift_row) return false;
    try { return !!row.closest(SEL.gift_row); } catch (e) { return false; }
  }

  function processRow(row) {
    if (!row || row.nodeType !== 1) return;
    if (isGiftRow(row)) return;
    try {
      const contentEl = row.querySelector(SEL.content_span);
      const content = contentEl ? (contentEl.textContent || '').trim() : '';
      if (!content) return;                 // 坑5：占位未填，等 characterData 再处理
      const key = dedupKey(row);
      if (key === null || isDup(key)) return;
      state.lastMsg = Date.now();
      state.silentRestart = false;
      window.onNewComment({ user: userName(row), content: content, is_host: false, msg_id: key });
    } catch (e) { /* 单行解析失败不拖垮整批 */ }
  }

  // 从任意节点（含文本节点）上溯到消息行
  function rowOf(node) {
    let el = node.nodeType === 1 ? node : node.parentElement;
    let hops = 0;
    while (el && el.nodeType === 1 && hops < 8) {
      try { if (el.matches(SEL.comment_item)) return el; } catch (e) {}
      el = el.parentElement; hops++;
    }
    return null;
  }

  // 坑1：观察目标 6 层回退链
  function firstMsgAncestor() {
    const m = q(SEL.comment_item);
    if (!m) return null;
    let el = m.parentElement, hops = 0;
    while (el && el.nodeType === 1 && hops < 8) {
      try { if (el.querySelector(SEL.comment_item)) return el; } catch (e) { return null; }
      el = el.parentElement; hops++;
    }
    return null;
  }
  function findTarget() {
    let el;
    if ((el = q(FB[0]))) return { target: el, subtree: true };                    // 1 chat-room + subtree
    if ((el = firstMsgAncestor())) return { target: el, subtree: true };          // 2 首消息父节点上溯≤8
    if ((el = q(SEL.comments_container))) return { target: el, subtree: true };   // 3 live-chat-container
    if ((el = q('[data-index]')) && el.parentElement)
      return { target: el.parentElement, subtree: false };                        // 4 data-index 槽父节点 subtree=off
    if ((el = q(FB[1]))) return { target: el, subtree: true };                    // 5 精确类链 DivChatRoomContent
    if ((el = q(FB[2]))) return { target: el, subtree: true };                    // 5b 精确类链 live-shared-ui 列表
    const slots = document.querySelectorAll('[data-index].w-full');
    const last = slots.length ? slots[slots.length - 1] : null;
    if (last && last.parentElement) return { target: last.parentElement, subtree: false }; // 6 末槽父节点
    return null;
  }

  function attach() {
    const t = findTarget();
    if (!t) return;
    if (observer) { try { observer.disconnect(); } catch (e) {} observer = null; }
    target = t.target;
    subtree = t.subtree;
    // 坑3：挂载时现存消息全是历史——data-tt-initial 标记 + 登记去重器，不回调；
    // 之后列表重建时旧消息被去重器挡下、新消息放行
    try {
      const rows = target.querySelectorAll(SEL.comment_item);
      rows.forEach(function(r) {
        try { r.setAttribute('data-tt-initial', '1'); } catch (e) {}
        try { const k = dedupKey(r); if (k !== null) isDup(k); } catch (e) {}
      });
    } catch (e) {}
    observer = new MutationObserver(function(muts) {
      try {
        let added = 0;
        for (const m of muts) added += m.addedNodes.length;
        if (added > 295) return;                    // 坑2：单批 >295 视为历史灌入，整批丢弃
        for (const m of muts) {
          if (m.type === 'characterData' && subtree) {
            const row = rowOf(m.target);            // 坑5：消息先占位后填文本
            if (row) processRow(row);
            continue;
          }
          m.addedNodes.forEach(function(node) {
            if (node.nodeType !== 1) return;
            let hit = false;
            try { hit = node.matches(SEL.comment_item); } catch (e) {}
            if (hit) { processRow(node); return; }  // 坑4：data-index 槽整行回收，node 可能直接是消息行
            if (node.querySelectorAll) {
              try { node.querySelectorAll(SEL.comment_item).forEach(processRow); } catch (e) {}
            }
          });
        }
      } catch (e) {                                 // 坑8：回调异常 → disconnect + 置空
        try { observer.disconnect(); } catch (e2) {}
        observer = null;
        try { window.__AI_LISTENER_HEALTH__.active = false; } catch (e2) {}
      }
    });
    observer.observe(target, { childList: true, subtree: subtree, characterData: subtree });
    window.__AI_ASSISTANT_ACTIVE__ = true;
    window.__AI_LISTENER_HEALTH__.active = true;   // diag 只由 healthPass 写，attach 不得覆盖
  }

  // 登录墙提示锚点：未登录聊天区的登录按钮（实测锚点 calibrate 后再入 yaml）
  function loginPromptVisible() {
    return anyVisible('[data-e2e*="login" i], a[href*="login" i], [class*="login" i]');
  }
  function composerMissing() {
    const cands = [SEL.composer].concat(CB);
    for (const s of cands) { if (anyVisible(s)) return false; }
    return true;
  }

  function healthPass() {
    const now = Date.now();
    const H = window.__AI_LISTENER_HEALTH__;
    H.active = !!(observer && target && target.isConnected);
    let nRows = 0;
    try { nRows = (target || document).querySelectorAll(SEL.comment_item).length; } catch (e) {}
    if (nRows === 0) { if (state.noRowsSince === null) state.noRowsSince = now; }
    else state.noRowsSince = null;
    let diag = null;
    if (now - state.bootTs >= 20000) {              // 20 秒启动宽限期内不告警
      if (anyVisible(SEL.captcha_markers)) diag = 'captcha';
      else if (loginPromptVisible() && composerMissing()
               && state.noRowsSince !== null && now - state.noRowsSince > 12000) diag = 'login-wall';
      else if (anyVisible(SEL.composer_disabled)) diag = 'composer-disabled';
      else if (state.lastMsg && now - state.lastMsg > 300000 && seen.size) diag = 'silent-5min';
    }
    H.diag = diag;
    if (diag === 'silent-5min' && !state.silentRestart) {
      state.silentRestart = true;                   // 每轮静默只重启一次，消息恢复时复位
      attach();
    }
  }

  setInterval(function() {
    healthPass();
    if (!observer || !target || !target.isConnected) attach();   // 目标漂移 → 重建
  }, 1000);
  attach();
}
"""
        return js.replace("__TT_SELECTORS__", sel_json)

    async def is_active(self) -> bool:
        """Checks if the JS listener is active in the current page."""
        try:
            if self.config.platform == "tiktok":
                return await self.page.evaluate(
                    "() => !!(window.__AI_LISTENER_HEALTH__ && window.__AI_LISTENER_HEALTH__.active)")
            return await self.page.evaluate("() => window.__AI_ASSISTANT_ACTIVE__ === true")
        except:
            return False

    async def health(self) -> dict:
        """
        Listener 健康状态（Task 6 巡检消费）。
        tiktok: 读 window.__AI_LISTENER_HEALTH__；未注入/页面不可用返回 {active: False, diag: 'not-injected'}。
        xiaohongshu: 无 diag 通道，返回 {"active": ..., "diag": None}。
        """
        if self.config.platform == "tiktok":
            try:
                return await self.page.evaluate(
                    "window.__AI_LISTENER_HEALTH__ || {active: false, diag: 'not-injected'}")
            except Exception:
                return {"active": False, "diag": "not-injected"}
        return {"active": await self.is_active(), "diag": None}

    async def stop(self):
        """接口一致性：真实浏览器驱动无需清理动作。"""

    async def _on_js_comment(self, comment_data: dict):
        if self.callback:
            await self.callback(comment_data)
