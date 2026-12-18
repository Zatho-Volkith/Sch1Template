# Schedule I AMP Template — Phase 1 (Linux mini PC) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An AMP Generic-module template that installs, updates, starts, reaches Ready, takes console commands and stops with a save for a Schedule I server (S1DS mod + MelonLoader under Wine) on the owner's Ubuntu mini PC. Mono comes first, then IL2CPP.

**Architecture:** There are five flat template files plus a pre-start stage file, in the same shape as `_reference/amptemplates/bigambitions.*` (closest analogue: a MelonLoader-style Unity mod running under Wine) and `aska.*`. AMP runs `xvfb-run -a wine "Schedule I.exe"` inside `cubecoders/ampbase:wine-stable`. The update stages reproduce `_reference/s1ds-v1.1.7/Docker/run.sh`. A small stdlib Python validator checks that the files are consistent with each other, so mistakes surface before AMP sees them.

**Tech Stack:** AMP template JSON/KVP, SteamCMD, Wine + Xvfb, winetricks, MelonLoader v0.7.2, S1DS (ifBars/S1DedicatedServers), Python 3 stdlib (`unittest`) for the validator.

**Spec:** `docs/superpowers/specs/2026-12-01-schedule-i-amp-template-design.md`

## Global Constraints

- Steam app `3164500`, Windows depot (`ForceDownloadPlatform: Windows`). An owning account is required (`App.SteamUpdateAnonymousLogin=False`).
- Mono = Steam branch `alternate`, IL2CPP = default branch (`public`).
- MelonLoader default `v0.7.2`. Never 0.7.1.
- Launch the real executable, never `start_server.bat` or a wrapper script. Scripts are allowed only in update/pre-start stages.
- No dependency on the mod author's Docker image. Use `Meta.SpecificDockerImage=cubecoders/ampbase:wine-stable`.
- `WINEDLLOVERRIDES=version=n,b;steam_api64=n,b;steamclient64=n,b;tier0_s64=n,b;vstdlib_s64=n,b;steamclient=n,b;tier0_s=n,b;vstdlib_s=n,b`
- Env: `SteamAppId`/`SteamGameId=3164500`, `WINEPREFIX={{$FullRootDir}}.wine`, `WINEARCH=win64`, `WINEDEBUG=-all`.
- Paths: `App.RootDir=./schedule-i/`, `App.BaseDirectory=./schedule-i/3164500/`, `App.WorkingDir=3164500`.
- File names: `schedule-i.kvp`, `schedule-iconfig.json`, `schedule-imetaconfig.json`, `schedule-iports.json`, `schedule-iupdates.json`, `schedule-istart.json`.
- Ports: game 38465 UDP+TCP; Steam query 27016 UDP. Do not expose 4050/4051.
- AMP has no TOML config type, so all settings go through CLI flags and `schedule-imetaconfig.json` is `[]`. Settings without a CLI flag (e.g. save path) are dropped from phase 1.
- AGENTS.md: every script and validator carries comments on its purpose and is written as simply as possible. Web-sourced facts are cited with links.

## Review Focus

1. **Steam Guard / first login.** The first Update must prompt for the Steam Guard code in AMP's UI rather than hang. Task 6 checks this by hand.
2. **Steam validate wipes the loader.** After a game update, MelonLoader and the mod DLL must be back in place. The validator test `test_loader_stages_after_steamcmd` and Task 6 step 6 cover this.
3. **Runtime switch leaves the other DLL.** After switching Mono→IL2CPP and running Update, only one `DedicatedServerMod_*_Server.dll` may be present in `Mods/`. Covered by `test_each_runtime_removes_other_dll` and Task 7.
4. **Server name or password containing spaces or quotes** must reach the game as one argument. `test_string_params_are_quoted` and Task 6 step 5 cover this.
5. **Stop during a save.** Stop must wait for the save instead of killing the process at 30 s. `test_exit_is_graceful` (ExitMethod=String, ExitString=shutdown, ExitTimeout≥120) and Task 6 step 4 cover this.

---

### Task 1: Spike — prove stdin + shutdown under Wine (throwaway, on the mini PC)

