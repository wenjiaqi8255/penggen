"""Agent 验收入口。
uv run uat.py preflight          # L2：配置/端口/TTS/选择器体检
uv run uat.py surface            # L2：AC1 登录持久化 + AC6 overlay 渲染
uv run uat.py calibrate          # L2：开播状态下校准选择器 + DOM 快照（spec §11 第 0 项）
uv run uat.py replay             # L1：回放全链路断言
uv run uat.py live-watch         # L3：真实开播后的日志分析
"""
import argparse
import asyncio
import glob
import json
import os
import re
import socket
import sqlite3
import sys
import time
import urllib.request

import yaml

from src.config_loader import ConfigLoader

RESULTS = []


def check(name: str, ok: bool, detail: str = ""):
    RESULTS.append((name, ok, detail))
    flag = "✅" if ok else "❌"
    print(f"{flag} {name}  {detail}")


def skip(name: str, detail: str = ""):
    RESULTS.append((name, None, detail))
    print(f"⏭️  {name}  {detail}")


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def load_config(path: str = "config/config.yaml") -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def cmd_preflight(args):
    cfg = load_config()
    import tempfile

    # 1. AI key
    key = os.getenv("AI_API_KEY") or (cfg.get("ai", {}) or {}).get("api_key")
    check("AI API key", bool(key), "环境变量 AI_API_KEY 或 config ai.api_key")

    # 2. db 目录可写
    db_path = (cfg.get("storage", {}) or {}).get("db_path", "data/penggen.db")
    try:
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        with open(db_path, "a"):
            pass
        check("存储可写", True, db_path)
    except OSError as e:
        check("存储可写", False, str(e))

    # 3. overlay 端口
    port = int((cfg.get("overlay", {}) or {}).get("port", 8787))
    if port_open(port):
        skip("overlay 端口", f"port {port} 被占用（捧哏运行中则正常）")
    else:
        check("overlay 端口", True, f"port {port} 空闲")

    # 4. TTS 合成（走网络，可 --skip-tts）
    if args.skip_tts:
        skip("TTS 合成", "--skip-tts")
    else:
        async def _tts():
            import edge_tts
            voice = ((cfg.get("tts", {}) or {}).get("voice", "zh-CN-XiaoxiaoNeural"))
            path = os.path.join(tempfile.gettempdir(), "uat_tts.mp3")
            await edge_tts.Communicate("验收测试", voice).save(path)
            return os.path.getsize(path)
        try:
            size = asyncio.run(_tts())
            check("TTS 合成", size > 1024, f"mp3 {size} bytes")
        except Exception as e:
            check("TTS 合成", False, str(e))

    # 5. 选择器存活（仅 attach 且 Chrome 在跑时可测，AC1 相关）
    #    走 ConfigLoader（live.{platform}.url → live.url 回退、selectors 平台文件优先），
    #    保证体检的配置面与应用实际使用的一致；空值选择器跳过不判死
    browser = cfg.get("browser", {}) or {}
    if browser.get("mode") == "attach" and port_open(int(browser.get("cdp_port", 9222))):
        loader = ConfigLoader()
        if not loader.live_url:
            check("控制台选择器存活", False,
                  "live url 未配置（live.{platform}.url 或 live.url）")
        else:
            selectors = {k: v for k, v in (loader.selectors or {}).items() if v}
            async def _selectors():
                from playwright.async_api import async_playwright
                pw = await async_playwright().start()
                browser_cdp = await pw.chromium.connect_over_cdp(
                    f"http://127.0.0.1:{browser.get('cdp_port', 9222)}")
                ctx = browser_cdp.contexts[0]
                page = ctx.pages[0] if ctx.pages else await ctx.new_page()
                await page.goto(loader.live_url)
                found = {}
                for name, sel in selectors.items():
                    try:
                        found[name] = await page.locator(sel).count() > 0
                    except Exception:
                        found[name] = False
                await pw.stop()
                return found
            found = asyncio.run(_selectors())
            bad = [k for k, v in found.items() if not v]
            check("控制台选择器存活", not bad, f"失效: {bad}" if bad else "全部命中")
    else:
        skip("控制台选择器存活", "仅 browser.mode=attach 且 Chrome 运行中可测")

    # 6. 回放剧本合法
    try:
        with open((cfg.get("replay", {}) or {}).get("script_path",
                  "tests/replay/hot_question.yaml"), encoding="utf-8") as f:
            n = len(yaml.safe_load(f)["comments"])
        check("回放剧本", n >= 3, f"{n} 条评论")
    except Exception as e:
        check("回放剧本", False, str(e))

    failed = [r for r in RESULTS if r[1] is False]
    print(f"\n结果: {len(RESULTS) - len(failed)} 通过 / {len(failed)} 失败")
    sys.exit(1 if failed else 0)


