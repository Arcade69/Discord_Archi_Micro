@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0test_core.ps1"
exit /b %ERRORLEVEL%
