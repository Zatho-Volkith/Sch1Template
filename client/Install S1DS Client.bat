@echo off
rem Double-click launcher: runs the installer next to this file. Windows blocks
rem double-clicked .ps1 files by default, so this starts PowerShell for it.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install-S1DS-Client.ps1"
pause
