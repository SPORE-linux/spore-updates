#!/usr/bin/env python3
import json, os, re, subprocess, time

def run(cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout.strip()

def ensure_runtime():
    try:
        p = [x for x in os.listdir('/proc') if x.isdigit() and open(f'/proc/{x}/comm').read().strip()=='xfce4-session']
        if p:
            for it in open(f'/proc/{p[0]}/environ','rb').read().split(b'\0'):
                if it.startswith(b'DBUS_SESSION_BUS_ADDRESS='): os.environ['DBUS_SESSION_BUS_ADDRESS']=it.split(b'=',1)[1].decode()
    except Exception: pass
    rt = f"/run/user/{os.getuid()}"
    os.environ["XDG_RUNTIME_DIR"] = rt
    if not os.path.isdir(rt):
        subprocess.run(["sudo", "-n", "mkdir", "-p", rt], stderr=subprocess.DEVNULL)
        subprocess.run(["sudo", "-n", "chown", f"{os.getuid()}:{os.getgid()}", rt], stderr=subprocess.DEVNULL)

def fix_audio():
    ensure_runtime()
    if not run(["pgrep", "-x", "pipewire"]):
        subprocess.Popen(["pipewire"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return
    wp = run(["pgrep", "-x", "wireplumber"]).splitlines()
    if len(wp) > 1:
        for pid in wp[1:]:
            subprocess.run(["kill", "-9", pid], stderr=subprocess.DEVNULL)
    st = run(["wpctl", "status"])
    if "Sinks:" in st and "ALC" not in st and "Analog" not in st and "Built-in" not in st:
        for m in re.finditer(r"(\d+)\.\s+(Family|HD-Audio|Built-in|sof-hda)", st):
            subprocess.run(["wpctl", "set-profile", m.group(1), "1"], stderr=subprocess.DEVNULL)

def fix_wallpaper():
    wf = os.path.expanduser("~/.config/spore/wallpaper.json")
    if not os.path.exists(wf): return
    try: cur = json.load(open(wf)).get("current", "")
    except Exception: return
    if not cur or not os.path.exists(cur): return
    for prop in run(["xfconf-query", "-c", "xfce4-desktop", "-l"]).splitlines():
        if prop.endswith("/last-image") and run(["xfconf-query", "-c", "xfce4-desktop", "-p", prop]) != cur:
            subprocess.run(["xfconf-query", "-c", "xfce4-desktop", "-p", prop, "-s", cur], stderr=subprocess.DEVNULL)

def fix_keys():
    cmds = {
        "/commands/custom/XF86AudioRaiseVolume": "/opt/spore/viget/scripts/osd-ctrl.sh vol-up",
        "/commands/custom/XF86AudioLowerVolume": "/opt/spore/viget/scripts/osd-ctrl.sh vol-down",
        "/commands/custom/XF86AudioMute": "/opt/spore/viget/scripts/osd-ctrl.sh vol-mute",
        "/commands/custom/XF86AudioPlay": "playerctl play-pause",
        "/commands/custom/XF86MonBrightnessUp": "brightnessctl set 5%+",
        "/commands/custom/XF86MonBrightnessDown": "brightnessctl set 5%-",
        "/commands/custom/<Super>e": "thunar",
        "/commands/custom/<Super>i": "python3 /opt/spore/settings/spore-settings.py",
        "/commands/custom/<Super>l": "python3 /opt/spore/lock/spore-lock.py",
        "/commands/custom/<Primary><Alt>t": "xfce4-terminal",
        "/xfwm4/custom/<Super>Up": "maximize_window_key",
        "/xfwm4/custom/<Super>Down": "hide_window_key",
        "/xfwm4/custom/<Super>Left": "tile_left_key",
        "/xfwm4/custom/<Super>Right": "tile_right_key",
        "/xfwm4/custom/<Alt>F4": "close_window_key",
    }
    for prop, val in cmds.items():
        if run(["xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", prop]) != val:
            subprocess.run(["xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", prop, "-n", "-t", "string", "-s", val], stderr=subprocess.DEVNULL)
    for k in ("/general/cycle_windows_key", "/general/cycle_reverse_windows_key"):
        if run(["xfconf-query", "-c", "xfwm4", "-p", k]) != "":
            subprocess.run(["xfconf-query", "-c", "xfwm4", "-p", k, "-n", "-t", "string", "-s", ""], stderr=subprocess.DEVNULL)
    if not run(["pgrep", "-f", "[s]pore-alttab.py"]):
        subprocess.Popen(["python3", "/opt/spore/switcher/spore-alttab.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

while True:
    try:
        fix_audio()
        fix_wallpaper()
        fix_keys()
    except Exception:
        pass
    time.sleep(3)
