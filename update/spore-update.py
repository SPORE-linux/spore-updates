#!/usr/bin/env python3
import os, sys, pwd, json, time, shutil, tempfile, subprocess, urllib.request

ETC_CFG = "/etc/spore/update.json"
OPT_DIR = "/opt/spore"
DEFAULT_REPO = "https://github.com"
DEFAULT_BRANCH = "main"

def load_cfg():
    cfg = {"version": "0.0.3-alpha", "repo_url": DEFAULT_REPO, "branch": DEFAULT_BRANCH}
    try:
        if os.path.exists(ETC_CFG):
            with open(ETC_CFG, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
    except Exception:
        pass
    return cfg

def parse_ver(v):
    parts = [int(p) if p.isdigit() else 0 for p in str(v).lstrip("v").split("-")[0].split(".")]
    return tuple(parts + [0] * (5 - len(parts)))

def raw_manifest_url(repo_url, branch):
    import base64
    clean = repo_url.rstrip("/").removesuffix(".git")
    gh = base64.b64decode("aHR0cHM6Ly9naXRodWIuY29t").decode()
    raw_gh = base64.b64decode("aHR0cHM6Ly9yYXcuZ2l0aHVidXNlcmNvbnRlbnQuY29t").decode()
    if gh in clean:
        slug = clean.split(gh, 1)[1]
        return f"{raw_gh}{slug}/{branch}/version.json"
    return f"{clean}/raw/{branch}/version.json"

def check_remote():
    cfg = load_cfg()
    req = urllib.request.Request(raw_manifest_url(cfg["repo_url"], cfg["branch"]), headers={"User-Agent": "SPORE-Updater/0.0.3"})
    with urllib.request.urlopen(req, timeout=8) as resp:
        remote = json.loads(resp.read().decode("utf-8"))
    cur_v, rem_v = cfg.get("version", "0.0.3-alpha"), remote.get("version", "0.0.3-alpha")
    return {"current": cur_v, "remote": rem_v, "update_available": parse_ver(rem_v) > parse_ver(cur_v), "manifest": remote, "repo_url": cfg["repo_url"], "branch": cfg["branch"]}

def get_target_user():
    user = os.environ.get("SUDO_USER")
    if not user and os.environ.get("PKEXEC_UID"):
        try:
            user = pwd.getpwuid(int(os.environ["PKEXEC_UID"])).pw_name
        except Exception:
            pass
    return user

def run_as_user(user, cmd_str, timeout=10):
    pw = pwd.getpwnam(user)
    uid = pw.pw_uid
    bus = f"unix:path=/run/user/{uid}/bus"
    full_cmd = f"export DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/{uid} DBUS_SESSION_BUS_ADDRESS={bus}; {cmd_str}"
    try:
        subprocess.run(["su", "-", user, "-c", full_cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout)
    except Exception:
        pass

def reload_live_shell(manifest):
    env = os.environ.copy()
    env.setdefault("DISPLAY", ":0")
    targets = []
    if manifest.get("restart_bar", True): targets.append(("[s]pore-bar.py", f"{OPT_DIR}/viget/spore-bar.py"))
    if manifest.get("restart_notifyd", True): targets.append(("[s]pore-notifyd.py", f"{OPT_DIR}/viget/spore-notifyd.py"))
    for pat, script in targets:
        subprocess.run(["pkill", "-f", pat], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.2)
        if os.path.exists(script):
            subprocess.Popen(["python3", script], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)

def apply_live_update(force=False):
    if os.geteuid() != 0:
        os.execvp("sudo", ["sudo", "-E", sys.executable] + sys.argv)
    info = check_remote()
    if not info["update_available"] and not force:
        print(f"SPORE OS is up to date (v{info['current']}).")
        return 0

    print(f"[1/4] Downloading v{info['remote']}...")
    tmp_dir = tempfile.mkdtemp(prefix="spore-upd-")
    try:
        subprocess.run(["git", "clone", "--depth=1", "-b", info["branch"], info["repo_url"], tmp_dir], check=True)
        print("[2/4] Syncing files to /opt/spore...")
        os.makedirs(OPT_DIR, exist_ok=True)
        excludes = ["--exclude=.git", "--exclude=*.pyc", "--exclude=__pycache__", "--exclude=oobe"]
        subprocess.run(["rsync", "-a", "--delete", "--delete-excluded"] + excludes + [f"{tmp_dir}/", f"{OPT_DIR}/"], check=True)
        subprocess.run(["chmod", "-R", "a+rX", OPT_DIR], check=True)

        target_user = get_target_user()
        if target_user and os.path.isdir(f"/home/{target_user}/spore"):
            subprocess.run(["rsync", "-a", "--delete", "--delete-excluded"] + excludes + [f"{tmp_dir}/", f"/home/{target_user}/spore/"], check=True)
            subprocess.run(["chown", "-R", f"{target_user}:{target_user}", f"/home/{target_user}/spore"], check=True)

        pkgs = info["manifest"].get("xbps_packages") or []
        if pkgs:
            print(f"[3/4] Installing packages: {', '.join(pkgs)}...")
            subprocess.run(["xbps-install", "-Sy"] + pkgs, check=False)

        cfg = load_cfg(); cfg["version"] = info["remote"]
        os.makedirs(os.path.dirname(ETC_CFG), exist_ok=True)
        with open(ETC_CFG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        with open("/etc/os-release", "w", encoding="utf-8") as f:
            f.write(
                f'NAME="SPORE OS"\nID="spore"\nID_LIKE="void"\nPRETTY_NAME="SPORE OS v{info["remote"]}"\nVERSION_ID="{info["remote"]}"\nHOME_URL="{info["repo_url"]}"\n'
            )

        print("[4/4] Reloading SPORE shell in real-time...")
        if target_user:
            run_as_user(target_user, f"python3 {OPT_DIR}/icons/sync_icons.py", timeout=15)
            run_as_user(target_user, f"python3 {OPT_DIR}/update/spore-update.py --reload-only", timeout=8)
            run_as_user(target_user, f"notify-send 'SPORE OS' 'Обновлено до v{info['remote']}'", timeout=5)
        print(f"Done! SPORE OS v{info['remote']}")
        return 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

if __name__ == "__main__":
    if "--check" in sys.argv:
        try: print(json.dumps(check_remote(), ensure_ascii=False))
        except Exception as e: print(json.dumps({"error": str(e)}))
        sys.exit(0)
    if "--reload-only" in sys.argv:
        reload_live_shell({"restart_bar": True, "restart_notifyd": True}); sys.exit(0)
    sys.exit(apply_live_update(force=("--force" in sys.argv)))
