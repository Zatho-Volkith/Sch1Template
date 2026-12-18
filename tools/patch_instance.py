"""Copy chosen settings from this template into an existing AMP instance.

Purpose: an AMP instance keeps its own copy of the template (GenericModule.kvp),
made when the instance was created, so later template fixes never reach it.
This replaces (or adds) the named keys in that copy with the template's values,
inlining any @IncludeJson[...] file as compact JSON, the way AMP stores it.
Stop the instance before running this; a backup is written next to the file.

Usage: python3 patch_instance.py <template_dir> <instance GenericModule.kvp> KEY [KEY ...]
"""
import json
import os
import re
import shutil
import sys

INCLUDE = re.compile(r"^@IncludeJson\[([^\]]+)\]$")


def template_values(template_dir):
    """Read schedule-i.kvp and resolve @IncludeJson values to compact JSON."""
    values = {}
    with open(os.path.join(template_dir, "schedule-i.kvp"), encoding="utf-8") as f:
        for line in f:
            if "=" in line:
                key, value = line.rstrip("\r\n").split("=", 1)
                include = INCLUDE.match(value)
                if include:
                    with open(os.path.join(template_dir, include.group(1)), encoding="utf-8") as j:
                        value = json.dumps(json.load(j), separators=(",", ":"))
                values[key] = value
    return values


def patch(template_dir, instance_kvp, keys):
    values = template_values(template_dir)
    with open(instance_kvp, encoding="utf-8", newline="") as f:
        lines = f.read().splitlines(keepends=True)
    newline = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    shutil.copy2(instance_kvp, instance_kvp + ".prepatch")
    for key in keys:
        new_line = f"{key}={values[key]}{newline}"
        for i, line in enumerate(lines):
            if line.startswith(key + "="):
                lines[i] = new_line
                break
        else:
            lines.append(new_line)
        print("patched", key)
    with open(instance_kvp, "w", encoding="utf-8", newline="") as f:
        f.write("".join(lines))


if __name__ == "__main__":
    patch(sys.argv[1], sys.argv[2], sys.argv[3:])
