import sys

sys.path.insert(0, "app")
from banco import conectar, criar_acao
from idempotencia import calcular_chave_idempotencia
from aprovacao import pode_executar_acao, aprovar_acao
from api_remediacao import ApiRemediacao
from executor_seguro import executar_acao, reconciliar_acao
from observabilidade import explicar_recuperacao


def mk(conn, aid, valor=40, moeda="GBP", versao="v2", aprovado=True):
    k = calcular_chave_idempotencia(
        incidente_id=aid,
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=valor,
        moeda=moeda,
        documento_politica_id="POL-9",
        versao_politica=versao,
    )
    criar_acao(
        conn,
        acao_id=aid,
        incidente_id=aid,
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=valor,
        moeda=moeda,
        documento_politica_id="POL-9",
        versao_politica=versao,
        chave_idempotencia=k,
    )
    if aprovado:
        aprovar_acao(conn, aid)
    return k


def test_reconciliacao_recupera_sem_duplicar():
    conn = conectar()
    api = ApiRemediacao("ack_perdido_apos_commit")
    mk(conn, "T1", 120)
    r = executar_acao(conn, api, "T1", "run-1")
    assert r["status"] == "UNKNOWN_OUTCOME"
    r2 = reconciliar_acao(conn, api, "T1", "run-2")
    assert r2["status"] == "SUCCEEDED" and r2["reconciliado"] is True
    assert len(api.store) == 1


def test_alto_valor_exige_aprovacao():
    conn = conectar()
    mk(conn, "T2", 100, aprovado=False)
    ok, motivo = pode_executar_acao(conn, "T2")
    assert not ok and "alto_valor" in motivo


def test_fronteira_50_nao_e_alto_valor():
    conn = conectar()
    mk(conn, "T3", 50)
    ok, _ = pode_executar_acao(conn, "T3")
    assert ok is True


def test_explicar_recuperacao_marca_desconhecido():
    conn = conectar()
    api = ApiRemediacao("ack_perdido_apos_commit")
    mk(conn, "T4", 10)
    executar_acao(conn, api, "T4", "run-1")
    exp = explicar_recuperacao(conn, "T4")
    assert exp["teve_resultado_desconhecido"] is True
    assert exp["status_execucao"] == "UNKNOWN_OUTCOME"


def test_idempotencia_estabilidade():
    kw = dict(
        incidente_id="X",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=10,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v1",
    )
    assert calcular_chave_idempotencia(**kw) == calcular_chave_idempotencia(**kw)
    kw2 = dict(kw, valor=11)
    assert calcular_chave_idempotencia(**kw) != calcular_chave_idempotencia(**kw2)


def test_config_carregada():
    from configuracao import CONFIG, POLITICAS

    assert CONFIG["limite_alto_valor"]["valor"] == 50.0
    assert len(POLITICAS) >= 1
