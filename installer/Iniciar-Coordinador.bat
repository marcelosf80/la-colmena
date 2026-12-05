@echo off
setlocal
cd /d "%~dp0Coordinador"
echo.
echo ============================================
echo       LA COLMENA - COORDINADOR
echo ============================================
echo.
echo El coordinador escuchara en el puerto 8000.
echo En esta PC: http://localhost:8000/salud
echo Para otras PCs usa la IP local de esta PC.
echo.
echo No cierres esta ventana mientras uses la red.
echo.
LaColmena-Coordinador.exe
if errorlevel 1 (
  echo.
  echo El coordinador termino con un error.
  pause
)
endlocal
