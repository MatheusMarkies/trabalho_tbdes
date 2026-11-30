echo Resetando o banco de dados (apagando dados antigos e recriando tabelas)...
docker compose down -v
docker compose up -d --wait db
if errorlevel 1 (
    echo [ERRO] Falha ao resetar o banco de dados.
    pause
    exit /b 1
)

echo.
echo Banco de dados resetado com sucesso!
pause