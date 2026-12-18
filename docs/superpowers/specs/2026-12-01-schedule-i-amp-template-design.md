# Schedule I — CubeCoders AMP Template — Design

Date: 2026-12-01
Status: approved 2026-12-18 — phase 1 (Linux, owner mini PC) first; CubeCoders not yet asked

## Intent

Build a CubeCoders AMP "Generic module" template that installs and runs a headless
Schedule I server. Two audiences:

1. **The owner's own server** — AMP on a headless Ubuntu Server mini PC. This is the
   first target and the definition of "working".
2. **Public submission** to [CubeCoders/AMPTemplates](https://github.com/CubeCoders/AMPTemplates),
   so it has to meet their rules and pass their tests on Windows and Linux.

## Background (verified in research, 2026-12-01)

- Schedule I (Steam app `3164500`, Windows-only) has **no official dedicated server**.
  Headless hosting comes from the community mod **DedicatedServerMod / S1DS**
  (`ifBars/S1DedicatedServers`, GPL-3.0, labelled alpha), loaded by **MelonLoader**.
  Docs: https://docs.s1servers.com. Latest release at time of writing: **v1.1.7**.
- Release assets: `Mono-Server.zip`, `Il2cpp_Server.zip` (each = `Mods/DedicatedServerMod_<Runtime>_Server.dll`
  + `start_server.bat`), client zips, `Docker.zip`.
- The mod's own **Docker image is the reference Linux implementation** (copy in
  `_reference/s1ds-v1.1.7/Docker/`: `Dockerfile`, `run.sh`). It shows the working Wine recipe:
  - Wine 11 stable, win64 prefix, Xvfb virtual display, winetricks `vcrun2019`, `corefonts`,
    and `dotnetdesktop6` (needed by IL2CPP MelonLoader).
  - MelonLoader **v0.7.2** (`MelonLoader.x64.zip` → `version.dll` + `MelonLoader/` into game dir).
    Supported: 0.6.x, 0.7.0, 0.7.2+. **Avoid 0.7.1.**
  - SteamCMD: `+@sSteamCmdForcePlatformType windows`, **logged-in account that owns the game**,
    branch `alternate` for Mono, default branch for IL2CPP.
  - Steamworks redist (app `1007`, anonymous, Windows) → copy `steamclient64.dll`, `tier0_s64.dll`,
    `vstdlib_s64.dll` (+32-bit variants) into the game dir.
  - `steam_appid.txt` = `3164500` next to `Schedule I.exe`; env `SteamAppId`/`SteamGameId`.
  - `WINEDLLOVERRIDES="version=n,b;steam_api64=n,b;steamclient64=n,b;tier0_s64=n,b;vstdlib_s64=n,b;steamclient=n,b;tier0_s=n,b;vstdlib_s=n,b"`.
  - Launch: `wine "Schedule I.exe" -batchmode -nographics --dedicated-server --require-auth
    --auth-provider steam_game_server --messaging-backend steam_networking_sockets --steam-gs-anonymous`.
  - IL2CPP: delete `MelonLoader/Dependencies/Il2CppAssemblyGenerator/Cpp2IL/cpp2il_out` before each
    launch (stale output after game updates breaks startup).
- Mod config is generated on first run: `server_config.toml`, `permissions.toml`,
  `client_mod_policy.toml`. Most settings also exist as CLI flags (`--server-name`,
  `--max-players`, `--server-password`, `--tcp-console-*`, `--messaging-backend`, `--auth-provider`, …).
- Ports: `serverPort` 38465 (UDP game + TCP status), Steam query 27016/UDP,
  TCP console 4050 (off by default, loopback), web panel 4051 (loopback, never forwarded).
- Console: `--stdio-console` reads commands from stdin; output to stdout/stderr. `shutdown`
  waits for the final save, then stops. No documented "server ready" log line.
- **AMPTemplates rules** that bind this design: Windows + Linux both supported and tested; Linux
  for Windows-only games via **Wine** (Proton GE only as fallback); no login except SteamCMD logins;
  launch a real executable, not a `.bat`/`.sh` (scripts allowed only in update/pre-start stages);
  settings via a config manifest with friendly names, descriptions, correct types and sane defaults;
  flat top-level files named `schedule-i.kvp`, `schedule-iconfig.json`, `schedule-imetaconfig.json`,
  `schedule-iports.json`, `schedule-iupdates.json`; PR to `main`.

## Goals

