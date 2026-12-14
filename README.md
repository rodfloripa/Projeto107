
# Agente com Confiabilidade — Execução Confiável para Agentes de IA

<div align="justify">

Este projeto implementa uma arquitetura de execução confiável e determinística para agentes de IA que operam processos críticos com efeitos colaterais externos, como reembolsos e remediações financeiras. Em vez de atuar como um simples assistente conversacional, o sistema mapeia fluxos operacionais manuais para um livro de ações durável em banco de dados, aplicando controle de idempotência, gates de aprovação baseados em políticas versionadas, reconciliação pós-falha de rede e rastreabilidade completa da execução.

</div>

## 1. Arquitetura e Fluxo Operacional

<div align="justify">

O pipeline desacopla a decisão do agente da execução irreversível na API externa, garantindo que falhas distribuídas — como timeouts antes ou depois do commit remoto e atrasos de replicação — não gerem duplicidade de pagamentos ou inconsistência de estado.

</div>

```text
Contexto
   |
   v
Livro de Ações (PENDING)
   |
   v
Gate de Aprovação
   |
   v
API de Remediação
   |
   v
Trace / Reconciliação
```

### 1.1. Componentes Principais

- **Configuração Desacoplada (`config/settings.yaml` e `config/politicas.json`):** Centraliza regras de negócio, limites de alçada (`50.0 GBP`), políticas vigentes (`POL-9 v2`), parâmetros de timeout e bloqueio de retry cego (`retry_cego_permitido: false`), permitindo alterar comportamentos operacionais sem modificar o código-fonte.
- **Livro de Ações e Trilha de Auditoria (`app/banco.py`):** Persiste cada intenção de execução em SQLite (`livro_acoes`), registra aprovações formais (`aprovacoes`) e grava cada transição de estado e evento em um log estruturado (`rastro_execucao`).
- **Idempotência Determinística (`app/idempotencia.py`):** Gera uma chave SHA-256 canônica a partir dos parâmetros críticos da operação (`incidente_id`, `cliente_id`, `tipo_acao`, `valor`, `moeda`, `documento_politica_id` e `versao_politica`), assegurando que reexecuções com os mesmos parâmetros não produzam efeitos colaterais duplicados.
- **Gate de Aprovação (`app/aprovacao.py`):** Valida se a ação está no estado `APPROVED` e, para valores acima do limite configurado, exige aprovação explícita compatível com o valor exato e a versão da política da ação.
- **Executor Seguro e Reconciliação (`app/executor_seguro.py`):** Gerencia chamadas à API externa (`app/api_remediacao.py`). Em caso de timeout com resultado incerto (`UNKNOWN_OUTCOME`), evita retentativas cegas e aciona o fluxo de reconciliação (`RECONCILING`), consultando o estado remoto pela chave de idempotência para recuperar casos já confirmados (`SUCCEEDED`) ou marcar pendências sob lag de réplica como `UNRESOLVED`.
- **Observabilidade (`app/observabilidade.py`):** Consolida o histórico de execuções (`run_id`), tentativas de retry e eventos de recuperação em relatórios explicáveis por ação.

## 2. Estrutura do Projeto

```text
agent-reliability-lab/
├── config/
│   ├── settings.yaml        # Parâmetros globais, limites, modo da API e política de retry
│   └── politicas.json       # Catálogo de políticas versionadas e aprovadores
├── app/
│   ├── __init__.py
│   ├── configuracao.py      # Carregamento das configurações YAML e JSON
│   ├── banco.py             # Esquema SQLite do livro de ações, aprovações e traces
│   ├── idempotencia.py      # Geração de chaves determinísticas SHA-256
│   ├── aprovacao.py         # Validação de alçada, estado e versão de política
│   ├── api_remediacao.py    # Simulador de API externa com falhas de rede e lag
│   ├── executor_seguro.py   # Orquestração segura, tratamento de timeout e reconciliação
│   ├── observabilidade.py   # Diagnóstico e explicabilidade do ciclo de vida da ação
│   └── simular.py           # Simulação ponta a ponta dos 6 cenários distribuídos
├── testes/
│   └── teste_lab.py         # Suíte de testes automatizados com pytest
├── pyproject.toml           # Metadados do projeto e dependências (uv / PEP 621)
├── requirements.txt         # Dependências para instalação via pip
└── README.md                # Documentação do repositório
```

