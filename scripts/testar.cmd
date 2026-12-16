@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0testar.ps1" %*
if errorlevel 1 pause
