import os
import time
import psycopg2

# =====================================================================
# CONFIGURACAO DO POSTGRESQL (LOCAL OU DOCKER COMPOSE)
# Usa as variaveis de ambiente do Docker se existirem; senao, usa local
# =====================================================================
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "postgres")


def conectar():
    # Tenta conectar ate 10 vezes caso o PostgreSQL do Docker ainda esteja iniciando
    for tentativa in range(1, 11):
        try:
            return psycopg2.connect(
                host=DB_HOST,
                port=DB_PORT,
                dbname=DB_NAME,
                user=DB_USER,
                password=DB_PASS
            )
        except psycopg2.OperationalError:
            print(f"Aguardando o banco de dados iniciar... (tentativa {tentativa}/10)")
            time.sleep(2)
    raise Exception("Nao foi possivel conectar ao PostgreSQL.")


def buscar_usuario_por_nome(conn, nome_digitado):
    cur = conn.cursor()
    cur.execute("""
        SELECT m.ra, m.nome, m.cargo, m.id_pasta, p.nome
        FROM membro AS m
        LEFT JOIN pasta AS p ON m.id_pasta = p.id_pasta
        WHERE LOWER(m.nome) = LOWER(%s);
    """, (nome_digitado.strip(),))
    usuario = cur.fetchone()
    cur.close()
    return usuario


def tem_turno_escalado(conn, ra_membro):
    cur = conn.cursor()
    cur.execute("""
        SELECT COUNT(*) FROM turno_oficina WHERE ra_gerente_escalado = %s;
    """, (ra_membro,))
    qtd = cur.fetchone()[0]
    cur.close()
    return qtd > 0


def ver_meus_dados(conn, usuario):
    ra, nome, cargo, id_pasta, nome_pasta = usuario
    cur = conn.cursor()

    print("\n" + "=" * 55)
    print(f" MEUS DADOS: {nome} (RA: {ra})")
    print("=" * 55)
    print(f"Cargo : {cargo}")
    print(f"Pasta : {nome_pasta if nome_pasta else 'Sem pasta definida'}")

    # Busca projetos do membro (INNER JOIN com alocacao e projeto)
    cur.execute("""
        SELECT pr.id_projeto, pr.nome, pr.descricao
        FROM alocacao AS a
        INNER JOIN projeto AS pr ON a.id_projeto = pr.id_projeto
        WHERE a.ra_membro = %s;
    """, (ra,))
    projetos = cur.fetchall()

    print("\nMeus Projetos:")
    if not projetos:
        print("  - Nenhum projeto alocado.")
    else:
        for id_proj, nome_proj, desc_proj in projetos:
            print(f"  - [{id_proj}] {nome_proj}: {desc_proj}")

    # Busca presencas em reunioes
    cur.execute("""
        SELECT r.titulo, r.tipo, r.data_reuniao, g.nome
        FROM registro_presenca AS rp
        INNER JOIN reuniao AS r ON rp.id_reuniao = r.id_reuniao
        INNER JOIN membro AS g ON rp.ra_gerente = g.ra
        WHERE rp.ra_membro = %s;
    """, (ra,))
    reunioes = cur.fetchall()

    print("\nMinhas Presencas em Reunioes:")
    if not reunioes:
        print("  - Nenhuma presenca em reuniao registrada.")
    else:
        for titulo, tipo, data_r, nome_gerente in reunioes:
            print(f"  - {data_r} | {titulo} ({tipo}) - Chamada por: {nome_gerente}")

    # Busca checks em turnos de oficina (cada check = 2h)
    cur.execute("""
        SELECT t.data_turno, t.horario, g.nome
        FROM registro_presenca AS rp
        INNER JOIN turno_oficina AS t ON rp.id_turno = t.id_turno
        INNER JOIN membro AS g ON rp.ra_gerente = g.ra
        WHERE rp.ra_membro = %s;
    """, (ra,))
    turnos = cur.fetchall()

    horas = len(turnos) * 2
    status_meta = "CUMPRIDA" if horas >= 2 else "PENDENTE"

    print(f"\nMeus Turnos de Oficina ({horas}h cumpridas - Meta Semanal 2h: {status_meta}):")
    if not turnos:
        print("  - Nenhum check de oficina registrado.")
    else:
        for data_t, horario, nome_gerente in turnos:
            print(f"  - {data_t} ({horario}) [+2h] - Marcado por: {nome_gerente}")

    cur.close()


