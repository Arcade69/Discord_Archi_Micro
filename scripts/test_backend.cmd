@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0test_backend.ps1"
exit /b %ERRORLEVEL%
