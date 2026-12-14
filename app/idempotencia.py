import hashlib


def calcular_chave_idempotencia(
    *,
    incidente_id: str,
    cliente_id: str,
    tipo_acao: str,
    valor: float,
    moeda: str,
    documento_politica_id: str,
    versao_politica: str,
) -> str:
    canonico = "|".join([
        incidente_id,
        cliente_id,
        tipo_acao,
        f"{valor:.2f}",
        moeda,
        documento_politica_id,
        versao_politica,
    ])
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()
