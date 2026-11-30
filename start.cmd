echo Subindo o banco de dados...
docker compose up -d --wait db
if errorlevel 1 (
    echo [ERRO] Falha ao iniciar o banco de dados.
    pause
    exit /b 1
)

echo Iniciando o sistema Python...
docker compose run --rm --build app
pause