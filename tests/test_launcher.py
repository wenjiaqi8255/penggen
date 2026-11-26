from src.launcher import build_chrome_command, build_commands, port_open

def test_build_commands_full():
    cfg = {"obs": True, "obs_app_name": "OBS", "music_command": "open -a Music"}
    cmds = build_commands(cfg, obs=True, music=True)
    assert cmds == ['open -a "OBS"', "open -a Music"]

def test_build_commands_flags():
    cfg = {"obs": True, "obs_app_name": "OBS", "music_command": "open -a Music"}
    assert build_commands(cfg, obs=False, music=True) == ["open -a Music"]
    assert build_commands(cfg, obs=True, music=False) == ['open -a "OBS"']

def test_build_commands_disabled_in_config():
    cfg = {"obs": False, "music_command": ""}
    assert build_commands(cfg, obs=True, music=True) == []

def test_port_open_true_false():
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.listen(1)
    assert port_open(port) is True
    s.close()
    assert port_open(port) is False

def test_chrome_command_only_for_attach():
    assert build_chrome_command({"mode": "persistent"}, "http://x") is None
    cmd = build_chrome_command({"mode": "attach", "cdp_port": 9999}, "http://x")
    assert cmd is not None
    assert "--remote-debugging-port=9999" in cmd
    assert "http://x" in cmd and "--user-data-dir=" in cmd

def test_chrome_command_skips_when_port_open(monkeypatch):
    monkeypatch.setattr("src.launcher.port_open", lambda p, host="127.0.0.1": True)
    assert build_chrome_command({"mode": "attach"}, "http://x") is None
