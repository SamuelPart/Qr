@echo off
REM ============================================================
REM  JARVIS — build del agente Windows (.exe) con PyInstaller
REM  Resultado: dist\jarvis-windows.exe
REM ============================================================

setlocal

REM -- Asegurarse de estar en la carpeta windows-agent --
cd /d "%~dp0"

REM -- Crear/activar entorno virtual --
if not exist ".venv" (
    echo Creando entorno virtual...
    python -m venv .venv
)
call ".venv\Scripts\activate.bat"

REM -- Installar dependencias --
echo Instalando dependencias...
python -m pip install --upgrade pip
pip install -r requirements.txt

REM -- Compilar .exe (sin consola, un solo archivo) --
echo Compilando jarvis-windows.exe...
pyinstaller --noconfirm --clean \
    --onefile \
    --windowed \
    --name jarvis-windows \
    --hidden-import jarvis.llm.router \
    --hidden-import jarvis.llm.providers \
    --hidden-import jarvis.secrets \
    --hidden-import jarvis.config \
    --hidden-import jarvis.realtime \
    --hidden-import jarvis.tray \
    jarvis_windows.py

echo.
echo Build completado: dist\jarvis-windows.exe
endlocal
