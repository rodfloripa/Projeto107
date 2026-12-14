from .banco import conectar, criar_acao
from .idempotencia import calcular_chave_idempotencia
from .aprovacao import aprovar_acao, pode_executar_acao
from .api_remediacao import ApiRemediacao
from .executor_seguro import executar_acao, reconciliar_acao
from .observabilidade import explicar_recuperacao
from .configuracao import CONFIG, POLITICAS


def cabecalho(t):
    print("\n" + "=" * 70 + f"\n{t}\n" + "=" * 70)


def main():
    print(f"Config carregada: limite {CONFIG['limite_alto_valor']}, modo API {CONFIG['api']['modo_padrao']}")
    print(f"Politicas carregadas: {[p['documento'] + ' ' + p['versao'] for p in POLITICAS]}")

    cabecalho("1. Caminho feliz")
    conn = conectar()
    api = ApiRemediacao()
    chave = calcular_chave_idempotencia(
        incidente_id="INC-1",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=40,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v2",
    )
    criar_acao(
        conn,
        acao_id="A1",
        incidente_id="INC-1",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=40,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v2",
        chave_idempotencia=chave,
    )
    aprovar_acao(conn, "A1")
    print(executar_acao(conn, api, "A1", "run-1"))
    print(explicar_recuperacao(conn, "A1"))

    cabecalho("2. Ack perdido apos commit -> reconciliacao sem duplicar")
    conn = conectar()
    api = ApiRemediacao("ack_perdido_apos_commit")
    chave = calcular_chave_idempotencia(
        incidente_id="INC-2",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=120,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v2",
    )
    criar_acao(
        conn,
        acao_id="A2",
        incidente_id="INC-2",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=120,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v2",
        chave_idempotencia=chave,
    )
    aprovar_acao(conn, "A2")
    print(executar_acao(conn, api, "A2", "run-1"))
    print("reconciliacao:", reconciliar_acao(conn, api, "A2", "run-2"))
    print("tamanho do store (deve ser 1):", len(api.store))
    print(explicar_recuperacao(conn, "A2"))

    cabecalho("3. Retry cego vs retry seguro")
    conn = conectar()
    api = ApiRemediacao("ok")
    chave = calcular_chave_idempotencia(
        incidente_id="INC-3",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=10,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v1",
    )
    criar_acao(
        conn,
        acao_id="A3",
        incidente_id="INC-3",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=10,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v1",
        chave_idempotencia=chave,
    )
    aprovar_acao(conn, "A3")
    print("1a chamada:", executar_acao(conn, api, "A3", "run-1"))
    print("2a chamada segura com MESMA chave:", api.criar_caso(chave_idempotencia=chave, payload={}))
    print("tamanho do store (deve ser 1):", len(api.store))

    cabecalho("4. Gate de aprovacao")
    conn = conectar()

    def mk(aid, valor):
        k = calcular_chave_idempotencia(
            incidente_id=aid,
            cliente_id="C-1046",
            tipo_acao="CREDIT",
            valor=valor,
            moeda="GBP",
            documento_politica_id="POL-9",
            versao_politica="v2",
        )
        criar_acao(
            conn,
            acao_id=aid,
            incidente_id=aid,
            cliente_id="C-1046",
            tipo_acao="CREDIT",
            valor=valor,
            moeda="GBP",
            documento_politica_id="POL-9",
            versao_politica="v2",
            chave_idempotencia=k,
        )

    mk("B1", 100)
    print("B1 100 sem aprovacao:", pode_executar_acao(conn, "B1"))
    mk("B2", 50)
    aprovar_acao(conn, "B2")
    print("B2 50 com aprovacao:", pode_executar_acao(conn, "B2"))

    cabecalho("5. Lag de replica - sem remoto -> UNRESOLVED")
    conn = conectar()
    api = ApiRemediacao("ack_perdido_apos_commit")
    chave = calcular_chave_idempotencia(
        incidente_id="INC-5",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=200,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v2",
    )
    criar_acao(
        conn,
        acao_id="A5",
        incidente_id="INC-5",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=200,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v2",
        chave_idempotencia=chave,
    )
    aprovar_acao(conn, "A5")
    print(executar_acao(conn, api, "A5", "run-1"))
    api.modo = "lag_replica_busca"
    print(reconciliar_acao(conn, api, "A5", "run-2"))
    print(explicar_recuperacao(conn, "A5"))

    cabecalho("6. Idempotencia")
    k1 = calcular_chave_idempotencia(
        incidente_id="INC-6",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=10,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v1",
    )
    k2 = calcular_chave_idempotencia(
        incidente_id="INC-6",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=10,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v1",
    )
    k3 = calcular_chave_idempotencia(
        incidente_id="INC-6",
        cliente_id="C-1046",
        tipo_acao="CREDIT",
        valor=11,
        moeda="GBP",
        documento_politica_id="POL-9",
        versao_politica="v1",
    )
    print("k1==k2:", k1 == k2, "| k1!=k3:", k1 != k3)


if __name__ == "__main__":
    main()
