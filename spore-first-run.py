#!/usr/bin/env python3
import fcntl, os, subprocess, sys, time, traceback

ROOT = os.path.dirname(os.path.abspath(__file__))
for sub in ("", "settings", "viget"):
    sys.path.insert(0, os.path.join(ROOT, sub) if sub else ROOT)
os.environ["PYTHONPATH"] = ROOT + ":" + os.environ.get("PYTHONPATH", "")

CFG = os.path.expanduser("~/.config/spore")
CACHE = os.path.expanduser("~/.cache/spore")
STAMP = os.path.join(CFG, ".first-run-done")
LOG = os.path.join(CACHE, "first-run.log")
os.makedirs(CFG, exist_ok=True); os.makedirs(CACHE, exist_ok=True)

def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")

def sh(cmd):
    return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0

def wait_session(timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        if sh(["xfconf-query", "-c", "xfwm4", "-l"]) and sh(["pgrep", "-x", "xfwm4"]):
            time.sleep(0.4)
            return True
        time.sleep(0.3)
    return False

def _start_black_curtain():
    code = (
        "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk, Gdk, GLib;"
        "w=Gtk.Window(type=Gtk.WindowType.POPUP); s=Gdk.Screen.get_default(); w.set_default_size(s.get_width(), s.get_height()); w.move(0,0);"
        "w.override_background_color(0, Gdk.RGBA(0,0,0,1)); w.show_all();"
        "GLib.timeout_add(30000, Gtk.main_quit); Gtk.main()"
    )
    env = os.environ.copy(); env.setdefault("DISPLAY", ":0")
    return subprocess.Popen(["python3", "-c", code], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def _sync_saved_wallpaper():
    try:
        from spore_wall import current_wallpaper, set_wallpaper_all
        w = current_wallpaper()
        if w and os.path.exists(w):
            set_wallpaper_all(w)
            log(f"wallpaper synced: {w}")
    except Exception:
        log("wallpaper: " + traceback.format_exc())

def main():
    lock = open("/tmp/spore-first-run.%d.lock" % os.getuid(), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return

    force = "--force" in sys.argv
    already_done = os.path.exists(STAMP) and not force

    if not wait_session():
        log("session not ready - abort")
        return

    # Всегда восстанавливаем актуальные обои из wallpaper.json при старте сессии
    _sync_saved_wallpaper()

    if already_done:
        if not sh(["pgrep", "-f", "spore-bar.py"]):
            env = os.environ.copy(); env.setdefault("DISPLAY", ":0")
            subprocess.Popen(["python3", os.path.join(ROOT, "viget", "spore-bar.py")], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open("/var/log/spore/04-bar.log", "a"), start_new_session=True, close_fds=True)
        return

    log("first-run setup start")
    curtain = _start_black_curtain()

    try:
        import json as _j
        _op = os.path.expanduser("~/.config/spore/oobe.json")
        if os.path.isfile(_op):
            _od = _j.load(open(_op, encoding="utf-8"))
            _c24 = bool(_od.get("time_24h", True))
            for _fn in ("bar-config.json", "lock.json"):
                _fp = os.path.expanduser(f"~/.config/spore/{_fn}")
                _d = _j.load(open(_fp, encoding="utf-8")) if os.path.isfile(_fp) else {}
                _d["clock_24h"] = _c24
                _j.dump(_d, open(_fp, "w", encoding="utf-8"), indent=2)
    except Exception:
        pass

    if not sh(["pgrep", "-x", "xfsettingsd"]):
        subprocess.Popen(["xfsettingsd", "--daemon"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        time.sleep(0.3)

    _sync_saved_wallpaper()

    try:
        from settings_core import apply_profile, apply_cursor_theme, get_app_cfg, save_app_cfg
        cfg = get_app_cfg()
        cfg["_no_desktop_restart"] = True
        apply_profile(cfg, notify_bar=True, silent=True)
        apply_cursor_theme(cfg.get("cursor_theme", "spore"))
        c2 = get_app_cfg(); c2.pop("_no_desktop_restart", None); save_app_cfg(c2)
    except Exception:
        log("apply_profile: " + traceback.format_exc())

    try:
        subprocess.run(["xfdesktop", "--reload"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
        sh(["xfconf-query", "-c", "xfwm4", "-p", "/general/theme", "-s", "Default"])
        time.sleep(0.1)
        sh(["xfconf-query", "-c", "xfwm4", "-p", "/general/theme", "-s", "spore-wm"])
        sh(["xfconf-query", "-c", "xfwm4", "-p", "/general/cycle_windows_key", "-n", "-t", "string", "-s", ""])
        sh(["xfconf-query", "-c", "xfwm4", "-p", "/general/cycle_reverse_windows_key", "-n", "-t", "string", "-s", ""])
    except Exception:
        log("xfwm4: " + traceback.format_exc())

    sh(["spore-picom", "restart"])

    if not sh(["pgrep", "-f", "spore-bar.py"]):
        env = os.environ.copy(); env.setdefault("DISPLAY", ":0")
        subprocess.Popen(["python3", os.path.join(ROOT, "viget", "spore-bar.py")], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open("/var/log/spore/04-bar.log", "a"), start_new_session=True, close_fds=True)

    time.sleep(0.4)
    if curtain:
        try: curtain.terminate()
        except Exception: pass
    open(STAMP, "w").write(time.strftime("%Y-%m-%d %H:%M:%S\n"))
    log("done")

if __name__ == "__main__":
    main()