This decides the console design. The result goes in `docs/spike-notes.md`. No template files yet.

**Files:**
- Create: `docs/spike-notes.md`

**Interfaces:**
- Produces: for Task 3, the ready-line regex, the join/leave regexes (if logged), and confirmation of `--stdio-console` plus the exact flag names; a go/no-go on STDIO; whether `winetricks`, `cabextract` and `xvfb-run` exist in `cubecoders/ampbase:wine-stable`.

- [ ] **Step 1:** On the mini PC, start a shell in the image: `docker run --rm -it -v ~/s1spike:/data cubecoders/ampbase:wine-stable bash`. Record `which wine xvfb-run winetricks cabextract` and `wine --version`.
- [ ] **Step 2:** Inside it, install SteamCMD and run `+@sSteamCmdForcePlatformType windows +force_install_dir /data/game +login <owner> +app_update 3164500 -beta alternate validate +quit`. Then run app `1007` anonymously into `/data/redist` and copy the 8 Steam DLLs listed in `run.sh` into `/data/game`. Write `steam_appid.txt`.
- [ ] **Step 3:** Unzip `_reference/melonloader-v0.7.2/MelonLoader.x64.zip` into `/data/game` and copy `_reference/s1ds-v1.1.7/Mono-Server/Mods/*.dll` into `/data/game/Mods/`. Run `wineboot --init` and then `winetricks -q vcrun2019`.
- [ ] **Step 4:** Run with the Global Constraints env vars set: `xvfb-run -a wine "Schedule I.exe" -batchmode -nographics -logFile - --dedicated-server --stdio-console`, with stdin attached to the terminal.
   Expected: the log reaches a "server started/listening" style line. Record that exact line.
