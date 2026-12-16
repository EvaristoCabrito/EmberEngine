@echo off
rem MateforU: ambiente proprio (.venv-gpu), separado do build\ml que a fila usa.
cd /d "%~dp0"
set PY=C:\Users\evari\AppData\Local\Programs\Python\Python312\python.exe
if not exist .venv-gpu\Scripts\python.exe "%PY%" -m venv .venv-gpu || exit /b 1
set V=.venv-gpu\Scripts\python.exe
%V% -m pip install --upgrade pip || exit /b 1
%V% -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 || exit /b 1
%V% -m pip install -r requirements-gpu.txt || exit /b 1
%V% -m pip freeze > instalado.txt
echo FIM-OK
