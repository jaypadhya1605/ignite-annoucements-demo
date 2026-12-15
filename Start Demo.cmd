@echo off
setlocal
cd /d "%~dp0"
python -B present.py
if errorlevel 1 pause