- One AMP instance installs, updates, starts, reaches **Ready**, accepts console commands,
  stops gracefully (with save), and restarts — on **Linux (Ubuntu, via Wine) first**, then Windows.
- **Runtime dropdown: Mono (default) / IL2CPP.** Selecting it changes the Steam branch, which
  mod DLL is installed, and the IL2CPP-only setup steps.
- Key server settings editable in AMP's UI.
- Mod and MelonLoader updates arrive through AMP's normal "Update" button.
- Files and conventions match existing AMPTemplates so the PR is reviewable.

## Non-goals

- Reimplementing or forking the mod. Bugs in S1DS are reported upstream, not patched here.
- Installing client-side mods for players (the template will link to client instructions only).
- Supporting arm64 hosts.
- Proton GE, unless Wine demonstrably fails (then it's a scoped follow-up).

## Anti-goals (would be a failure even if it "works")

- Wrapping or depending on the mod author's Docker image (CubeCoders would reject it).
- Launching via `start_server.bat` or any wrapper script.
- A Stop that kills the process without letting the mod save (lost progress).
- Silently pulling an incompatible MelonLoader (e.g. 0.7.1).
- Storing the Steam password anywhere other than AMP's own Steam login handling.

## Approaches considered

1. **AMP Generic module running `Schedule I.exe` under Wine (chosen).** Native AMP update stages
   reproduce the Docker `run.sh` recipe. Uses CubeCoders' `cubecoders/ampbase:wine-stable` image,
   matching existing Wine templates (e.g. `aska`). Submittable; one template for both OSes.
2. **Wrap the mod's Docker image.** Fastest for the owner alone, but AMP Generic templates
   don't run third-party images and the PR would be rejected. Dropped.
3. **Proton GE instead of Wine.** CubeCoders' stated fallback only; kept as plan B.

Runtime: owner chose **both as a dropdown, Mono default** (Mono is the mod's Docker default and the
most tested under Wine; IL2CPP lets players stay on the normal Steam branch).

## Design

### Files (repo root, all lowercase)

| File | Purpose |
|------|---------|
| `schedule-i.kvp` | Module definition (paths, executables, console/exit behaviour, regexes) |
| `schedule-iconfig.json` | Settings manifest (what appears in AMP's UI) |
| `schedule-imetaconfig.json` | Maps settings into `server_config.toml` (and/or CLI args) |
| `schedule-iports.json` | Port definitions |
| `schedule-iupdates.json` | Update/install stages |

Paths follow AMP convention: `App.RootDir=./schedule-i/`, `App.BaseDirectory=./schedule-i/3164500/`,
Wine prefix at `{{$FullRootDir}}.wine`.

### Launch (kvp)

- Windows: `App.ExecutableWin=3164500\Schedule I.exe`.
- Linux: `App.ExecutableLinux=/usr/bin/xvfb-run`, `App.LinuxCommandLineArgs=-a wine "./Schedule I.exe"`
  (same pattern as `aska.kvp`).
- Common args: `-batchmode -nographics -logFile - --dedicated-server --stdio-console` plus
  settings-driven flags.
- Env: `SteamAppId`/`SteamGameId=3164500`, `WINEPREFIX`, `WINEARCH=win64`, `WINEDEBUG=-all`,
  `WINEDLLOVERRIDES` as in Background.
- Docker image: `Meta.SpecificDockerImage=cubecoders/ampbase:wine-stable`; `Meta.OS=Windows, Linux`;
  `Meta.Arch=x86_64`; `Meta.AarchSupport=NotSupported`.
- `App.SteamUpdateAnonymousLogin=False` (game needs an owning account). Steam redist stage logs in anonymously.

### Console, ready, stop

- `App.AdminMethod=STDIO`, writable + readable console.
- Stop: send `shutdown` on stdin, generous `App.ExitTimeout` (save can take time), fall back to
  OS close after timeout.
- `Console.AppReadyRegex`: determined empirically from a real run (no documented ready line).
  User join/leave regexes likewise, if the mod logs them.

### Update stages (in order)

1. **SteamCMD game download** — app `3164500`, `ForceDownloadPlatform: Windows`, branch from the
   runtime setting (`alternate` for Mono, `public`/default for IL2CPP) via `UpdateSourceVersion`.
2. **SteamCMD Steamworks redist** — app `1007`, anonymous, Windows; copy the redist DLLs into the
   game dir.
3. **MelonLoader** — download `MelonLoader.x64.zip` for a pinned version (default v0.7.2), extract
   into game dir. Re-applied every update because Steam validation may remove it.
4. **S1DS mod** — download from GitHub releases the asset for the selected runtime
   (`Mono-Server.zip` / `Il2cpp_Server.zip`); install only the `Mods/*.dll`; remove the other
   runtime's DLL. Default "latest", overridable version (see settings).
5. **steam_appid.txt** — create with `3164500` (don't overwrite).
6. **Linux only: Wine prefix init** — `wineboot --init --update`; winetricks `vcrun2019`, and
   `dotnetdesktop6` **only when IL2CPP** (conditional stage). Winetricks pinned to a tagged release
   as `aska` does.
7. **IL2CPP only: clear Cpp2IL cache** — delete `cpp2il_out` (pre-start stage, so it runs every start).

### Settings (config manifest) — initial set

| Setting | Type | Default | Maps to |
|---------|------|---------|---------|
| Game runtime | dropdown Mono / IL2CPP | Mono | branch, mod DLL, conditional stages |
| Server name | text | "AMP Schedule I Server" | `--server-name` / toml |
| Server password | password | blank | `--server-password` / toml |
| Max players | number | 16 | `--max-players` / toml |
| Messaging backend | dropdown FishNet RPC / Steam Networking Sockets | Steam Networking Sockets | `--messaging-backend` |
| Auth provider | dropdown (None / Steam game server …) | Steam game server (anonymous) | `--auth-provider`, `--steam-gs-anonymous` |
| Target frame rate | number | 60 | `--target-framerate` |
| Save path | text | blank (mod default `UserData/DedicatedServerSave`) | toml `saveGamePath` |
| S1DS version | text | `latest` | update stage |
| MelonLoader version | text | `v0.7.2` | update stage |
| Extra arguments | text | blank | appended |

Admins/permissions stay in `permissions.toml` (edited via AMP's file manager); the template
description points to the docs for assigning `operator`/`administrator`.

### Ports

| Name | Default | Protocol | Notes |
|------|---------|----------|-------|
| Game port | 38465 | UDP + TCP | `serverPort` — primary |
| Steam query port | 27016 | UDP | only used with Steam game-server auth |

TCP console and web panel are not exposed (loopback only; AMP uses STDIO).

### Switching runtime on an existing instance (designer's call)

Supported via **Update**: the branch, mod-DLL swap and conditional stages already key off the
setting; additionally delete MelonLoader's generated `Il2CppAssemblies`/Cpp2IL output when switching.
Saves are **not** guaranteed portable between runtimes; the setting's description says so.

## Phasing (designer's call)

1. **Linux, owner's mini PC** — both runtimes. Useful whether or not CubeCoders accepts it.
2. **Go/no-go checkpoint** — owner asks CubeCoders (Discord/issue) whether a MelonLoader-dependent
   template is acceptable; ask in parallel with phase 1 so the answer is in by the checkpoint.
3. **Windows** — tested on the owner's Windows dual-boot ("Hestia") AMP install.
4. **Submission** — PR to `CubeCoders/AMPTemplates` `main`.

## Testing / acceptance

Per CubeCoders checklist, from a clean AMP instance, for **each runtime** and **each OS**
(Linux first): install → update → start → Ready → console command works → a player can join →
Stop saves and reaches Stopped → settings change applies on restart → Update re-applies mod after a
Steam update.

## Left to the builder

- Exact JSON field names and stage syntax (copy from existing templates, e.g. `aska`, `abiotic-factor`,
  `ark-sa`).
- Whether each setting is applied via CLI flag or written into `server_config.toml` (prefer CLI flags
  where the mod supports them — no file-format risk; toml only for settings without flags, like save path).
- The ready/join/leave regexes, found from real log output.
- How to resolve "latest" vs a pinned S1DS version in a stage (`GithubRelease` vs `FetchURLFromJQ`).
- Exact defaults for settings the mod docs don't state; read the remaining mod config pages
  (autosave, authentication, messaging backends, gameplay) before finalising the manifest.

## Open risks

- **stdin under Wine + xvfb-run**: AMP's STDIO console and the `shutdown` stop depend on stdin
  reaching the Windows process. Must be proven early (first spike). Fallback: enable the mod's TCP
  console and use AMP's telnet admin method.
- **Mod is alpha** and breaks on game patches; template may need version pinning guidance.
- **CubeCoders may not accept a mod-loader-dependent template.** Owner to ask the maintainers
  (Discord/issue) before opening the PR.
- Steam Guard on the owner's account during unattended SteamCMD updates.
