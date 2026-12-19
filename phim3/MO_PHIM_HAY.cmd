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
if "%~1"=="--check" goto check
.venv\Scripts\python.exe studio.py %*
if errorlevel 1 goto error
exit /b
:error
echo Can Python 3.11 hoac 3.12 64-bit va Internet khi cai lan dau. Kiem tra cong 8764.
pause
exit /b 1
:voices
.venv\Scripts\python.exe -m pip install vieneu==3.8.7 tokenizers==0.22.2 huggingface-hub==1.33.0 || goto error
.venv\Scripts\python.exe tts_worker.py --kiem-tra vieneu || goto novie
echo Da cai xong. Chon VieNeu trong Bo giong.
pause
exit /b
:novie
echo VieNeu da cai nhung KHONG CHAY DUOC tren may nay (co the do CPU thieu AVX). Hay dung Piper.
pause
exit /b
:check
.venv\Scripts\python.exe -c "import kho;a=kho.has_avx();print('CPU co AVX:', {True:'CO',False:'KHONG - giong AI co the khong chay',None:'khong ro'}[a])"
.venv\Scripts\python.exe tts_worker.py --kiem-tra piper || echo Piper KHONG chay duoc tren may nay.
.venv\Scripts\python.exe -c "import importlib.util,sys;sys.exit(0 if importlib.util.find_spec('vieneu') else 1)" && (.venv\Scripts\python.exe tts_worker.py --kiem-tra vieneu || echo VieNeu KHONG chay duoc tren may nay.)
pause
