@echo off
rem Builds a single double-clickable CPUSchedulerDesktop.exe (needs internet once for PyInstaller)
cd /d "%~dp0"
python -m pip install --upgrade pyinstaller || goto :fail
python -m PyInstaller --noconfirm --onefile --windowed --add-data "engine;engine" --name CPUSchedulerDesktop main.py || goto :fail
echo.
echo Done: dist\CPUSchedulerDesktop.exe  (scheduler.db will be created next to the exe)
pause
exit /b 0
:fail
echo Build failed.
pause
exit /b 1