def listar_todos_membros(conn):
    cur = conn.cursor()

    # Lista todos os membros, sua pasta e o total de horas de oficina
    cur.execute("""
        SELECT m.ra, m.nome, m.cargo, p.nome AS pasta,
               COUNT(rp.id_turno) * 2 AS horas_oficina
        FROM membro AS m
        LEFT JOIN pasta AS p ON m.id_pasta = p.id_pasta
        LEFT JOIN registro_presenca AS rp ON m.ra = rp.ra_membro AND rp.id_turno IS NOT NULL
        GROUP BY m.ra, m.nome, m.cargo, p.nome
        ORDER BY m.ra ASC;
    """)
    membros = cur.fetchall()

    print("\n" + "=" * 75)
    print(" LISTA COMPLETA DE MEMBROS DA EQUIPE FORMULA ROUTE")
    print("=" * 75)
    print(f"{'RA':<6} | {'Nome':<15} | {'Cargo':<18} | {'Pasta':<15} | {'Oficina'}")
    print("-" * 75)

    for ra, nome, cargo, pasta, horas in membros:
        nome_pasta = pasta if pasta else "Sem pasta"
        status = "CUMPRIDA" if horas >= 2 else "PENDENTE"
        print(f"{ra:<6} | {nome:<15} | {cargo:<18} | {nome_pasta:<15} | {horas}h ({status})")

    cur.close()


def registrar_presenca_banco(conn, ra_membro, ra_gerente, id_reuniao=None, id_turno=None):
    cur = conn.cursor()

    # Evita duplicidade de presenca na mesma reuniao ou no mesmo turno
    if id_reuniao is not None:
        cur.execute("""
            SELECT 1 FROM registro_presenca
            WHERE ra_membro = %s AND id_reuniao = %s;
        """, (ra_membro, id_reuniao))
        if cur.fetchone():
            print("\n[!] Esse membro ja possui presenca registrada nesta reuniao.")
            cur.close()
            return
    else:
        cur.execute("""
            SELECT 1 FROM registro_presenca
            WHERE ra_membro = %s AND id_turno = %s;
        """, (ra_membro, id_turno))
        if cur.fetchone():
            print("\n[!] Esse membro ja recebeu check de 2h neste turno.")
            cur.close()
            return

    # Gera o proximo id_presenca
    cur.execute("SELECT COALESCE(MAX(id_presenca), 0) + 1 FROM registro_presenca;")
    novo_id = cur.fetchone()[0]

    cur.execute("""
        INSERT INTO registro_presenca (id_presenca, ra_membro, ra_gerente, id_reuniao, id_turno)
        VALUES (%s, %s, %s, %s, %s);
    """, (novo_id, ra_membro, ra_gerente, id_reuniao, id_turno))

    conn.commit()
    cur.close()
    print("\n[OK] Presenca registrada com sucesso no banco de dados!")


def dar_presenca_reuniao_pasta(conn, usuario):
    ra_gerente, nome_gerente, cargo, id_pasta, nome_pasta = usuario
    cur = conn.cursor()

    cur.execute("""
        SELECT id_reuniao, titulo, data_reuniao
        FROM reuniao
        WHERE tipo = 'PASTA' AND id_pasta = %s
        ORDER BY id_reuniao ASC;
    """, (id_pasta,))
    reunioes = cur.fetchall()

    if not reunioes:
        print(f"\n[!] Nao ha reunioes cadastradas para a pasta {nome_pasta}.")
        cur.close()
        return

    print(f"\n--- Reunioes da Pasta {nome_pasta} ---")
    for id_r, titulo, data_r in reunioes:
        print(f"  [{id_r}] {titulo} ({data_r})")

    id_escolhido = int(input("Digite o ID da reuniao: "))

    # Mostra os membros daquela pasta
    cur.execute("""
        SELECT ra, nome FROM membro WHERE id_pasta = %s ORDER BY ra ASC;
    """, (id_pasta,))
    membros_pasta = cur.fetchall()

    print(f"\n--- Membros da Pasta {nome_pasta} ---")
    for ra_m, nome_m in membros_pasta:
        print(f"  RA {ra_m} - {nome_m}")

    ra_presente = int(input("Digite o RA do membro presente: "))
    cur.close()

    registrar_presenca_banco(conn, ra_presente, ra_gerente, id_reuniao=id_escolhido)


