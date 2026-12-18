"""Consistency checker for an AMP template (e.g. schedule-i.*).

Purpose: catch mistakes before AMP loads the template. It checks that:
  - the template's files exist and their JSON parses,
  - every {{Placeholder}} names a setting in the config manifest
    (or is an AMP built-in: starts with '$'),
  - every UpdateSourceConditionSetting names a setting, and its
    UpdateSourceConditionValue is one of that setting's options,
  - every *PortRef in the .kvp names a port in the ports file,
  - the .kvp uses CRLF line endings (AMP skips it otherwise),
  - the repo root has manifest.json with "repotype": "AppTemplates".

Usage: python3 tests/validate_template.py <template_dir> <name>
Prints one line per problem; exit code 0 means no problems.
"""
import json
import os
import re
import sys

PLACEHOLDER = re.compile(r"\{\{([^}]+)\}\}")
INCLUDE = re.compile(r"@IncludeJson\[([^\]]+)\]")
BUILTINS = set()  # CustomArgs is NOT built in: templates define it as a setting


def read_kvp(path):
    """Read a key=value file into a dict (first '=' splits key from value)."""
    values = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if "=" in line:
                key, value = line.rstrip("\n").split("=", 1)
                values[key] = value
    return values


def load_json(path, problems):
    """Load a JSON file; record a problem and return None if it fails."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        problems.append(f"missing file: {os.path.basename(path)}")
    except json.JSONDecodeError as e:
        problems.append(f"bad JSON in {os.path.basename(path)}: {e}")
    return None


def check(template_dir, name):
    """Return a list of problem strings for template <name> in <template_dir>."""
    problems = []
    kvp_path = os.path.join(template_dir, name + ".kvp")
    if not os.path.exists(kvp_path):
        return [f"missing file: {name}.kvp"]
    kvp = read_kvp(kvp_path)

    # AMP silently skips a .kvp without Windows (CRLF) line endings.
    with open(kvp_path, "rb") as f:
        raw = f.read()
    if raw.count(b"\n") != raw.count(b"\r\n"):
        problems.append(f"{name}.kvp must use CRLF line endings")

    # AMP ignores a repository without a manifest.json saying it holds app templates.
    repo_manifest = load_json(os.path.join(template_dir, "manifest.json"), problems)
    if repo_manifest is not None and repo_manifest.get("repotype") != "AppTemplates":
        problems.append('manifest.json must have "repotype": "AppTemplates"')

    # Load the config manifest and every file the kvp includes or names.
    config = load_json(os.path.join(template_dir, name + "config.json"), problems) or []
    load_json(os.path.join(template_dir, name + "metaconfig.json"), problems)
    included = {}
    for value in kvp.values():
        for filename in INCLUDE.findall(value):
            included[filename] = load_json(os.path.join(template_dir, filename), problems)
    ports = load_json(os.path.join(template_dir, name + "ports.json"), problems) or []

    # Settings known to the manifest, with their enum keys.
    fields = {item.get("FieldName", ""): item.get("EnumValues") or {} for item in config}

    # Every {{Placeholder}} must be a known setting or an AMP built-in.
    texts = list(kvp.values()) + [json.dumps(data) for data in included.values() if data]
    for text in texts:
        for ref in PLACEHOLDER.findall(text):
            if not ref.startswith("$") and ref not in BUILTINS and ref not in fields:
                problems.append(f"unknown placeholder: {{{{{ref}}}}}")

    # Conditional stages must point at a real setting and one of its enum keys.
    for data in included.values():
        for stage in data or []:
            setting = stage.get("UpdateSourceConditionSetting")
            if setting is None:
                continue
            if setting not in fields:
                problems.append(f"condition on unknown setting: {setting}")
                continue
            value = stage.get("UpdateSourceConditionValue")
            # Enums store the key; checkboxes store the mapped value ("true"/"false").
            options = set(fields[setting]) | set(fields[setting].values())
            if options and value not in options:
                problems.append(f"condition value '{value}' is not an option of {setting}")

    # Port refs in the kvp must exist in the ports file.
    port_refs = {p.get("Ref") for p in ports}
    for key, value in kvp.items():
        if key.endswith("PortRef") and value and value != "0" and value not in port_refs:
            problems.append(f"{key} refers to unknown port: {value}")

    return problems


if __name__ == "__main__":
    found = check(sys.argv[1], sys.argv[2])
    for problem in found:
        print(problem)
    sys.exit(1 if found else 0)
