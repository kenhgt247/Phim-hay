@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 echo Chay MO_PHIM_HAY.cmd truoc.
 pause
 exit /b 1
)
.venv\Scripts\python.exe -m pip install vieneu==3.8.7
pause