def dar_presenca_reuniao_geral(conn, usuario):
    ra_gerente = usuario[0]
    cur = conn.cursor()

    cur.execute("""
        SELECT id_reuniao, titulo, data_reuniao
        FROM reuniao
        WHERE tipo = 'GERAL'
        ORDER BY id_reuniao ASC;
    """)
    reunioes = cur.fetchall()

    if not reunioes:
        print("\n[!] Nao ha reunioes gerais cadastradas.")
        cur.close()
        return

    print("\n--- Reunioes Gerais ---")
    for id_r, titulo, data_r in reunioes:
        print(f"  [{id_r}] {titulo} ({data_r})")

    id_escolhido = int(input("Digite o ID da reuniao geral: "))

    cur.execute("SELECT ra, nome FROM membro ORDER BY ra ASC;")
    todos = cur.fetchall()

    print("\n--- Membros da Equipe ---")
    for ra_m, nome_m in todos:
        print(f"  RA {ra_m} - {nome_m}")

    ra_presente = int(input("Digite o RA do membro presente: "))
    cur.close()

    registrar_presenca_banco(conn, ra_presente, ra_gerente, id_reuniao=id_escolhido)


def dar_presenca_turno_oficina(conn, usuario):
    ra_gerente = usuario[0]
    cur = conn.cursor()

    cur.execute("""
        SELECT id_turno, data_turno, horario
        FROM turno_oficina
        WHERE ra_gerente_escalado = %s
        ORDER BY id_turno ASC;
    """, (ra_gerente,))
    turnos = cur.fetchall()

    if not turnos:
        print("\n[!] Voce nao esta escalado como gerente em nenhum turno de oficina.")
        cur.close()
        return

    print("\n--- Meus Turnos de Oficina Escalados ---")
    for id_t, data_t, horario in turnos:
        print(f"  [{id_t}] Data: {data_t} | Horario: {horario}")

    id_escolhido = int(input("Digite o ID do turno: "))

    cur.execute("SELECT ra, nome FROM membro ORDER BY ra ASC;")
    todos = cur.fetchall()

    print("\n--- Membros da Equipe ---")
    for ra_m, nome_m in todos:
        print(f"  RA {ra_m} - {nome_m}")

    ra_presente = int(input("Digite o RA do membro para dar o check (2h): "))
    cur.close()

    registrar_presenca_banco(conn, ra_presente, ra_gerente, id_turno=id_escolhido)


def menu_principal():
    conn = conectar()

    print("=======================================================")
    print("   SISTEMA FORMULA ROUTE UFSCar - GESTAO DE PRESENCA")
    print("=======================================================")

    nome_login = input("Digite seu nome de usuario (ex: Ana, Bruno, Carlos): ")
    usuario = buscar_usuario_por_nome(conn, nome_login)

    if not usuario:
        print("\n[!] Usuario nao encontrado no banco de dados.")
        conn.close()
        return

    ra, nome, cargo, id_pasta, nome_pasta = usuario
    escalado_oficina = tem_turno_escalado(conn, ra)

    while True:
        print("\n-------------------------------------------------------")
        print(f" Logado como: {nome} (RA: {ra}) | Cargo: {cargo}")
        print("-------------------------------------------------------")
        print("1 - Ver minha pasta, meus projetos e minhas presencas")
        print("2 - Ver lista COMPLETA de membros da equipe")

        # Opcoes que aparecem apenas dependendo de quem voce e:
        if cargo == "Gerente de Pasta":
            print(f"3 - Dar presenca em Reuniao da minha Pasta ({nome_pasta})")
        if cargo == "Gerente de RH":
            print("4 - Dar presenca em Reuniao Geral (RH)")
        if escalado_oficina:
            print("5 - Dar check de presenca (2h) em Turno de Oficina")

        print("0 - Sair")

        opcao = input("\nEscolha uma opcao: ").strip()

        if opcao == "1":
            ver_meus_dados(conn, usuario)
        elif opcao == "2":
            listar_todos_membros(conn)
        elif opcao == "3" and cargo == "Gerente de Pasta":
            dar_presenca_reuniao_pasta(conn, usuario)
        elif opcao == "4" and cargo == "Gerente de RH":
            dar_presenca_reuniao_geral(conn, usuario)
        elif opcao == "5" and escalado_oficina:
            dar_presenca_turno_oficina(conn, usuario)
        elif opcao == "0":
            print("Encerrando o sistema...")
            break
        else:
            print("\n[!] Opcao invalida ou sem permissao.")

    conn.close()


if __name__ == "__main__":
    menu_principal()
