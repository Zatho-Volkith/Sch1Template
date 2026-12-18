"""Checks on the real Schedule I template files at the repo root.

These pin the behaviours that matter for a working server (graceful stop,
quoted arguments, real executable launch, runtime switching) on top of the
general consistency check in validate_template.py.
"""
import json
import os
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

    def test_no_bat_launch(self):
        for key, value in kvp().items():
            self.assertNotIn(".bat", value, key)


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
