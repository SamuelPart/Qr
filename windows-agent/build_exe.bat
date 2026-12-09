@echo off
REM JARVIS Windows Agent — compila jarvis-windows.exe (un solo archivo)
REM Requiere: Python 3.11+ y dependencias instaladas (pip install -r requirements.txt)

setlocal
cd /d %~dp0

echo Instalando dependencias...
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
  echo [ERROR] No se pudieron instalar las dependencias.
  pause
  exit /b 1
)

echo Compilando con PyInstaller...
pyinstaller --noconfirm --clean jarvis.spec
if errorlevel 1 (
  echo [ERROR] La compilacion fallo.
  pause
  exit /b 1
)

echo.
echo Listo: dist\jarvis-windows.exe
echo Copia config.example.json como config.json junto al .exe y completalo.
pause
