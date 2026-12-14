from .banco import obter_trace_df, obter_acao


def explicar_recuperacao(conn, acao_id):
    df = obter_trace_df(conn)
    df = df[df["acao_id"] == acao_id]
    eventos = list(df["tipo_evento"])
    acao = obter_acao(conn, acao_id)
    return {
        "acao_id": acao_id,
        "runs": sorted(set(df["run_id"])),
        "teve_resultado_desconhecido": "CHAMADA_RESULTADO_DESCONHECIDO" in eventos,
        "reconciliado": "RECONCILIACAO_SUCESSO" in eventos,
        "ultimo_evento": eventos[-1] if eventos else None,
        "status_execucao": acao["status_execucao"] if acao else None,
        "caso_externo_id": acao["caso_externo_id"] if acao else None,
        "contador_retry": acao["contador_retry"] if acao else None,
    }
