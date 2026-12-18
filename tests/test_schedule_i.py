"""Checks on the real Schedule I template files at the repo root.

These pin the behaviours that matter for a working server (graceful stop,
quoted arguments, real executable launch, runtime switching) on top of the
general consistency check in validate_template.py.
"""
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from validate_template import check, read_kvp  # noqa: E402

NAME = "schedule-i"
MONO_DLL = "DedicatedServerMod_Mono_Server.dll"
IL2CPP_DLL = "DedicatedServerMod_Il2cpp_Server.dll"


def load(suffix):
    with open(os.path.join(REPO, NAME + suffix), encoding="utf-8") as f:
        return json.load(f)


def kvp():
    return read_kvp(os.path.join(REPO, NAME + ".kvp"))


def setting(field):
    return next(s for s in load("config.json") if s["FieldName"] == field)


class ModuleTests(unittest.TestCase):
    def test_repo_template_consistent(self):
        self.assertEqual(check(REPO, NAME), [])

    def test_exit_is_graceful(self):
        # Stop must send "shutdown" (saves first) and wait long enough for it.
        k = kvp()
        self.assertEqual(k["App.ExitMethod"], "String")
        self.assertEqual(k["App.ExitString"], "shutdown")
        self.assertGreaterEqual(int(k["App.ExitTimeout"]), 120)

    def test_string_params_are_quoted(self):
        # Names/passwords with spaces must reach the game as one argument.
        self.assertIn('"{1}"', kvp()["App.CommandLineParameterFormat"])

    def test_steam_login_prompt_forced(self):
        # Game needs an owning account; closest analogues force the login prompt.
        self.assertEqual(kvp()["App.SteamForceLoginPrompt"], "True")

    def test_wine_debugger_disabled(self):
        # The game page-faults while quitting after the save; with winedbg enabled Wine
        # waits in the debugger forever, so Stop always hit the timeout.
        env = json.loads(kvp()["App.EnvironmentVariables"])
        self.assertIn("winedbg.exe=d", env["WINEDLLOVERRIDES"].split(";"))

    def test_no_bat_launch(self):
        for key, value in kvp().items():
            self.assertNotIn(".bat", value, key)


def dotnet_regex(key):
    """Compile a .kvp .NET regex in Python ((?<name>...) becomes (?P<name>...))."""
    return re.compile(kvp()[key].replace("(?<", "(?P<"))


# Real lines from MelonLoader/Latest.log on the mini PC (S1DS v1.1.7).
READY_LINE = "[01:27:13.321] [DedicatedServerHost] === DEDICATED SERVER READY (orchestrator) ==="
LOOPBACK_JOIN = "[01:27:11.504] [DedicatedServerHost] Player joined: Dedicated Server Loopback (ClientId 0)"
PLAYER_JOIN = "[01:40:00.000] [DedicatedServerHost] Player joined: Bob Smith (ClientId 3)"


