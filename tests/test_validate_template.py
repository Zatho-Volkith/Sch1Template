"""Tests for validate_template.check().

Each test copies the known-good fixture template to a temp folder, breaks one
thing, and checks that the validator reports it.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from validate_template import check  # noqa: E402

GOOD = os.path.join(HERE, "fixtures", "good")


class FixtureTests(unittest.TestCase):
    def setUp(self):
        # Fresh copy of the good fixture for every test.
        self.tmp = tempfile.mkdtemp()
        self.dir = os.path.join(self.tmp, "t")
        shutil.copytree(GOOD, self.dir)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def path(self, suffix):
        return os.path.join(self.dir, "demo" + suffix)

    def load(self, suffix):
        with open(self.path(suffix)) as f:
            return json.load(f)

    def save(self, suffix, data):
        with open(self.path(suffix), "w") as f:
            json.dump(data, f)

    def assertReported(self, word):
        problems = check(self.dir, "demo")
        self.assertTrue(any(word in p for p in problems), problems)

    def test_good_fixture_passes(self):
        self.assertEqual(check(self.dir, "demo"), [])

    def test_missing_file_reported(self):
        os.remove(self.path("ports.json"))
        self.assertReported("ports.json")

    def test_bad_json_reported(self):
        with open(self.path("updates.json"), "w") as f:
            f.write("{")
        self.assertReported("updates.json")

    def test_unknown_placeholder_reported(self):
        stages = self.load("updates.json")
        stages[1]["UpdateSourceArgs"] = "-c \"echo {{NoSuchField}}\""
        self.save("updates.json", stages)
        self.assertReported("NoSuchField")

    def test_custom_args_must_be_defined(self):
        # CustomArgs is not an AMP built-in: each template defines it as a setting.
        config = [c for c in self.load("config.json") if c["FieldName"] != "CustomArgs"]
        self.save("config.json", config)
        self.assertReported("CustomArgs")

    def test_condition_value_must_be_enum_key(self):
        stages = self.load("updates.json")
        stages[1]["UpdateSourceConditionValue"] = "nope"
        self.save("updates.json", stages)
        self.assertReported("nope")

    def test_checkbox_condition_uses_mapped_value(self):
        # AMP checkboxes store the mapped value ("true"), so conditions use it.
        config = self.load("config.json")
        config.append({"FieldName": "Flag", "InputType": "checkbox",
                       "EnumValues": {"False": "false", "True": "true"}})
        self.save("config.json", config)
        stages = self.load("updates.json")
        stages[1]["UpdateSourceConditionSetting"] = "Flag"
        stages[1]["UpdateSourceConditionValue"] = "true"
        self.save("updates.json", stages)
        self.assertEqual(check(self.dir, "demo"), [])

    def test_kvp_needs_crlf_line_endings(self):
        # All 308 official .kvp files use CRLF; an LF-only .kvp is not listed by AMP.
        with open(self.path(".kvp"), newline="") as f:
            text = f.read()
        with open(self.path(".kvp"), "w", newline="") as f:
            f.write(text.replace("\r\n", "\n"))
        self.assertReported("CRLF")

    def test_repo_manifest_required(self):
        # AMP only loads repositories whose manifest.json says repotype AppTemplates.
        os.remove(os.path.join(self.dir, "manifest.json"))
        self.assertReported("manifest.json")

    def test_port_ref_must_exist(self):
        with open(self.path(".kvp")) as f:
            text = f.read()
        with open(self.path(".kvp"), "w") as f:
            f.write(text.replace("PortRef=GamePort", "PortRef=Missing"))
        self.assertReported("Missing")


if __name__ == "__main__":
    unittest.main()
