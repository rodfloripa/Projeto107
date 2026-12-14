import json
import yaml


def carregar_config(caminho="config/settings.yaml"):
    with open(caminho, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def carregar_politicas(caminho="config/politicas.json"):
    with open(caminho, "r", encoding="utf-8") as f:
        dados = json.load(f)
    return dados.get("politicas", [])


CONFIG = carregar_config()
POLITICAS = carregar_politicas()

LIMITE_MOEDA = CONFIG["limite_alto_valor"]["moeda"]
LIMITE_VALOR = CONFIG["limite_alto_valor"]["valor"]
POL_DOC_PADRAO = CONFIG["politica_padrao"]["documento"]
POL_VERSAO_PADRAO = CONFIG["politica_padrao"]["versao"]
MODO_API_PADRAO = CONFIG["api"]["modo_padrao"]
RETRY_CEGO_PERMITIDO = CONFIG["retry"]["retry_cego_permitido"]
