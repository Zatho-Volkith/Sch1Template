# Spike notes — Schedule I under Wine in cubecoders/ampbase:wine-stable

## Environment (mini PC "games", 2026-12-18)
- Image `cubecoders/ampbase:wine-stable`: Debian 13, wine-11.0, xvfb-run, cabextract, wget, curl, unzip. **No winetricks** (download it, as `aska` does).
- SteamCMD runs inside the image; anonymous app 1007 (Windows) gives steamclient(64), tier0_s(64), vstdlib_s(64), steamwebrtc(64) at the top of the install dir. `steam_api64.dll` ships with the game.

## From the S1DS v1.1.7 server DLL (strings) — the online docs pages return 404
- CLI flags: `--server-name --server-password --max-players --messaging-backend --auth-provider --require-auth --steam-gs-anonymous --target-framerate --stdio-console --dedicated-server` (and more: tcp console, mod verification, debug/verbose).
- **No CLI flag for the port.** Port is `serverPort` in `UserData/server_config.toml` (other keys nearby: serverDescription, maxPlayers, serverPassword, publicListingEnabled). Save path: `saveGamePath`, empty = `UserData/DedicatedServerSave`.
- messaging backend values: `fishnet_rpc`, `steam_networking_sockets` (aliases exist). auth provider: `none`, `steam_game_server`, `steam_web_api`.
- Ready line: `=== DEDICATED SERVER READY (orchestrator) ===`
- Join: `Player joined: {0} (ClientId {1})`; leave: `Player left: ...`
- Quit warning: "Application is quitting. Use the shutdown command to complete a final save before teardown." → Stop must send `shutdown`.

## Still to prove by running (needs owner's Steam login)
- stdin reaches the game under xvfb-run + wine; `shutdown` saves and exits; save duration.
- Whether a pre-written partial `server_config.toml` (only `serverPort`) is accepted and filled with defaults.
