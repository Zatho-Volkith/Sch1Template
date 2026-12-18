#!/bin/bash
# Tests Install-S1DS-Client.ps1 inside a PowerShell container with fake Steam folders.
# Downloads the real MelonLoader and S1DS zips from GitHub.
# Usage (on a machine with Docker): bash client/test_installer.sh
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$(mktemp -d)"
FAILS=0

# Build a fake Steam install: library at $1, game on Steam branch $2.
fake_steam() {
    local root="$WORK/$1" branch="$2"
    mkdir -p "$root/steam/steamapps" "$root/lib/steamapps/common/Schedule I/Mods"
    printf '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"/w/%s/lib"\n\t\t"apps"\n\t\t{\n\t\t\t"3164500"\t\t"1"\n\t\t}\n\t}\n}\n' "$1" \
        > "$root/steam/steamapps/libraryfolders.vdf"
    printf '"AppState"\n{\n\t"UserConfig"\n\t{\n\t\t"BetaKey"\t\t"%s"\n\t}\n}\n' "$branch" \
        > "$root/lib/steamapps/appmanifest_3164500.acf"
    touch "$root/lib/steamapps/common/Schedule I/Schedule I.exe"
    # A stale server DLL that the installer must remove.
    touch "$root/lib/steamapps/common/Schedule I/Mods/DedicatedServerMod_Mono_Server.dll"
}

# Run the installer in the container; prints its output, returns its exit code.
run() {
    docker run --rm -v "$HERE:/c:ro" -v "$WORK:/w" mcr.microsoft.com/powershell:latest \
        pwsh -NoProfile -File /c/Install-S1DS-Client.ps1 "$@" 2>&1
}

check() {   # check <description> <command...>
    if "${@:2}"; then echo "PASS: $1"; else echo "FAIL: $1"; FAILS=$((FAILS+1)); fi
}

# Case 1: game on the alternate branch, found through libraryfolders.vdf.
fake_steam ok alternate
out="$(run -SteamPath /w/ok/steam)"; code=$?
G="$WORK/ok/lib/steamapps/common/Schedule I"
check "alternate branch installs (exit 0)" test $code -eq 0
check "MelonLoader version.dll installed" test -f "$G/version.dll"
check "MelonLoader folder installed" test -d "$G/MelonLoader"
check "client mod installed" test -f "$G/Mods/DedicatedServerMod_Mono_Client.dll"
check "stale server DLL removed" test ! -e "$G/Mods/DedicatedServerMod_Mono_Server.dll"
check "prints the server address" grep -q "192.168.1.147:38465" <<<"$out"

# Case 2: game on the public branch: stop with instructions, install nothing.
fake_steam wrong public
out="$(run -SteamPath /w/wrong/steam)"; code=$?
check "public branch refused (exit 1)" test $code -eq 1
check "explains how to switch branch" grep -q "alternate" <<<"$out"
check "nothing installed on wrong branch" test ! -e "$WORK/wrong/lib/steamapps/common/Schedule I/version.dll"

# Case 3: game folder given directly.
fake_steam direct alternate
run -GameDir "/w/direct/lib/steamapps/common/Schedule I" >/dev/null; code=$?
check "-GameDir install works" test $code -eq 0 -a -f "$WORK/direct/lib/steamapps/common/Schedule I/Mods/DedicatedServerMod_Mono_Client.dll"

# Files were created as root inside the container, so remove them from inside it too.
docker run --rm -v "$WORK:/w" mcr.microsoft.com/powershell:latest rm -rf /w/ok /w/wrong /w/direct
rm -rf "$WORK"
echo "failures: $FAILS"
exit $FAILS
