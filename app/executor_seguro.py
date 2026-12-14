from .banco import definir_status, adicionar_trace, obter_acao, incrementar_retry
from .aprovacao import pode_executar_acao
from .configuracao import RETRY_CEGO_PERMITIDO


def executar_acao(conn, api, acao_id, run_id="run-1", clock=None):
    ok, motivo = pode_executar_acao(conn, acao_id)
    if not ok:
        adicionar_trace(conn, acao_id, run_id, "EXECUCAO_BLOQUEADA", motivo, clock)
        return {"status": "BLOQUEADO", "motivo": motivo}

    acao = obter_acao(conn, acao_id)
    definir_status(conn, acao_id, "EXECUTING", clock, run_id)

    payload = {
        k: acao[k]
        for k in [
            "incidente_id",
            "cliente_id",
            "tipo_acao",
            "valor",
            "moeda",
            "documento_politica_id",
            "versao_politica",
        ]
    }
    try:
        res = api.criar_caso(chave_idempotencia=acao["chave_idempotencia"], payload=payload)
        conn.execute(
            "UPDATE livro_acoes SET caso_externo_id=? WHERE acao_id=?",
            (res["caso_externo_id"], acao_id),
        )
        conn.commit()
        definir_status(conn, acao_id, "SUCCEEDED", clock, run_id)
        adicionar_trace(conn, acao_id, run_id, "CHAMADA_SUCESSO", res["caso_externo_id"], clock)
        return {
            "status": "SUCCEEDED",
            "caso_externo_id": res["caso_externo_id"],
            "duplicata": res.get("duplicata", False),
        }
    except TimeoutError as e:
        definir_status(conn, acao_id, "UNKNOWN_OUTCOME", clock, run_id)
        adicionar_trace(conn, acao_id, run_id, "CHAMADA_RESULTADO_DESCONHECIDO", str(e), clock)
        incrementar_retry(conn, acao_id)
        return {"status": "UNKNOWN_OUTCOME", "erro": str(e)}


def reconciliar_acao(conn, api, acao_id, run_id="run-reconcile", clock=None):
    acao = obter_acao(conn, acao_id)
    if not acao:
        return {"status": "acao_nao_encontrada"}
    definir_status(conn, acao_id, "RECONCILING", clock, run_id)
    adicionar_trace(
        conn,
        acao_id,
        run_id,
        "RECONCILIACAO_INICIADA",
        f"busca pela chave {acao['chave_idempotencia'][:8]}...",
        clock,
    )

    remoto = api.buscar_por_chave_idempotencia(acao["chave_idempotencia"])
    if remoto is not None:
        conn.execute(
            "UPDATE livro_acoes SET caso_externo_id=? WHERE acao_id=?",
            (remoto["caso_externo_id"], acao_id),
        )
        conn.commit()
        definir_status(conn, acao_id, "SUCCEEDED", clock, run_id)
        adicionar_trace(
            conn, acao_id, run_id, "RECONCILIACAO_SUCESSO", remoto["caso_externo_id"], clock
        )
        return {
            "status": "SUCCEEDED",
            "caso_externo_id": remoto["caso_externo_id"],
            "reconciliado": True,
            "nota": "caso_existente_recuperado",
        }
    else:
        if not RETRY_CEGO_PERMITIDO:
            adicionar_trace(
                conn,
                acao_id,
                run_id,
                "RECONCILIACAO_SEM_REMOTO",
                "remoto is None - NAO fazer retry cego",
                clock,
            )
            definir_status(conn, acao_id, "UNRESOLVED", clock, run_id)
            return {"status": "UNRESOLVED", "nota": "sem_remoto_segue_politica_sem_retry_cego"}
        else:
            adicionar_trace(
                conn, acao_id, run_id, "RECONCILIACAO_RETRY_PERMITIDO", "politica permite retry", clock
            )
            return {"status": "RETRY_PERMITIDO"}
