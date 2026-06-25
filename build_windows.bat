@echo off
REM Build connito-signer.exe (Windows). Run this on the machine that has Python 3.11+.
REM Produces dist\connito-signer.exe — a single-file GUI app, no console window.

setlocal
cd /d "%~dp0"

echo [1/3] Creating venv...
python -m venv .buildvenv || goto :err
call .buildvenv\Scripts\activate.bat || goto :err

echo [2/3] Installing dependencies...
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt || goto :err

echo [3/3] Building exe with PyInstaller...
REM --collect-all pulls in substrate-interface's native sr25519/bip39 binding wheels.
pyinstaller --onefile --windowed --name connito-signer ^
  --collect-all substrateinterface ^
  --collect-all scalecodec ^
  --hidden-import sr25519 ^
  --hidden-import bip39 ^
  --hidden-import ed25519_zebra ^
  sign_tool.py || goto :err

echo.
echo Done. Your app is:  dist\connito-signer.exe
goto :eof

:err
echo.
echo Build failed. See the error above.
exit /b 1
