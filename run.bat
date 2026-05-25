@echo off
where python >nul 2>&1 || (echo Python not found. Install from https://python.org && pause && exit /b 1)
python -m pip install pygame --quiet
python main.py
pause
