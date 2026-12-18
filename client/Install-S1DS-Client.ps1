<#
Installs what a Windows player needs to join the Schedule I dedicated server:
  1. MelonLoader (mod loader) into the Schedule I game folder
  2. The S1DS (DedicatedServerMod) Mono client mod into the game's Mods folder

The versions below must match the server. Change them here when the server is updated.

Run it by double-clicking "Install S1DS Client.bat" (next to this file).
Optional parameters, mainly for testing:
  -GameDir   the Schedule I folder (skips the Steam lookup)
  -SteamPath the Steam folder (skips the registry lookup)
#>
param(
    [string]$GameDir = "",
    [string]$SteamPath = ""
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # makes Invoke-WebRequest much faster
# Windows PowerShell 5.1 may default to old TLS versions that GitHub refuses.
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

# ---- Versions: keep these the same as the server ----
$MelonLoaderVersion = "v0.7.2"
$S1DSVersion        = "v1.1.7"
# ---- The server address to show at the end (edit before sharing) ----
$ServerAddress      = "192.168.1.147:38465"

$AppId = "3164500"   # Schedule I's Steam app id

function Find-SteamPath {
    # Steam stores its install folder in the registry.
    $key = Get-ItemProperty -Path "HKCU:\Software\Valve\Steam" -ErrorAction SilentlyContinue
    if ($key -and $key.SteamPath) { return $key.SteamPath }
    return ""
}

function Find-GameDir([string]$steam) {
    # Steam can have several library folders; libraryfolders.vdf lists them
    # and which games each one holds. Find the one that has Schedule I.
    $vdf = Join-Path $steam "steamapps/libraryfolders.vdf"
    if (-not (Test-Path $vdf)) { return "" }
    $library = ""
    foreach ($line in Get-Content $vdf) {
        if ($line -match '"path"\s+"(.+)"') { $library = $Matches[1] -replace '\\\\', '\' }
        if ($line -match "`"$AppId`"" -and $library) {
            $dir = Join-Path $library "steamapps/common/Schedule I"
            if (Test-Path (Join-Path $dir "Schedule I.exe")) { return $dir }
        }
    }
    return ""
}

function Get-Branch([string]$gameDir) {
    # The app manifest (two folders up from the game) records the Steam beta branch.
    $manifest = Join-Path $gameDir "../../appmanifest_$AppId.acf"
    if (-not (Test-Path $manifest)) { return "unknown" }
    $text = Get-Content $manifest -Raw
    if ($text -match '"BetaKey"\s+"([^"]*)"') { return $Matches[1] }
    return "public"
}

function Install-Zip([string]$url, [string]$destination) {
    # Download a zip to a temp file and unpack it over the destination folder.
    $zip = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName() + ".zip")
    Write-Host "  Downloading $url"
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $zip
    Expand-Archive -Path $zip -DestinationPath $destination -Force
    Remove-Item $zip
}

Write-Host "Schedule I dedicated server - client setup" -ForegroundColor Cyan

# 1. Find the game.
if (-not $GameDir) {
    if (-not $SteamPath) { $SteamPath = Find-SteamPath }
    if ($SteamPath) { $GameDir = Find-GameDir $SteamPath }
}
if (-not $GameDir -or -not (Test-Path (Join-Path $GameDir "Schedule I.exe"))) {
    Write-Host "Could not find Schedule I automatically."
    $GameDir = Read-Host "Paste the Schedule I folder (the one containing 'Schedule I.exe')"
    $GameDir = $GameDir.Trim('"', ' ')
    if (-not (Test-Path (Join-Path $GameDir "Schedule I.exe"))) {
        throw "'Schedule I.exe' is not in $GameDir"
    }
}
Write-Host "Game folder: $GameDir"

# 2. The server runs the Mono build, which is Steam's "alternate" beta branch.
$branch = Get-Branch $GameDir
if ($branch -ne "alternate") {
    Write-Host ""
    Write-Host "Your game is on the '$branch' branch, but the server needs the 'alternate' branch." -ForegroundColor Yellow
    Write-Host "In Steam: right-click Schedule I > Properties > Betas > choose 'alternate',"
    Write-Host "wait for the download to finish, then run this installer again."
    exit 1
}

# 3. The game must be closed while files are replaced.
if (Get-Process -Name "Schedule I" -ErrorAction SilentlyContinue) {
    throw "Schedule I is running. Close it and run this installer again."
}

# 4. MelonLoader: version.dll + MelonLoader folder go straight into the game folder.
Write-Host "Installing MelonLoader $MelonLoaderVersion..."
Install-Zip "https://github.com/LavaGang/MelonLoader/releases/download/$MelonLoaderVersion/MelonLoader.x64.zip" $GameDir

# 5. S1DS client: unpack to a temp folder, then copy only the client DLL into Mods.
Write-Host "Installing S1DS client $S1DSVersion..."
$staging = Join-Path ([IO.Path]::GetTempPath()) ("s1ds-" + [IO.Path]::GetRandomFileName())
Install-Zip "https://github.com/ifBars/S1DedicatedServers/releases/download/$S1DSVersion/Mono-Client.zip" $staging
$mods = Join-Path $GameDir "Mods"
New-Item -ItemType Directory -Force -Path $mods | Out-Null
# Remove any S1DS files from another runtime or a server package; a client needs only this one.
Get-ChildItem $mods -Filter "DedicatedServerMod_*.dll" | Remove-Item -Force
Copy-Item (Join-Path $staging "Mods/DedicatedServerMod_Mono_Client.dll") $mods -Force
Remove-Item $staging -Recurse -Force

Write-Host ""
Write-Host "Done." -ForegroundColor Green
Write-Host "Start Schedule I from Steam (the first start with MelonLoader takes longer),"
Write-Host "click 'Dedicated Servers' in the main menu, and connect to:  $ServerAddress"
