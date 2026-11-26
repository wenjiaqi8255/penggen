"""一键开播：OBS + 音乐 + 捧哏。用法：uv run launch.py [--no-obs] [--no-music]"""
import argparse
import asyncio
import time

from src.config_loader import ConfigLoader
from src.launcher import build_chrome_command, build_commands, run_commands
from main import AssistantApp


def main_cli():
    parser = argparse.ArgumentParser(description="一键开播")
    parser.add_argument("--no-obs", action="store_true", help="不启动 OBS")
    parser.add_argument("--no-music", action="store_true", help="不启动音乐")
    args = parser.parse_args()

    config = ConfigLoader()

    # attach 模式：先拉起带调试端口的 Chrome（独立 profile，登录持久化）
    chrome_cmd = build_chrome_command(config.get('browser', {}) or {}, config.live_url)
    if chrome_cmd:
        print(f"🚀 {chrome_cmd}")
        run_commands([chrome_cmd])
        time.sleep(3)  # 等 Chrome 就绪，penggen 会自动 attach

    cmds = build_commands(config.get("launcher", {}),
                          obs=not args.no_obs, music=not args.no_music)
    for cmd in cmds:
        print(f"🚀 {cmd}")
    run_commands(cmds)
    print("✅ 外围应用已启动，启动捧哏…（如未登录会在浏览器里提示登录）")

    app = AssistantApp()
    try:
        asyncio.run(app.run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main_cli()