## 3. Cenários Simulados

<div align="justify">

A execução de `app/simular.py` valida seis cenários críticos de sistemas distribuídos, demonstrando o comportamento do sistema diante de operações normais, falhas de comunicação, restrições de aprovação e condições de inconsistência temporária.

</div>

1. **Caminho feliz:** Ação aprovada dentro da política executada com sucesso na primeira tentativa (`SUCCEEDED`).
2. **Ack perdido após commit:** A API remota registra o caso, mas a resposta sofre timeout (`UNKNOWN_OUTCOME`); a reconciliação recupera o identificador externo existente sem duplicar o registro.
3. **Retry cego vs. retry seguro:** Reenvio com a mesma chave de idempotência retorna o registro original sinalizado como duplicata, mantendo apenas um efeito colateral no destino.
4. **Gate de aprovação:** Bloqueio automático de operações acima de `50.0 GBP` sem aprovação e liberação de operações no limite aprovado.
5. **Lag de réplica:** Quando a consulta de reconciliação ainda não enxerga o registro remoto devido a atraso de replicação, o sistema respeita a política de não realizar retry cego e classifica a ação como `UNRESOLVED`.
6. **Estabilidade de idempotência:** Verificação determinística de que entradas idênticas geram o mesmo hash SHA-256 e qualquer alteração de valor produz uma nova chave.

<div align="justify">

A saída mostra que todos os seis cenários da simulação em `app.simular` rodaram conforme o esperado:

</div>

- **1. Caminho feliz (`A1`):** A ação é aprovada e executada sem falhas, gerando o caso `CASE-B86B6CE9` (`duplicata: False`) e terminando em `SUCCEEDED` com `contador_retry: 0`.
- **2. Ack perdido após commit (`A2`):** A chamada cria `CASE-007FF14A` no sistema remoto, mas a resposta se perde e entra em `UNKNOWN_OUTCOME`. Na reconciliação (`run-2`), o sistema consulta pela chave de idempotência, recupera o caso já criado (`reconciliado: True`) e mantém apenas 1 registro no `store`.
- **3. Retry cego vs. retry seguro (`A3`):** A primeira chamada cria `CASE-D6478357` (`duplicata: False`) e uma segunda chamada com a mesma chave retorna o mesmo ID com `duplicata: True`, preservando 1 item no `store`.
- **4. Gate de aprovação (`B1` e `B2`):** `B1` (`100 GBP`, acima do limite de `50.0 GBP`) sem aprovação é bloqueada (`estado_nao_aprovado:PENDING`), enquanto `B2` (`50 GBP`, no limite) aprovada é liberada (`(True, 'ok')`).
- **5. Lag de réplica (`A5`):** Após `UNKNOWN_OUTCOME`, a busca durante o lag não encontra o registro remoto (`None`) e, como `retry_cego_permitido` é `False`, a ação vai para `UNRESOLVED` com `caso_externo_id: None` em vez de duplicar o efeito colateral.
- **6. Idempotência:** Chaves geradas com os mesmos parâmetros coincidem (`k1 == k2: True`) e mudam quando algum dado relevante varia, como o valor (`k1 != k3: True`).

## 4. Como Executar

<div align="justify">

Execute os comandos sempre a partir da raiz do repositório, pois o módulo `app/configuracao.py` resolve os arquivos `config/settings.yaml` e `config/politicas.json` a partir desse diretório.

</div>

### 4.1. Utilizando `uv`

```bash
uv sync
uv run python -m app.simular
uv run pytest -q
```

### 4.2. Utilizando `pip`

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.simular
pytest -q
```

## 5. Conclusão

<div align="justify">

O laboratório demonstra como transformar operações manuais sensíveis em fluxos automatizados, auditáveis e resilientes a falhas parciais de rede. Ao combinar persistência de estado antes da chamada externa, chaves determinísticas de idempotência, validação rigorosa de políticas de aprovação e reconciliação explícita em vez de retentativas cegas, o agente garante consistência transacional e rastreabilidade completa em ambientes distribuídos.

</div>

