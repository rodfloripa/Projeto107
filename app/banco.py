import sqlite3
import time


def conectar():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE livro_acoes (
            acao_id TEXT PRIMARY KEY,
            incidente_id TEXT, cliente_id TEXT, tipo_acao TEXT,
            valor REAL, moeda TEXT,
            documento_politica_id TEXT, versao_politica TEXT,
            chave_idempotencia TEXT,
            status_execucao TEXT DEFAULT 'PENDING',
            caso_externo_id TEXT,
            contador_retry INTEGER DEFAULT 0,
            criado_em REAL, atualizado_em REAL
        );
        CREATE TABLE aprovacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            acao_id TEXT, decisao TEXT,
            versao_politica TEXT, valor_aprovado REAL,
            aprovador TEXT, decidido_em REAL
        );
        CREATE TABLE rastro_execucao (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            acao_id TEXT, run_id TEXT, tipo_evento TEXT, detalhe TEXT, ts REAL
        );
    """)
    conn.commit()
    return conn


def adicionar_trace(conn, acao_id, run_id, tipo_evento, detalhe="", clock=None):
    conn.execute(
        "INSERT INTO rastro_execucao (acao_id, run_id, tipo_evento, detalhe, ts) VALUES (?,?,?,?,?)",
        (acao_id, run_id, tipo_evento, detalhe, clock() if clock else time.time()),
    )
    conn.commit()


def criar_acao(
    conn,
    *,
    acao_id,
    incidente_id,
    cliente_id,
    tipo_acao,
    valor,
    moeda,
    documento_politica_id,
    versao_politica,
    chave_idempotencia,
    clock=None,
):
    agora = clock() if clock else time.time()
    conn.execute(
        """
        INSERT INTO livro_acoes
        (acao_id, incidente_id, cliente_id, tipo_acao, valor, moeda,
         documento_politica_id, versao_politica, chave_idempotencia, status_execucao, criado_em, atualizado_em)
        VALUES (?,?,?,?,?,?,?,?,?,'PENDING',?,?)
        """,
        (
            acao_id,
            incidente_id,
            cliente_id,
            tipo_acao,
            valor,
            moeda,
            documento_politica_id,
            versao_politica,
            chave_idempotencia,
            agora,
            agora,
        ),
    )
    conn.commit()
    adicionar_trace(
        conn,
        acao_id,
        "run-init",
        "ACAO_CRIADA",
        f"intent persistida como PENDING key={chave_idempotencia[:8]}...",
    )


def obter_acao(conn, acao_id):
    cur = conn.execute("SELECT * FROM livro_acoes WHERE acao_id=?", (acao_id,))
    row = cur.fetchone()
    return dict(row) if row else None


def obter_ultima_aprovacao(conn, acao_id):
    cur = conn.execute(
        "SELECT * FROM aprovacoes WHERE acao_id=? ORDER BY id DESC LIMIT 1", (acao_id,)
    )
    row = cur.fetchone()
    return dict(row) if row else None


def adicionar_aprovacao(
    conn, acao_id, decisao, versao_politica, valor_aprovado, aprovador="gerente-1", clock=None
):
    conn.execute(
        "INSERT INTO aprovacoes (acao_id, decisao, versao_politica, valor_aprovado, aprovador, decidido_em) VALUES (?,?,?,?,?,?)",
        (
            acao_id,
            decisao,
            versao_politica,
            valor_aprovado,
            aprovador,
            clock() if clock else time.time(),
        ),
    )
    conn.commit()


def definir_status(conn, acao_id, status, clock=None, run_id="run-main"):
    agora = clock() if clock else time.time()
    conn.execute(
        "UPDATE livro_acoes SET status_execucao=?, atualizado_em=? WHERE acao_id=?",
        (status, agora, acao_id),
    )
    conn.commit()
    adicionar_trace(conn, acao_id, run_id, f"ESTADO->{status}")


def incrementar_retry(conn, acao_id):
    conn.execute(
        "UPDATE livro_acoes SET contador_retry = contador_retry + 1 WHERE acao_id=?",
        (acao_id,),
    )
    conn.commit()


def obter_trace_df(conn):
    import pandas as pd

    return pd.read_sql_query("SELECT * FROM rastro_execucao ORDER BY id", conn)
