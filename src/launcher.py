import os
import socket
import subprocess


def build_commands(cfg: dict, obs: bool = True, music: bool = True) -> list[str]:
    cmds = []
    if obs and cfg.get("obs", True) and cfg.get("obs_app_name"):
        cmds.append(f'open -a "{cfg["obs_app_name"]}"')
    if music and cfg.get("music_command"):
        cmds.append(cfg["music_command"])
    return cmds


def run_commands(cmds: list[str]):
    for cmd in cmds:
        subprocess.run(cmd, shell=True, check=False)


def port_open(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) == 0


def build_chrome_command(browser_cfg: dict, url: str) -> str | None:
    """attach 模式且调试端口未开时，返回拉起独立 profile Chrome 的命令；否则 None。"""
    if browser_cfg.get("mode") != "attach":
        return None
    port = int(browser_cfg.get("cdp_port", 9222))
    if port_open(port):
        return None
    profile = os.path.expanduser(
        browser_cfg.get("chrome_profile", "~/.penggen/chrome-profile"))
    return (f'open -na "Google Chrome" --args --remote-debugging-port={port} '
            f'--user-data-dir="{profile}" "{url}"')
