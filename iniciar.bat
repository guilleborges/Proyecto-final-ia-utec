@echo off
cd /d "%~dp0"
echo Iniciando Centro Horizonte...
rem Quita el contenedor "n8n" creado a mano antes (si existe) para liberar el puerto 5678.
docker rm -f n8n >nul 2>&1
docker compose up -d
echo.
echo --- Configuracion de n8n ---
docker compose logs n8n-setup --no-log-prefix
echo.
echo Esperando al procesador...
docker compose wait procesador >nul 2>&1
echo --- Resultado del procesador ---
docker compose logs procesador --no-log-prefix
echo.
echo n8n queda prendido en http://localhost:5678
echo Resultados en data\state.json
pause
