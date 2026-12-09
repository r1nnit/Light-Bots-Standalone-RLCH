"""Light Bots Standalone (r1nnit) - installer / uninstaller. Run by the .bat files with the game's own Python.

    python install.py [--uninstall] [folder ...]

Finds RL Career Hub's own Python - the normal install and the RLC Hub Addon Manager copy, plus any folder given
(an RL Career Hub folder, its resources folder or its python folder) - and adds or removes three files in its
Lib\\site-packages: light_bots.pth, light_bots_hook.py and light_bots_lite.py. No other file is touched.
Settings and the log are in %APPDATA%\\Light Bots.
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ("light_bots.pth", "light_bots_hook.py", "light_bots_lite.py")
SETTINGS = {
    "enabled": True,
    "predictions": "auto",
    "_help": "predictions: \"auto\" (60 with RLCareer Overhaul's bot styles installed, else 30), 30, 60 or \"all\". "
             "enabled: true or false. Changes apply from the next match.",
}


def documents():
    try:
        import ctypes
        from ctypes import wintypes
        guid = ctypes.c_byte * 16
        # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}: follows OneDrive and moved folders.
        fid = guid(*bytes.fromhex("D09AD3FD8F23AF46ADB46C85480369C7"))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(fid), 0, None, ctypes.byref(out)) == 0:
            path = out.value
            ctypes.windll.ole32.CoTaskMemFree(out)
            return path
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def python_dir_of(folder):
    """The game's python folder from an RL Career Hub folder, its resources folder or the python folder itself."""
    for cand in (folder, os.path.join(folder, "python"), os.path.join(folder, "resources", "python")):
        if os.path.isfile(os.path.join(cand, "python.exe")) and os.path.isdir(os.path.join(cand, "Lib", "site-packages")):
            return os.path.normpath(cand)
    return None


def targets(extra):
    found = []
    cands = list(extra)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        cands.append(os.path.join(local, "Programs", "RL Career Hub"))
    cands.append(os.path.join(documents(), "RLC Hub Addon Manager", "RL Career Hub"))
    cands.append(os.path.dirname(os.path.abspath(sys.executable)))
    for c in cands:
        d = python_dir_of(c)
        if d and os.path.normcase(d) not in (os.path.normcase(x) for x in found):
            found.append(d)
    return found


def site_enabled(pydir):
    """The embeddable Python only reads .pth files when its ._pth file says 'import site'."""
    pths = [f for f in os.listdir(pydir) if f.lower().endswith("._pth")]
    if not pths:
        return True
    for f in pths:
        with open(os.path.join(pydir, f), encoding="utf-8", errors="replace") as h:
            if any(line.strip() == "import site" for line in h):
                return True
    return False


def check(pydir):
    """Start that Python the way the game does and ask whether the hook loaded."""
    try:
        out = subprocess.run([os.path.join(pydir, "python.exe"), "-c",
                              "import sys;m=sys.modules.get('light_bots_hook');print(m.VERSION if m else 'not loaded')"],
                             capture_output=True, text=True, timeout=60, cwd=pydir)
        return (out.stdout or out.stderr).strip().splitlines()[-1] if (out.stdout or out.stderr).strip() else "no answer"
    except Exception as exc:
        return f"could not run ({exc!r})"


def install(pydir):
    site = os.path.join(pydir, "Lib", "site-packages")
    if not os.path.isdir(os.path.join(site, "rlbot")):
        return "skipped: RLBot's Python library is not installed here (run RL Career Hub's setup first)"
    if not site_enabled(pydir):
        return "skipped: this Python does not read .pth files (its ._pth file has no 'import site')"
    for f in FILES:
        tmp = os.path.join(site, f + ".new")
        shutil.copyfile(os.path.join(HERE, f), tmp)
        os.replace(tmp, os.path.join(site, f))
    got = check(pydir)
    return f"installed, hook {got}" if got[:1].isdigit() else f"files copied but the hook did not load: {got}"


def uninstall(pydir):
    site = os.path.join(pydir, "Lib", "site-packages")
    removed = 0
    for f in FILES:
        p = os.path.join(site, f)
        if os.path.exists(p):
            os.remove(p)
            removed += 1
    cache = os.path.join(site, "__pycache__")
    if os.path.isdir(cache):
        for f in os.listdir(cache):
            if f.startswith(("light_bots_hook.", "light_bots_lite.")):
                try:
                    os.remove(os.path.join(cache, f))
                except OSError:
                    pass
    return f"removed {removed} file(s)" if removed else "was not installed here"


def main():
    args = [a for a in sys.argv[1:] if a]
    removing = "--uninstall" in args
    extra = [a.strip('"') for a in args if not a.startswith("--")]
    print()
    print("  Light Bots Standalone by r1nnit - " + ("uninstall" if removing else "install / update"))
    print()
    found = targets(extra)
    if not found:
        print("  RL Career Hub's Python was not found. Drag your RL Career Hub folder onto this .bat file.")
        return 1
    ok = 0
    failed = 0
    for d in found:
        try:
            result = uninstall(d) if removing else install(d)
        except PermissionError:
            result = "failed: no permission to write here. Run the .bat as administrator (right-click it, Run as administrator)."
        except OSError as exc:
            result = f"failed: {exc}"
        good = result.startswith(("installed", "removed", "was not"))
        ok += good
        failed += not good and not result.startswith("skipped")
        print(f"  {d}\n    -> {result}\n")
    sdir = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Light Bots")
    if not removing:
        os.makedirs(sdir, exist_ok=True)
        sfile = os.path.join(sdir, "settings.json")
        if not os.path.exists(sfile):
            with open(sfile, "w", encoding="utf-8") as h:
                json.dump(SETTINGS, h, indent=2)
        print(f"  Settings: {sfile}")
        print(f"  Log:      {os.path.join(sdir, 'light-bots.log')}")
        print("  Works from the next match, whichever launcher or mod starts it.")
    else:
        print(f"  Your settings and log were kept in {sdir} (delete that folder to remove them too).")
    print()
    if removing:
        verdict = "Light Bots is uninstalled. Matches start exactly as before." if ok and not failed else \
                  "Something went wrong - see above. Close RL Career Hub and try again."
    elif ok and not failed:
        verdict = f"SUCCESS: Light Bots is installed and working ({ok} RL Career Hub install{'s' if ok > 1 else ''})."
    elif ok:
        verdict = f"Light Bots is installed in {ok} place(s), but not everywhere - see above."
    else:
        verdict = "Light Bots was NOT installed - see above."
    line = "=" * (len(verdict) + 4)
    print("  " + line + "\n    " + verdict + "\n  " + line)
    return 0 if ok and not failed else 1


if __name__ == "__main__":
    sys.exit(main())
