"""Light Bots Standalone (r1nnit) - the hook.

Loaded by light_bots.pth every time the game's Python starts. On its own it does nothing: it only waits for
RLBot's Python interface (rlbot.interface) to be imported. When that happens it wraps SocketRelay.start_match,
the one place every match configuration passes on its way to RLBotServer - whichever launcher, mod or script
built it (the game's start_match.py, RLCareer Overhaul, RL Career+, RLC Hub Addon Manager, ...).

There, each bot car's run_command is pointed at light_bots_lite.py, which starts the bot's own command, from the
bot's own folder, and sits between it and RLBot (see that file). Nothing else in the match is changed. Left alone:
human and Psyonix cars, free play and training drills (matches with scripts), bots already going through Light
Bots (the RLC Hub Addon Manager version), and any car where something goes wrong. Any error here leaves the match
exactly as it was built.

Settings: %APPDATA%\\Light Bots\\settings.json - written with defaults by the installer:
  "enabled":      true / false
  "predictions":  "auto" (60 with RLCareer Overhaul's bot styles installed, else 30), 30, 60, or "all"
The log: %APPDATA%\\Light Bots\\light-bots.log. Setting the environment variable LIGHT_BOTS=off turns it off too.
"""

import sys

VERSION = "1.1.2"
_DONE = False


def _settings_dir():
    import os
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    return os.path.join(base, "Light Bots")


def _load_settings():
    import json
    import os
    s = {"enabled": True, "predictions": "auto"}
    try:
        with open(os.path.join(_settings_dir(), "settings.json"), encoding="utf-8-sig") as f:
            got = json.load(f)
        if isinstance(got, dict):
            s.update(got)
    except (OSError, ValueError):
        pass
    if str(os.environ.get("LIGHT_BOTS", "")).lower() in ("0", "off", "false", "no"):
        s["enabled"] = False
    return s


def _overhaul_styles(python_dir):
    """RLCareer Overhaul's bot styles are installed in the game's bots (they need ball predictions)."""
    import os
    rlbot_dir = os.path.join(os.path.dirname(python_dir), "rlbot")
    for rel in (("nexto", "v5", "bot.py"), ("ripple", "ripple_strength.py")):
        try:
            with open(os.path.join(rlbot_dir, *rel), encoding="utf-8", errors="replace") as f:
                if "RLCareer Overhaul bot styles" in f.read():
                    return True
        except OSError:
            pass
    return False


def _rate(setting, python_dir):
    v = str(setting).strip().lower()
    if v in ("all", "0", "none", "every"):
        return 0, "all"
    if v in ("30", "60"):
        return int(v), v
    if _overhaul_styles(python_dir):
        return 60, "60 (auto: RLCareer Overhaul bot styles found)"
    return 30, "30 (auto)"


def _already_light(run_command):
    """A command that already starts a Light Bots relay - plain, or base64-wrapped as launchers write them."""
    import base64
    import re
    text = run_command or ""
    for _ in range(3):
        if "light_bots_lite" in text or ("lite.py" in text and "light-bots" in text):
            return True
        found = re.findall(r"b64decode\(['\"]([A-Za-z0-9+/=]+)['\"]\)", text)
        if not found:
            return False
        decoded = []
        for b in found:
            try:
                decoded.append(base64.b64decode(b).decode("utf-8", "replace"))
            except Exception:
                pass
        text = "\n".join(decoded)
    return False


def _python_command(python_dir, argv):
    """How the game itself starts Python scripts from a bot toml: from the Python folder, arguments in base64, so
    no path needs quoting (hub setup/bot-command.js)."""
    import base64
    import json
    code = "\n".join([
        "import base64,json,os,runpy,sys",
        "sys.argv=json.loads(base64.b64decode('" + base64.b64encode(json.dumps(argv).encode()).decode() + "'))",
        "sys.path.insert(0,os.path.dirname(sys.argv[0]))",
        "runpy.run_path(sys.argv[0],run_name=\"__main__\")",
    ])
    return ".\\python.exe -c \"import base64;exec(base64.b64decode('" + base64.b64encode(code.encode()).decode() + "'))\""