- [ ] **Step 5:** Type `help` (or the mod's equivalent) on stdin. Expected: the command's output appears. Then type `shutdown`. Expected: a save log line appears and the process exits on its own. Record how long the save took.
- [ ] **Step 6:** Optional, if a client is handy: join once and record the join/leave lines.
- [ ] **Step 7:** Write `docs/spike-notes.md` with the tool versions, the exact ready/save/join lines, the save duration, and the CLI flag names confirmed against the mod's [configuration docs](https://ifbars.github.io/S1DedicatedServersWiki/configuration) (`--server-name`, `--max-players`, `--server-password`, `--messaging-backend`, `--auth-provider`, `--steam-gs-anonymous`, `--target-framerate`, port flag). **Go:** stdin works, so continue. **No-go:** stop and revise Task 3 to use the mod's TCP console (`App.AdminMethod=TelnetRemoteAdmin`) before going on.

### Task 2: Repository and template validator

**Files:**
- Create: `tests/validate_template.py`, `tests/test_validate_template.py`, `tests/fixtures/good/` (a minimal consistent template), `.gitignore`

**Interfaces:**
- Produces: `python3 -m unittest discover -s tests` runs the fixture tests. `python3 tests/validate_template.py <dir> <name>` exits 0 for a consistent template and prints one line per problem otherwise. `<name>` is `schedule-i`. Later tasks run it on the repo root.

- [ ] **Step 1:** `git init` at the repo root. Add a `.gitignore` covering `_reference/` (it holds third-party binaries) and `__pycache__/`.
- [ ] **Step 2: Write failing tests** in `tests/test_validate_template.py`. Each one copies `fixtures/good` to a temp dir, breaks one thing, and asserts on the result of `check(dir, name) -> list[str]`:
  - `test_good_fixture_passes`: `check(...) == []`
  - `test_missing_file_reported`: delete `<name>ports.json` → a problem mentions `ports.json`
  - `test_bad_json_reported`: write `{` to `<name>updates.json` → a problem mentions `updates.json`
  - `test_unknown_placeholder_reported`: put `{{NoSuchField}}` in an update stage → a problem mentions `NoSuchField` (names starting with `$`, plus `CustomArgs`, `$PlatformArgs` and `$FormattedArgs`, are AMP built-ins and are allowed)
  - `test_condition_value_must_be_enum_key`: set `UpdateSourceConditionValue` to `"nope"` → a problem mentions `nope`
  - `test_port_ref_must_exist`: set `App.PrimaryApplicationPortRef=Missing` → a problem mentions `Missing`
- [ ] **Step 3:** Run `python3 -m unittest discover -s tests -v`. Expected: FAIL (`check` is not defined).
- [ ] **Step 4:** Implement `check(template_dir: str, name: str) -> list[str]` and a `__main__` entry point in `tests/validate_template.py`. Parse the kvp as `key=value` lines. Resolve `@IncludeJson[file]`. Collect config `FieldName`s and their `EnumValues` keys. Scan the kvp, updates and start files with the regex `\{\{([^}]+)\}\}`. Use the stdlib only, and keep a comment at the top saying what it checks.
- [ ] **Step 5:** Run the tests again. Expected: all PASS.
- [ ] **Step 6:** Commit with `git add .gitignore tests && git commit -m "add AMP template consistency validator"`.

### Task 3: Module definition and ports (`schedule-i.kvp`, `schedule-iports.json`)

**Files:**
- Create: `schedule-i.kvp`, `schedule-iports.json`, `schedule-imetaconfig.json` (`[]`)
- Modify: `tests/test_validate_template.py` (adds repo-level tests)

**Interfaces:**
- Consumes: the ready/join/leave regexes and flag names from Task 1 (`docs/spike-notes.md`).
- Produces: port refs `GamePort`, `QueryPort`. The kvp references config fields `ServerName`, `ServerPassword`, `MaxPlayers`, `MessagingBackend`, `AuthProvider`, `TargetFrameRate` through `{{$FormattedArgs}}`, which Task 4 defines. It references `schedule-istart.json` and `schedule-iupdates.json`, which Task 5 defines.

- [ ] **Step 1: Write failing tests** that run against the repo root (`name="schedule-i"`):
  - `test_repo_template_consistent`: `check(repo, "schedule-i") == []`
  - `test_exit_is_graceful`: kvp has `App.ExitMethod=String`, `App.ExitString=shutdown`, `int(App.ExitTimeout) >= 120` (raise it if the spike's save took longer than 60 s)
  - `test_string_params_are_quoted`: `App.CommandLineParameterFormat` contains `"{1}"`
  - `test_no_bat_launch`: no kvp value contains `.bat`
- [ ] **Step 2:** Run the tests. Expected: FAIL (the files are missing).
- [ ] **Step 3:** Write `schedule-i.kvp` by copying `bigambitions.kvp` and changing these keys:
  - `Meta.DisplayName=Schedule I`, `Meta.OS=Windows, Linux`, `Meta.DisplayImageSource=steam:3164500`, `Meta.SpecificDockerImage=cubecoders/ampbase:wine-stable`, `Meta.ContainerPolicy=SupportedOnWindows, RecommendedOnLinux`, `Meta.AppConfigId=` a fresh `uuidgen`
  - `Meta.Description` names S1DS + MelonLoader, says players need the matching client mod release, and links https://ifbars.github.io/S1DedicatedServers
  - `App.ExecutableWin=3164500\Schedule I.exe`, `App.ExecutableLinux=/usr/bin/xvfb-run`, `App.LinuxCommandLineArgs=-a wine "./Schedule I.exe"`
  - `App.CommandLineArgs={{$PlatformArgs}} -batchmode -nographics -logFile - --dedicated-server --stdio-console {{$FormattedArgs}} {{CustomArgs}}`, `App.CommandLineParameterFormat=--{0} "{1}"`
  - `App.EnvironmentVariables` exactly as in Global Constraints
  - `App.AdminMethod=STDIO`, `App.HasWriteableConsole=True`, `App.HasReadableConsole=True`, `App.UseLinuxIOREDIR=False`
  - `App.MonitorChildProcessName=^.*Schedule I\.exe.*$`, `App.SteamUpdateAnonymousLogin=False`, `App.MaxUsers=16`
  - `App.PreStartStages=@IncludeJson[schedule-istart.json]`, `App.UpdateSources=@IncludeJson[schedule-iupdates.json]`, `App.Ports=@IncludeJson[schedule-iports.json]`, `App.PrimaryApplicationPortRef=GamePort`
  - `Console.AppReadyRegex` / `UserJoinRegex` / `UserLeaveRegex` from the spike notes, written as `^.*<line>.*$`. Use `^$` for any the spike didn't capture.
- [ ] **Step 4:** Write `schedule-iports.json` with `GamePort` 38465 (`"Protocol": "Both"`, as used by 145 reference port files) and `QueryPort` 27016 UDP. Write `schedule-imetaconfig.json` as `[]`.
- [ ] **Step 5:** Run the tests. Expected: only `test_repo_template_consistent` still fails, on the missing config, updates and start files.
- [ ] **Step 6:** Commit.

### Task 4: Settings manifest (`schedule-iconfig.json`)

**Files:**
- Create: `schedule-iconfig.json`

**Interfaces:**
- Produces: `FieldName`s used by Tasks 3 and 5. `GameRuntime` is an enum whose **keys are the Steam branch**: `{"alternate": "Mono (default)", "public": "IL2CPP"}`, default `alternate`, so `UpdateSourceVersion: "{{GameRuntime}}"` and the conditions use it directly. `S1DSVersion` is text, default `""` (= latest). `MelonLoaderVersion` is text, default `v0.7.2`.

- [ ] **Step 1: Write failing tests:**
  - `test_runtime_enum_keys`: `GameRuntime` EnumValues keys == `{"alternate", "public"}` and DefaultValue `alternate`
  - `test_melonloader_default`: `MelonLoaderVersion` default `v0.7.2`, and its description contains `0.7.1`
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Write the manifest in `askaconfig.json` style, with Category `Schedule I:storefront` and these rows. `ParamFieldName` is the CLI flag without `--`; take the flag names from the spike notes:
  - `$GamePort` and `$QueryPort`, both hidden. `ParamFieldName` is the mod's port flag for the game port. Leave the query port unbound unless the docs show a flag for it.
  - `ServerName` text, default `AMP Schedule I Server`
  - `ServerPassword` password, default blank
  - `MaxPlayers` number, default 16
  - `MessagingBackend` enum, default `steam_networking_sockets`
  - `AuthProvider` enum, default `steam_game_server`. `--steam-gs-anonymous` goes in its own hidden checkbox, `SteamGSAnonymous`, default true (`InputType: checkbox`, `EnumValues {"False":"","True":"--steam-gs-anonymous"}` pattern, as in `abiotic-factorconfig.json`)
  - `TargetFrameRate` number, default 60
  - `GameRuntime`, `S1DSVersion`, `MelonLoaderVersion` under Subcategory `Updates`. `GameRuntime`'s description says to run Update after switching and that saves may not carry between runtimes.
- [ ] **Step 4:** Run the tests. Expected: the Task 4 tests PASS.
- [ ] **Step 5:** Commit.

### Task 5: Update and pre-start stages (`schedule-iupdates.json`, `schedule-istart.json`)

**Files:**
- Create: `schedule-iupdates.json`, `schedule-istart.json`

**Interfaces:**
- Consumes: `GameRuntime`, `S1DSVersion`, `MelonLoaderVersion` from Task 4.

- [ ] **Step 1: Write failing tests:**
  - `test_loader_stages_after_steamcmd`: in updates, the index of the SteamCMD `3164500` stage is lower than the MelonLoader and S1DS stages
  - `test_each_runtime_removes_other_dll`: for each runtime value there is a stage with that condition whose args contain the *other* runtime's DLL name and `rm`
  - `test_il2cpp_only_stages`: the stages that mention `dotnetdesktop6` or `cpp2il_out` all have `UpdateSourceConditionValue == "public"`
  - `test_repo_template_consistent` (from Task 3) now passes
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Write `schedule-iupdates.json` with these stages, in order. Linux stages use `/bin/bash -c` with `aska`'s quoting, and every stage has a short `UpdateStageDescription` saying why it exists:
  1. SteamCMD: Data `3164500`, Args `3164500`, `ForceDownloadPlatform: Windows`, `UpdateSourceVersion: {{GameRuntime}}`
  2. SteamCMD: Data `1007`, Target `{{$FullRootDir}}redist`, Windows. Check whether AMP's SteamCMD stage accepts a target dir and anonymous login per stage; if not, fall back to an Executable stage running AMP's steamcmd anonymously.
  3. Linux: copy the 8 Steam DLLs from the redist dir into `{{$FullBaseDir}}` using `find … -name`, as `run.sh` does
  4. GithubRelease `LavaGang/MelonLoader`, Data `MelonLoader.x64.zip`, `UpdateSourceVersion: {{MelonLoaderVersion}}`, Target `{{$FullBaseDir}}`, unzip, overwrite
  5. GithubRelease `ifBars/S1DedicatedServers`, Data `Mono-Server.zip`, `UpdateSourceVersion: {{S1DSVersion}}`, Target `{{$FullRootDir}}s1ds/`, condition `alternate`. Same again with `Il2cpp_Server.zip`, condition `public`.
  6. Linux, condition `alternate`: `mkdir -p Mods; rm -f Mods/DedicatedServerMod_Il2cpp_Server.dll; cp s1ds/Mods/DedicatedServerMod_Mono_Server.dll Mods/`. Mirror for `public`, which also runs `rm -rf MelonLoader/Il2CppAssemblies`.
  7. CreateFile `{{$FullBaseDir}}steam_appid.txt` = `3164500`, no overwrite
  8. Linux: `wineboot --init --update` (copy from `aska`)
  9. Linux: download winetricks tag `20260125` (as `aska` does), then `winetricks -q vcrun2019`
  10. Linux, condition `public`: `winetricks -q dotnetdesktop6`
- [ ] **Step 4:** Write `schedule-istart.json` with one Linux stage, condition `public`, that runs `rm -rf "{{$FullBaseDir}}MelonLoader/Dependencies/Il2CppAssemblyGenerator/Cpp2IL/cpp2il_out"` with `SkipOnFailure: true`.
- [ ] **Step 5:** Run `python3 -m unittest discover -s tests -v` and `python3 tests/validate_template.py . schedule-i`. Expected: all PASS, and the validator prints nothing.
- [ ] **Step 6:** Commit.

### Task 6: Mono acceptance on the mini PC

**Files:**
- Modify: `docs/spike-notes.md` (append the acceptance log)

- [ ] **Step 1:** Push the repo to the owner's GitHub. Add `<owner>/<repo>:main` under ADS → Configuration → Instance Deployment → Configuration Repositories, then fetch the latest.
- [ ] **Step 2:** Create a Schedule I instance and run Update. Enter the Steam credentials and the Steam Guard code when prompted. Expected: every stage succeeds, and `Mods/` holds only `DedicatedServerMod_Mono_Server.dll`.
- [ ] **Step 3:** Start the instance. Expected: AMP shows **Ready**. A console command typed in AMP shows its output.
- [ ] **Step 4:** Stop. Expected: a save log line appears, the instance reaches Stopped before the timeout, and the save file's mtime is updated.
- [ ] **Step 5:** Set the server name to `Test "Quoted" Name` and a password with a space. Restart. Expected: the log/status shows the exact name, and a client can join with the password.
- [ ] **Step 6:** Delete `version.dll` and run Update. Expected: it's restored and the server starts. This simulates validate wiping the loader.
- [ ] **Step 7:** Record the results and commit.

### Task 7: IL2CPP acceptance and runtime switch

- [ ] **Step 1:** On the same instance, set Game Runtime to IL2CPP and run Update. Expected: the default branch is downloaded, `Mods/` holds only `DedicatedServerMod_Il2cpp_Server.dll`, and `dotnet.exe` exists under `.wine/drive_c/Program Files/dotnet/`.
- [ ] **Step 2:** Start the instance. Expected: the pre-start stage deletes `cpp2il_out`, MelonLoader regenerates the assemblies (the first start is slow), and AMP reaches Ready. Raise `Limits.SleepStartThresholdSeconds` or the startup timeout if AMP gives up too early.
- [ ] **Step 3:** Repeat Task 6 steps 3–4.
- [ ] **Step 4:** Switch back to Mono, Update, and Start. Expected: it works and only the Mono DLL is present.
- [ ] **Step 5:** Record the results and commit. Phase 1 is done.
