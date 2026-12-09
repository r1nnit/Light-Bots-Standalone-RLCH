# Light Bots Standalone

For **RL Career Hub** on slower PCs, where the bots fall behind the game and play late or hardly at all.
Works with **any launcher or mod**: the normal game, **RLCareer Overhaul**, **RL Career+**, **RLC Hub Addon Manager**, and others that start matches the game's way.

By r1nnit · MIT license · for RL Career Hub (built and tested on 0.2.0-beta.37; the installer checks each install) · manager and player careers

> Using RLC Hub Addon Manager? You can use the addon version, [Light Bots](https://github.com/r1nnit/Light-Bots-RLCH-ADDON), instead. Having both installed is fine: a bot never goes through Light Bots twice.

## Why bots fall behind
RLBot sends every bot the game state up to 120 times a second, and many bots a ball prediction of about 120 KB up to 120 times a second too (RLCareer Overhaul's bot styles turn that on for every bot). A fast PC keeps up. On a slow one the bots can't read it all, RLBot's queue to them fills up ("outbound message queue is full" in the match log) and the bots end up playing on an old picture of the game.

## What it does
Every bot car runs through a small, fast relay, started with the game's own Python:
- It reads everything RLBot sends as fast as it comes, so RLBot's queue never fills.
- If a bot is still busy with an older game state, it gets the newest one next, not the backlog, so it always acts on the game as it is now.
- Ball predictions go through 30 or 60 times a second (see Settings), always the newest one. Bots look the ball up by game time, so that's plenty.
- Everything else goes through whole and in order. Everything the bots send goes to RLBot untouched.

The bots themselves, their strength and their settings are not changed. Training drills and free play are left alone.

## Install
1. Download **Light-Bots-Standalone-vX.Y.Z.zip** from the [latest release](../../releases/latest) and unzip it anywhere.
2. Double-click **Install or update Light Bots.bat**.

The installer finds RL Career Hub's own Python, both the normal install and the RLC Hub Addon Manager copy if you have it, and adds 3 files to its `resources\python\Lib\site-packages` folder: `light_bots.pth`, `light_bots_hook.py` and `light_bots_lite.py`. No game file is changed. It then checks the hook loads and prints what it did.

If RL Career Hub is installed somewhere else, drag its folder onto the .bat file.

It works from the next match, however you start it.

## Update from an older version
1. Download the new **Light-Bots-Standalone-vX.Y.Z.zip** from the [latest release](../../releases/latest) and unzip it (you can delete the old unzipped folder).
2. Double-click **Install or update Light Bots.bat** in the new folder. It replaces the old files. Your settings are kept.

**After an RL Career Hub update**, run it again too: the game's update replaces its Python folder.

## Uninstall
Double-click **Uninstall Light Bots.bat**. It removes the 3 files and matches start exactly as before.
Your settings and log stay in `%APPDATA%\Light Bots`. Delete that folder to remove them too.

## Settings
`%APPDATA%\Light Bots\settings.json` (paste `%APPDATA%\Light Bots` into File Explorer's address bar):
```
{ "enabled": true, "predictions": "auto" }
```
- **predictions**: `"auto"` (default: 60 a second when RLCareer Overhaul's bot styles are installed, since they use ball predictions, otherwise 30), `30`, `60`, or `"all"`.
- **enabled**: `false` turns it off without uninstalling.

Changes apply from the next match.

## Checking it
`%APPDATA%\Light Bots\light-bots.log` shows each match, which bots went through Light Bots, and per bot how many game states were skipped as stale and how many ball predictions were sent.

## How it works
Python reads `.pth` files in its `site-packages` folder every time it starts (RL Career Hub's Python has this turned on in its `python312._pth`). `light_bots.pth` loads `light_bots_hook.py`, which does nothing until RLBot's Python interface is loaded. It then wraps the single point where every match configuration is sent to RLBotServer (`SocketRelay.start_match`), whichever launcher or mod built the match, and points each bot car's start command at `light_bots_lite.py`. That relay starts the bot's own command, from the bot's own folder, with the bot's own settings.

Left alone: humans, Psyonix bots, training drills and free play, bots already going through Light Bots, and any car where something goes wrong. If anything fails, the match starts exactly as it was built. Hivemind bots keep their one shared process.

## What it can't fix
Rocket League itself running slowly (low frame rate), or the game taking long to start. Those are the game and the PC.
