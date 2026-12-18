# Draft issue for ifBars/S1DedicatedServers

**Title:** Server page-faults after `shutdown` under Wine (Mono, v1.1.7): crash in player-manager teardown after the save

---

### Summary

On Linux under Wine, the `shutdown` console command saves correctly. About 0.5 s after the save, the process crashes with an unhandled page fault while the server is disconnecting its loopback player. This happened on every shutdown I tried. Saves are not lost. But the process never exits cleanly, and with Wine's default settings it hangs in `winedbg` until it is killed.

### Environment

- DedicatedServerMod **v1.1.7**, `DedicatedServerMod_Mono_Server.dll`
- MelonLoader **v0.7.2** Open-Beta (`OS: Wine/Proton 11.0`, `Game Type: MonoBleedingEdge`, `Runtime Type: net35`)
- Schedule I **0.4.7f12 Alternate** (Steam branch `alternate`, build id 25796351), Unity 2022.3.62f2
- **wine-11.0** (stable), 64-bit prefix, `vcrun2019`, running under `xvfb-run -a` in a Debian 13 container (`cubecoders/ampbase:wine-stable`)
- `WINEDLLOVERRIDES=version=n,b;steam_api64=n,b;steamclient64=n,b;tier0_s64=n,b;vstdlib_s64=n,b;steamclient=n,b;tier0_s=n,b;vstdlib_s=n,b`
- Fresh save (`UserData/DedicatedServerSave` created from DefaultSave); no players had joined, only the loopback client

### Launch command

```
xvfb-run -a wine "Schedule I.exe" -batchmode -nographics -logFile - --dedicated-server --stdio-console --melonloader.hideconsole \
  --require-auth --steam-gs-anonymous --server-name "Test" --max-players 16 \
  --messaging-backend steam_networking_sockets --auth-provider steam_game_server --target-framerate 60
```

Manual runs with only `-batchmode -nographics -logFile - --dedicated-server --stdio-console --melonloader.hideconsole` also hang after `shutdown` with the same last log line. I didn't capture their Wine output.

### Steps to reproduce

1. Start the server with the command above and wait for `=== DEDICATED SERVER READY (orchestrator) ===`.
2. Type `shutdown` on stdin.

### Expected

The final save completes, then the process exits with code 0.

### Actual

The save completes, then the process page-faults during the player-manager shutdown.

MelonLoader log (last lines; nothing is logged after them):

```
[02:22:23.377] [DedicatedServerHost] === Server Shutdown Initiated: Server is shutting down ===
[02:22:23.380] [DedicatedServerHost] Starting manual save: server_shutdown
[02:22:23.591] [DedicatedServerHost] Save completed: server_shutdown (elapsed: 0.2s)
[02:22:23.592] [DedicatedServerHost] Notifying server mods of shutdown...
[02:22:24.113] [DedicatedServerHost] Sleep system shutdown
[02:22:24.113] [DedicatedServerHost] Game system manager shutdown
[02:22:24.113] [DedicatedServerHost] Persistence manager shutdown
[02:22:24.116] [DedicatedServerHost] Shutting down player manager - 1 players to disconnect
```

Wine output:

```
wine: Unhandled page fault on read access to FFFFFFFFFFFFFFFF at address 00006FFFFEE26213 (thread 0024), starting debugger...
```

Both runs where I captured the Wine output show the same faulting address. With Wine's default settings, `winedbg --auto` attaches and the process never exits. With `winedbg.exe=d` added to `WINEDLLOVERRIDES`, the process ends about 10 s after `shutdown`, but still by crashing.

### Notes

- The last log line is "Shutting down player manager - 1 players to disconnect", and the one connected player is the dedicated-server loopback client. So the fault appears to be in disconnecting the loopback client, or in the network/FishNet teardown right after it.
- The Docker `run.sh` in the release kills the game on SIGTERM, so this crash may not be visible there.
- I haven't tested IL2CPP or Windows yet. I'll add results if that would help.
- Happy to run a build with extra logging, or to capture a `winedbg` backtrace, if that would help.
