@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ativar-semantica.ps1" %*
if errorlevel 1 pause
pause
