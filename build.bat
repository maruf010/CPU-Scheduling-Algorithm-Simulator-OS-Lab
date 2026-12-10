@echo off
echo Building CPU Scheduling Algorithm Simulator...
g++ -std=c++17 -O2 -Wall -Wextra src\main.cpp -o simulator.exe
if errorlevel 1 (
    echo Build failed. Check that g++ is installed and added to PATH.
    pause
    exit /b 1
)
echo Build successful. Run simulator.exe
pause
