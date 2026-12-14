from .configuracao import LIMITE_MOEDA, LIMITE_VALOR


def pode_executar_acao(conn, acao_id):
    from .banco import obter_acao, obter_ultima_aprovacao

    acao = obter_acao(conn, acao_id)
    if acao is None:
        return (False, "acao_nao_encontrada")
    if acao["status_execucao"] != "APPROVED":
        return (False, f"estado_nao_aprovado:{acao['status_execucao']}")
    alto_valor = acao["moeda"] == LIMITE_MOEDA and acao["valor"] > LIMITE_VALOR
    if alto_valor:
        aprovacao = obter_ultima_aprovacao(conn, acao_id)
        if aprovacao is None or aprovacao["decisao"] != "APPROVED":
            return (False, "alto_valor_exige_aprovacao")
        if aprovacao["versao_politica"] != acao["versao_politica"]:
            return (False, "aprovacao_versao_politica_divergente")
        if aprovacao["valor_aprovado"] != acao["valor"]:
            return (False, "aprovacao_valor_divergente")
    return (True, "ok")


def aprovar_acao(conn, acao_id, clock=None):
    from .banco import obter_acao, adicionar_aprovacao, definir_status

    acao = obter_acao(conn, acao_id)
    if not acao:
        return False
    adicionar_aprovacao(
        conn, acao_id, "APPROVED", acao["versao_politica"], acao["valor"], clock=clock
    )
    definir_status(conn, acao_id, "APPROVED", clock=clock)
    return True