def _locked(path, fn):
    """Run fn() holding <path>.lock - the same lock the relays take for each line they write to the log."""
    import os
    try:
        lf = open(path + ".lock", "a+b")
    except OSError:
        return fn()
    locked = False
    try:
        try:
            if os.name == "nt":
                import msvcrt
                lf.seek(0)
                msvcrt.locking(lf.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            locked = True
        except OSError:
            pass
        return fn()
    finally:
        if locked:
            try:
                if os.name == "nt":
                    import msvcrt
                    lf.seek(0)
                    msvcrt.locking(lf.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(lf.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        lf.close()


def _log(line):
    import os
    import time
    try:
        d = _settings_dir()
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, "light-bots.log")

        def write():
            try:
                if os.path.getsize(f) > 400 * 1024:
                    with open(f, "rb") as h:
                        keep = h.read()[-200 * 1024:]
                    with open(f, "wb") as h:
                        h.write(keep[keep.find(b"\n") + 1:])
            except OSError:
                pass
            with open(f, "ab") as h:
                h.write((time.strftime("%H:%M:%S ") + line + "\n").encode("utf-8"))
        _locked(f, write)
    except OSError:
        pass


def _pc():
    """CPU threads, memory and how busy the PC is as the match starts - for reading the per-bot numbers."""
    import os
    parts = [f"{os.cpu_count() or '?'} CPU threads"]
    try:
        import psutil
        mem = psutil.virtual_memory()
        parts.append(f"{mem.total / 2**30:.0f} GB RAM ({mem.available / 2**30:.1f} GB free)")
        parts.append(f"CPU {psutil.cpu_percent(interval=0.2):.0f}% busy")
    except Exception:
        pass
    return ", ".join(parts)


def lighten(config, flat):
    """Point each bot car of a MatchConfiguration at the relay. Returns how many cars were changed."""
    import json
    import os
    import time
    s = _load_settings()
    if not s.get("enabled", True):
        return 0
    if getattr(config, "freeplay", False) or list(getattr(config, "script_configurations", None) or []):
        return 0
    python_dir = os.path.dirname(os.path.abspath(sys.executable))
    lite = os.path.join(os.path.dirname(os.path.abspath(__file__)), "light_bots_lite.py")
    if not os.path.isfile(os.path.join(python_dir, "python.exe")) or not os.path.isfile(lite):
        return 0
    rate, rate_text = _rate(s.get("predictions", "auto"), python_dir)
    run_dir = os.path.join(_settings_dir(), "run")
    os.makedirs(run_dir, exist_ok=True)
    for name in os.listdir(run_dir):
        if name.startswith("car-") and name.endswith(".json"):
            try:
                os.remove(os.path.join(run_dir, name))
            except OSError:
                pass
    log_file = os.path.join(_settings_dir(), "light-bots.log")
    players = list(getattr(config, "player_configurations", None) or [])
    _log(f"=== {time.strftime('%Y-%m-%d')} match with {len(players)} cars, ball predictions {rate_text} a second "
         f"(Light Bots Standalone {VERSION}, {python_dir}) ===")
    _log("PC: " + _pc())
    done = 0
    hiveminds = {}        # a hivemind's cars must keep one shared run_command: one relay for the group
    for i, pc in enumerate(players):
        bot = getattr(pc, "variety", None)
        if not isinstance(bot, flat.CustomBot):
            continue
        try:
            cmd, root = bot.run_command, bot.root_dir
            if not cmd or not root:
                continue
            if _already_light(cmd):
                _log(f"car {i} {bot.name}: already going through Light Bots - left as it is")
                continue
            side = "Orange" if getattr(pc, "team", 0) == 1 else "Blue"
            hive = (cmd, root, bot.agent_id, getattr(pc, "team", 0)) if getattr(bot, "hivemind", False) else None
            if hive is not None and hive in hiveminds:
                bot.run_command, bot.root_dir = hiveminds[hive]
                done += 1
                continue
            label = f"{side} {bot.name or 'bot ' + str(i + 1)}" + (" (hivemind)" if hive is not None else "")
            cfg_file = os.path.join(run_dir, f"car-{i}.json")
            with open(cfg_file, "w", encoding="utf-8") as f:
                json.dump({"cmd": cmd, "cwd": root, "label": label, "team": getattr(pc, "team", 0),
                           "name": bot.name, "predictions": rate, "log": log_file}, f, indent=1)
            bot.run_command = _python_command(python_dir, [lite, cfg_file])
            bot.root_dir = python_dir
            if hive is not None:
                hiveminds[hive] = (bot.run_command, bot.root_dir)
            done += 1
        except Exception as exc:          # that car stays as it was
            _log(f"car {i}: left as it was ({exc!r})")
    _log(f"{done} bot(s) lightened")
    return done


def _wrap(module):
    relay = getattr(module, "SocketRelay", None)
    start = getattr(relay, "start_match", None)
    if start is None or getattr(start, "_light_bots", False):
        return

    def start_match(self, match_config, *args, **kwargs):
        try:
            from rlbot import flat
            if isinstance(match_config, flat.MatchConfiguration):
                lighten(match_config, flat)
        except Exception as exc:
            _log(f"left the match as it was ({exc!r})")
        return start(self, match_config, *args, **kwargs)

    start_match._light_bots = True
    start_match.__wrapped__ = start
    start_match.__doc__ = start.__doc__
    relay.start_match = start_match


class _Finder:
    """Waits for rlbot.interface to load, then wraps it. Every other import goes on as usual."""

    @staticmethod
    def find_spec(name, path=None, target=None):
        if name != "rlbot.interface":
            return None
        from importlib.machinery import PathFinder
        spec = PathFinder.find_spec(name, path)
        if spec is None or spec.loader is None or not hasattr(spec.loader, "exec_module"):
            return spec
        loader = spec.loader
        run = loader.exec_module

        def exec_module(module):
            run(module)
            try:
                _wrap(module)
            except Exception as exc:
                _log(f"could not attach ({exc!r})")

        loader.exec_module = exec_module
        return spec


def install():
    global _DONE
    if _DONE:
        return
    _DONE = True
    if "rlbot.interface" in sys.modules:
        _wrap(sys.modules["rlbot.interface"])
    else:
        sys.meta_path.insert(0, _Finder)


try:
    install()
except Exception:      # never stop Python from starting
    pass