class ConsoleTests(unittest.TestCase):
    def test_console_reads_melonloader_log(self):
        # Under Wine the game's stdout never reaches AMP, and TailLogFile mode can't write
        # to stdin (Stop's "shutdown" failed). So: STDIO mode, and the launcher prints the
        # MelonLoader log to stdout with tail -F, then execs the game so stdin reaches it.
        k = kvp()
        self.assertEqual(k["App.AdminMethod"], "STDIO")
        self.assertEqual(k["App.ExecutableLinux"], "/bin/bash")
        args = k["App.LinuxCommandLineArgs"]
        self.assertIn("tail -n +1 -F --pid=$$", args)
        self.assertIn("MelonLoader/Latest.log", args)
        self.assertIn("exec xvfb-run -a wine", args)

    def test_launcher_is_valid_bash(self):
        # AMP unescapes only \" inside a quoted argument; check the result parses as bash.
        args = kvp()["App.LinuxCommandLineArgs"]
        match = re.match(r'^-c "(.*)" amp-launch$', args)
        self.assertIsNotNone(match, args)
        script = match.group(1).replace('\\"', '"').replace("{{$FullBaseDir}}", "/AMP/x/")
        result = subprocess.run(["bash", "-n", "-c", script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hideconsole_flag(self):
        # With this flag stdin reached the mod's console (shutdown worked) under Wine.
        self.assertIn("--melonloader.hideconsole", kvp()["App.CommandLineArgs"])

    def test_stale_log_removed_before_start(self):
        # An old Latest.log already contains the ready line and would mark Ready too early.
        found = [s for s in load("start.json")
                 if "Latest.log" in s.get("UpdateSourceArgs", "") and "rm " in s["UpdateSourceArgs"]]
        self.assertTrue(found)

    def test_leftover_wine_killed_before_start(self):
        # AMP's force-stop left the game + winedbg running, holding the game port.
        found = [s for s in load("start.json") if "wineserver -k" in s.get("UpdateSourceArgs", "")]
        self.assertTrue(found)
        self.assertIn("WINEPREFIX", found[0]["UpdateSourceArgs"])

    def test_ready_regex_matches_real_line(self):
        self.assertTrue(dotnet_regex("Console.AppReadyRegex").match(READY_LINE))

    def test_loopback_join_ignored(self):
        join = dotnet_regex("Console.UserJoinRegex")
        self.assertIsNone(join.match(LOOPBACK_JOIN))
        self.assertEqual(join.match(PLAYER_JOIN).group("username"), "Bob Smith")


class SettingsTests(unittest.TestCase):
    def test_runtime_enum_keys(self):
        runtime = setting("GameRuntime")
        self.assertEqual(set(runtime["EnumValues"]), {"alternate", "public"})
        self.assertEqual(runtime["DefaultValue"], "alternate")

    def test_melonloader_default(self):
        ml = setting("MelonLoaderVersion")
        self.assertEqual(ml["DefaultValue"], "v0.7.2")
        self.assertIn("0.7.1", ml["Description"])


class StageTests(unittest.TestCase):
    def test_loader_stages_after_steamcmd(self):
        # Steam validate can remove loader files, so they must be re-applied after it.
        stages = load("updates.json")
        names = [json.dumps(s) for s in stages]
        game = next(i for i, s in enumerate(stages)
                    if s["UpdateSource"] == "SteamCMD" and s["UpdateSourceData"] == "3164500")
        loader = next(i for i, n in enumerate(names) if "MelonLoader.x64.zip" in n)
        mod = next(i for i, n in enumerate(names) if MONO_DLL in n)
        self.assertLess(game, loader)
        self.assertLess(game, mod)

    def test_each_runtime_removes_other_dll(self):
        stages = load("updates.json")
        for runtime, other in (("alternate", IL2CPP_DLL), ("public", MONO_DLL)):
            found = [s for s in stages
                     if s.get("UpdateSourceConditionValue") == runtime
                     and other in s.get("UpdateSourceArgs", "")
                     and "rm " in s.get("UpdateSourceArgs", "")]
            self.assertTrue(found, f"no stage removes {other} for {runtime}")

    def test_port_sed_backreference(self):
        # AMP passes backslashes through unchanged (only \" is unescaped), so the
        # sed back-reference must be a single backslash in the decoded args.
        stage = next(x for x in load("start.json") if x["UpdateStageName"] == "Apply Game Port")
        self.assertIn("/\\1{{$GamePort}}/", stage["UpdateSourceArgs"])
        self.assertNotIn("\\\\1", stage["UpdateSourceArgs"])

    def test_download_folders_created_first(self):
        # GithubRelease fails with "Could not find a part of the path" if the folder is missing.
        stages = load("updates.json")
        for i, stage in enumerate(stages):
            target = stage.get("UpdateSourceTarget", "")
            if stage["UpdateSource"] != "GithubRelease" or target == "{{$FullBaseDir}}":
                continue
            made = [s for s in stages[:i] if s["UpdateSource"] == "CreateDirectory"
                    and s["UpdateSourceArgs"] == target]
            self.assertTrue(made, f"no CreateDirectory before download to {target}")

    def test_il2cpp_only_stages(self):
        stages = load("updates.json") + load("start.json")
        for s in stages:
            text = json.dumps(s)
            if "dotnetdesktop6" in text or "cpp2il_out" in text:
                self.assertEqual(s.get("UpdateSourceConditionValue"), "public", s["UpdateStageName"])


if __name__ == "__main__":
    unittest.main()
