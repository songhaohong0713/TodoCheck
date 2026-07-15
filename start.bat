@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Please create .venv and install requirements first.
    pause
    exit /b 1
)

start "Daily Todo" ".venv\Scripts\pythonw.exe" main.py