def cmd_replay(args):
    base = load_config()
    scenario = args.scenario
    speed = 20.0
    port = 8899
    db_path = "data/uat_replay.db"
    if os.path.exists(db_path):
        os.remove(db_path)
    for f in glob.glob("logs/uat_tts.log"):
        os.remove(f)
    if args.seed_returning:  # AC5：预置历史场次，让剧本里的"常客小林"成为回头客
        from src.store import Store
        Store(db_path).close()  # 偏差修复：seed 前先建表（brief 原文在 Store 构造前
        conn = sqlite3.connect(db_path)  # 直接 INSERT，fresh db 无 schema 必炸）
        t = time.time()
        s0 = conn.execute(
            "INSERT INTO sessions(started_at, ended_at, platform) VALUES (?,?,?)",
            (t - 86400, t - 86000, "xiaohongshu")).lastrowid
        conn.execute(
            "INSERT INTO viewer_sessions(platform, user, session_id) VALUES (?,?,?)",
            ("xiaohongshu", "常客小林", s0))
        conn.execute(
            "INSERT INTO viewers(platform, user, first_seen, last_seen, total_comments) "
            "VALUES (?,?,?,?,1)", ("xiaohongshu", "常客小林", t - 86400, t - 86000))
        conn.commit()
        conn.close()

    uat_cfg = dict(base)
    uat_cfg.update({
        "driver": "replay",
        "storage": {"db_path": db_path},
        "tts": {**(base.get("tts") or {}), "enabled": not args.no_tts,
                 "dry_run": True, "dry_log": "logs/uat_tts.log", "min_interval": 0.5},
        "overlay": {**(base.get("overlay") or {}), "enabled": not args.no_overlay,
                     "port": port},
        "replay": {"script_path": scenario, "speed": speed},
        "behavior": {**(base.get("behavior") or {}), "test_mode": True},
    })
    with open("config/uat.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(uat_cfg, f, allow_unicode=True)

    from main import AssistantApp
    app = AssistantApp("config/uat.yaml")

    with open(scenario, encoding="utf-8") as f:
        script = yaml.safe_load(f)["comments"]
    # 注意：不预先固定等待总时长 —— replay 播完后 app 会自行退出并关停 overlay，
    # overlay 状态查询必须用轮询在 task 存活期间完成（评审 B2）

    async def run_all():
        task = asyncio.create_task(app.run())
        await asyncio.sleep(max(c.get('delay', 0) for c in script) / speed + 3)
        state = None
        # 偏差修复（对 brief 原文两处，证据见 task-15-report）：
        # ① urlopen 是阻塞调用，不能直接跑在事件循环线程上——overlay 的 aiohttp
        #   服务在同一个循环里，阻塞期间它永远得不到调度，每次查询必然超时
        #   （独立复现：同 loop 内 urlopen 100% 超时，asyncio.to_thread 立即成功），
        #   故移入工作线程（Revision v2 自己的机制选型：get_event_loop → to_thread）；
        # ② 改为轮询到 app 退出为止、保留最后一次成功状态——首拍即停会在处理
        #   节奏慢于 4.1s 首拍时（AI 网关慢/重试）抓到 count=1 的中间态。
        while not task.done():  # 轮询：app 存活期间持续取状态
            try:
                resp = await asyncio.to_thread(
                    lambda: urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/api/state", timeout=2).read())
                state = json.loads(resp)
            except Exception:
                pass
            await asyncio.sleep(0.3)
        await task
        return state or {}

    state = asyncio.run(run_all())
    time.sleep(1)  # 等 finally 里的报告落盘

    # AC 断言
    conn = sqlite3.connect(db_path)
    n_comments = conn.execute("SELECT COUNT(*) FROM comments").fetchone()[0]
    check("AC3/AC4 评论入库", n_comments == len(script), f"{n_comments}/{len(script)}")

    tts_lines = open("logs/uat_tts.log", encoding="utf-8").read() \
        if os.path.exists("logs/uat_tts.log") else ""
    # --no-tts/--no-overlay 时对应组件已被禁用，相关 AC check 跳过而非失败
    # （计划的 exit code 契约：非 0 = 有硬伤，主动禁用的组件不算硬伤）
    if args.no_tts:
        skip("AC3 热点播报", "SKIP (--no-tts 禁用)")
    else:
        check("AC3 热点播报", "已经有 2 个人在问" in tts_lines, tts_lines.strip()[:80])
    if args.seed_returning:
        check("AC5 老朋友播报",
              "老朋友来了" in tts_lines and "常客小林" in tts_lines,
              f"含常客小林: {'常客小林' in tts_lines}")
    if args.no_tts:
        check("AC4 TTS 禁用隔离", tts_lines == "")

    if args.no_overlay:
        skip("AC3 overlay 状态", "SKIP (--no-overlay 禁用)")
    else:
        hot = state.get("hot", [])
        ok = hot and hot[0]["text"] == "这个多少钱" and hot[0]["count"] >= 2
        check("AC3 overlay 状态", bool(ok), json.dumps(hot, ensure_ascii=False)[:80])

    reports = sorted(glob.glob("reports/session_*.md"))
    check("AC7 报告生成", bool(reports), reports[-1] if reports else "无")
    if reports:
        text = open(reports[-1], encoding="utf-8").read()
        check("AC9 数据边界声明", "数据边界" in text)
    conn.close()

    failed = [r for r in RESULTS if r[1] is False]
    print(f"\nL1 验收: {len(RESULTS) - len(failed)} 通过 / {len(failed)} 失败")
    sys.exit(1 if failed else 0)


def cmd_live_watch(args):
    log = "logs/assistant.log"
    if not os.path.exists(log):
        sys.exit("找不到日志文件")
    text = open(log, encoding="utf-8", errors="ignore").read()
    tail = text.rsplit("Session #", 1)[-1]  # 只看最近一场
    counts = {
        "评论入库": len(re.findall(r"New comment", tail)),
        "AI 生成": len(re.findall(r"AI Success", tail)),
        "发送成功": len(re.findall(r"Successfully sent", tail)),
        "replay": len(re.findall(r"🎬 replay:", tail)),
        "错误": len(re.findall(r"ERROR", tail)),
    }
    print("—— 最近一场统计 ——")
    for k, v in counts.items():
        print(f"{k}: {v}")
    print("\n人工清单：① TTS 是否响 ② overlay 是否更新 ③ 回复是否得体 ④ 老朋友播报是否触发")


def cmd_surface(args):
    """L2 surface：AC1 登录持久化 + AC6 overlay 渲染。不需要开播。

    AC1：persistent profile 双启动——第一次启动若未登录则等待人工登录（enrollment），
    第二次启动断言登录态保持（cookie 持久化的真正断言）。全程只读：不开播、不发评论。
    AC6：独立起 OverlayServer（假聚合器数据）→ 无头浏览器渲染 /overlay →
    程序化断言背景透明（OBS 白底问题）+ 热点内容渲染；截图落盘供视觉判读。
    """
    from playwright.async_api import async_playwright

    loader = ConfigLoader()
    browser_cfg = load_config().get("browser", {}) or {}
    profile = os.path.expanduser(
        browser_cfg.get("chrome_profile", "~/.penggen/chrome-profile"))

    async def is_logged_in(page):
        """登录判定：跳登录页或出现密码框 = 未登录；否则视为已登录（诚实报告证据）。"""
        if "login" in (page.url or ""):
            return False, "跳转到登录页"
        try:
            if await page.locator('input[type="password"]').count():
                return False, "页面出现密码输入框"
        except Exception:
            pass
        return True, "无登录页特征"

    async def run_surface(pw):
        # ---- AC1 登录持久化 ----
        if not loader.live_url:
            check("AC1 登录持久化", False,
                  "live url 未配置（live.{platform}.url 或 live.url）")
        else:
            async def one_launch():
                ctx = await pw.chromium.launch_persistent_context(
                    profile, headless=False)
                page = ctx.pages[0] if ctx.pages else await ctx.new_page()
                ok, why = False, "页面加载失败"
                try:
                    await page.goto(loader.live_url, wait_until="domcontentloaded")
                    await asyncio.sleep(2)
                    ok, why = await is_logged_in(page)
                except Exception as e:
                    why = f"页面加载失败: {e}"
                return ctx, page, ok, why

            ctx, page, ok, why = await one_launch()
            if not ok:
                print("  → 未检测到登录态。请在打开的浏览器中登录小红书（最长等 3 分钟）…")
                deadline = time.time() + 180
                while time.time() < deadline:
                    await asyncio.sleep(3)
                    try:
                        ok, why = await is_logged_in(page)
                    except Exception:
                        ok, why = False, "页面不可用"
                    if ok:
                        break
            if not ok:
                check("AC1 登录持久化", False,
                      f"等待登录超时（{why}）。手动登录一次后重跑即验持久化")
                await ctx.close()
            else:
                # 顺手找稳定登录标识，给出 login_check_selector 建议（不自动写配置）
                for cand in ('img[class*="avatar" i]', '[class*="avatar" i]',
                             'img[class*="Avatar"]'):
                    try:
                        if await page.locator(cand).count():
                            print(f"  → 建议 browser.login_check_selector: {cand}")
                            break
                    except Exception:
                        pass
                await ctx.close()
                # AC1 的真正断言：第二次启动无需人工，登录态保持
                ctx2, _, ok2, why2 = await one_launch()
                await ctx2.close()
                check("AC1 登录持久化", ok2, f"二次启动登录态: {why2}")

        # ---- AC6 overlay 渲染 ----
        port = 8898
        if port_open(port):
            check("AC6 overlay 渲染", False, f"测试端口 {port} 被占用")
            return
        fake_state = {"hot": [{"text": "这个多少钱", "count": 3},
                              {"text": "可以发顺丰吗", "count": 1}],
                      "session": {"viewers": 2},
                      "now": "surface 测试"}
        from src.overlay_server import OverlayServer
        server = OverlayServer({"port": port}, lambda: fake_state)
        await server.start()
        try:
            browser = await pw.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(f"http://127.0.0.1:{port}/overlay")
            await asyncio.sleep(1.5)  # 首次 fetch + 渲染
            bg = await page.evaluate(
                "getComputedStyle(document.body).backgroundColor")
            body_text = await page.inner_text("body")
            os.makedirs("logs", exist_ok=True)
            shot = "logs/overlay_surface.png"
            await page.screenshot(path=shot)
            await browser.close()
            transparent = bg in ("rgba(0, 0, 0, 0)", "transparent")
            check("AC6 overlay 透明背景", transparent,
                  f"body backgroundColor = {bg}（非透明会在 OBS 出白底）")
            rendered = "这个多少钱" in body_text
            check("AC6 overlay 内容渲染", rendered,
                  "热点列表含测试数据" if rendered else body_text[:60])
            print(f"  → 截图已存 {shot}（视觉判读：卡片可读性）")
        finally:
            await server.stop()

    async def run_all():
        async with async_playwright() as pw:
            await run_surface(pw)

    try:
        asyncio.run(run_all())
    except Exception as e:
        check("surface 运行", False, str(e))

    failed = [r for r in RESULTS if r[1] is False]
    print(f"\nL2 surface: {len(RESULTS) - len(failed)} 通过 / {len(failed)} 失败")
    sys.exit(1 if failed else 0)


def cmd_calibrate(args):
    """L2 calibrate：开播状态下校准 TikTok 选择器（spec §11 第 0 项）。

    操作者在真实直播间开着时运行：逐个校验 config/selectors/{platform}.yaml
    的选择器是否命中当前 DOM，命中项打印 outerHTML 前 200 字符，最后把整页
    DOM 快照落盘到 logs/{platform}_dom_<ts>.html，供选择器修订。
    全程只读：不开播、不发评论、不输入任何内容。
    browser.mode=attach 且调试端口已开时，连接真实 Chrome 校准（TikTok 反爬
    会拦自动化浏览器，登录与校准都应在 attach 的真实 Chrome 里做）；否则回落
    persistent 自开浏览器。
    """
    from playwright.async_api import async_playwright
    loader = ConfigLoader()
    platform = loader.platform
    browser_cfg = load_config().get("browser", {}) or {}
    profile = os.path.expanduser(
        browser_cfg.get("chrome_profile", "~/.penggen/chrome-profile"))
    cdp_port = int(browser_cfg.get("cdp_port", 9222))
    # tiktok.yaml 的值可能是回退列表；Playwright locator 只收字符串
    # （实测列表值报 "selector: expected string, got object"），列表按 CSS
    # 引擎的逗号并集语义拼接——任一分支命中即算命中，空值跳过不判死
    sels = {}
    for name, sel in (loader.selectors or {}).items():
        if isinstance(sel, list):
            sel = ",".join(s for s in sel if s)
        if sel:
            sels[name] = sel
    if not loader.live_url:
        sys.exit("live url 未配置（live.{platform}.url 或 live.url）")
    if not sels:
        sys.exit(f"selectors 未配置（config/selectors/{platform}.yaml "
                 f"或 config selectors 段）")
    attach = browser_cfg.get("mode") == "attach" and port_open(cdp_port)

    async def run(pw):
        browser = None
        if attach:
            browser = await pw.chromium.connect_over_cdp(
                f"http://127.0.0.1:{cdp_port}")
            ctx = browser.contexts[0]
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            print("（attach 模式：连接真实 Chrome，结束后不关闭浏览器）")
        else:
            ctx = await pw.chromium.launch_persistent_context(
                profile, headless=False)
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()
            if browser_cfg.get("mode") == "attach":
                print("⚠️ browser.mode=attach 但调试端口未开——已回落自开浏览器。"
                      "TikTok 登录请先 `uv run launch.py` 拉起真实 Chrome 再跑。")
        try:
            await page.goto(loader.live_url, wait_until="domcontentloaded")
            print(f"已打开 {loader.live_url}。请确认处于开播状态后在此按回车继续…")
            await asyncio.to_thread(input)
            for name, sel in sels.items():
                try:
                    n = await page.locator(sel).count()
                    if n:
                        html = await page.locator(sel).first.evaluate(
                            "el => el.outerHTML")
                        check(f"selector {name}", True, f"命中 {n} 处 | {html[:200]}")
                    else:
                        check(f"selector {name}", False, "未命中")
                except Exception as e:
                    check(f"selector {name}", False, str(e)[:120])
            os.makedirs("logs", exist_ok=True)
            snap = f"logs/{platform}_dom_{int(time.time())}.html"
            with open(snap, "w", encoding="utf-8") as f:
                f.write(await page.content())
            print(f"DOM 快照: {snap}")
        finally:
            if browser:
                await browser.close()  # connect_over_cdp 的 close 只断开连接
            else:
                await ctx.close()

    async def run_all():
        async with async_playwright() as pw:
            await run(pw)

    try:
        asyncio.run(run_all())
    except Exception as e:
        check("calibrate 运行", False, str(e))

    failed = [r for r in RESULTS if r[1] is False]
    print(f"\nL2 calibrate: {len(RESULTS) - len(failed)} 通过 / {len(failed)} 失败")
    sys.exit(1 if failed else 0)


def main():
    parser = argparse.ArgumentParser(description="捧哏 Agent 验收工具")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("preflight", help="L2 体检")
    p1.add_argument("--skip-tts", action="store_true")
    p2 = sub.add_parser("replay", help="L1 回放验收")
    p2.add_argument("--scenario", default="tests/replay/hot_question.yaml")
    p2.add_argument("--no-overlay", action="store_true", help="AC4：禁用 overlay 验证隔离")
    p2.add_argument("--no-tts", action="store_true", help="AC4：禁用 TTS 验证隔离")
    p2.add_argument("--seed-returning", action="store_true", help="AC5：预置历史场次")
    sub.add_parser("live-watch", help="L3 日志分析")
    p4 = sub.add_parser("surface", help="L2 surface：AC1 登录持久化 + AC6 overlay 渲染")
    sub.add_parser("calibrate", help="L2 calibrate：开播状态下校准选择器 + DOM 快照")
    args = parser.parse_args()
    {"preflight": cmd_preflight, "replay": cmd_replay,
     "live-watch": cmd_live_watch, "surface": cmd_surface,
     "calibrate": cmd_calibrate}[args.cmd](args)


if __name__ == "__main__":
    main()
