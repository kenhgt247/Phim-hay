@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 py -3.12 -m venv .venv || py -3.11 -m venv .venv || python -m venv .venv || goto error
)
if not exist ".venv\ready4" (
 .venv\Scripts\python.exe -m pip install -r requirements.txt || goto error
 echo OK>.venv\ready4
)
if "%~1"=="--voices" goto voices
.venv\Scripts\python.exe studio.py %*
if errorlevel 1 goto error
exit /b
:error
echo Can Python 3.11 hoac 3.12 64-bit va Internet khi cai lan dau. Kiem tra cong 8764.
pause
:voices
.venv\Scripts\python.exe -m pip install vieneu==3.8.7 tokenizers==0.22.2 huggingface-hub==1.33.0 || goto error
.venv\Scripts\python.exe -c "from studio import vie; vie()" || goto error
echo Da cai xong. Chon VieNeu trong Bo giong.
pause
