@echo off
setlocal
cd /d "%~dp0Nodo"
echo.
echo ============================================
echo           LA COLMENA - NODO
echo ============================================
echo.
set /p COORDINADOR=URL del coordinador (ej. http://192.168.1.10:8000):
if "%COORDINADOR%"=="" set COORDINADOR=http://localhost:8000
set /p MODELO=Identificador del modelo (ej. prueba-1):
if "%MODELO%"=="" (
  echo Debes indicar un identificador para el modelo.
  pause
  exit /b 1
)
echo.
echo ATENCION: sin llama-server y archivo GGUF el nodo usa el motor SIMULADO.
echo Para inferencia real consulta la guia incluida.
echo.
nodo-escritorio.exe --coordinador "%COORDINADOR%" --nodo-id "%COMPUTERNAME%" --modelo-hash "%MODELO%" --posicion 0 --ram-max-mb 4096 --cpu-max-pct 50
if errorlevel 1 (
  echo.
  echo El nodo termino con un error.
  pause
)
endlocal
