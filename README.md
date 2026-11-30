# Sistema de Gestão de Presença e Projetos — Fórmula Route UFSCar

## Ideia Geral

Sistema em Python com banco de dados PostgreSQL para centralizar o controle de membros, pastas, projetos e presenças da equipe **Fórmula Route UFSCar**.

No login (pelo nome do membro), o sistema identifica o cargo e libera as opções correspondentes:
- **Qualquer membro:** consulta sua pasta, seus projetos, suas presenças e a lista completa da equipe.
- **Gerente de Pasta:** registra presenças em reuniões da própria pasta.
- **Gerente de RH:** registra presenças em reuniões gerais da equipe.
- **Gerente escalado na oficina:** registra o check de presença em turnos de oficina (cada check contabiliza 2 horas e cumpre a meta semanal).

---

## Tabelas do Banco de Dados (`banco.sql`)

- **`pasta`**: armazena as áreas/subsistemas da equipe (ex.: Eletrônica, Aerodinâmica, RH).
- **`membro`**: cadastra os integrantes da equipe com RA, nome, cargo (Membro, Gerente de Pasta ou Gerente de RH) e a pasta à qual pertencem.
- **`projeto`**: armazena os projetos desenvolvidos pela equipe (nome e descrição).
- **`alocacao`**: tabela associativa (N:N) que liga cada membro aos projetos em que atua.
- **`reuniao`**: registra as reuniões da equipe, podendo ser do tipo `GERAL` (`id_pasta` nulo) ou `PASTA` (vinculada a uma pasta específica).
- **`turno_oficina`**: armazena os turnos presenciais na oficina (data, horário e o RA do gerente escalado).
- **`registro_presenca`**: registra cada presença, ligando o membro presente (`ra_membro`), o gerente que fez a chamada (`ra_gerente`) e a atividade (`id_reuniao` ou `id_turno`).

---

## Comandos Principais (Docker)

> Certifique-se de que o **Docker Desktop** esteja aberto antes de rodar os comandos.

### Subir o banco de dados
```powershell
docker compose up -d db
```

### Executar o sistema (menu interativo no terminal)
```powershell
docker compose run --rm --build app
```
*(Nas próximas execuções, se não alterar o `app.py`, pode rodar sem `--build`: `docker compose run --rm app`)*

### Parar os containers (mantendo os dados salvos)
```powershell
docker compose down
```

### Resetar o banco de dados do zero
```powershell
docker compose down -v
docker compose up -d db
```
*(Ou, com o banco já rodando, reexecutar o SQL diretamente:)*
```powershell
docker exec formula_db psql -U postgres -d formula_route -f /docker-entrypoint-initdb.d/banco.sql
```
