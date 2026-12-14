import uuid
from .configuracao import MODO_API_PADRAO


class ApiRemediacao:
    def __init__(self, modo=None):
        self.modo = modo or MODO_API_PADRAO
        self.store = {}

    def criar_caso(self, *, chave_idempotencia, payload):
        if chave_idempotencia in self.store:
            return {
                "caso_externo_id": self.store[chave_idempotencia]["caso_externo_id"],
                "duplicata": True,
            }

        caso_externo_id = "CASE-" + uuid.uuid4().hex[:8].upper()

        if self.modo == "timeout_sem_commit":
            raise TimeoutError("timeout de rede antes do commit - UNKNOWN_OUTCOME")

        self.store[chave_idempotencia] = {
            "caso_externo_id": caso_externo_id,
            "payload": payload,
        }

        if self.modo == "ack_perdido_apos_commit":
            raise TimeoutError("ack perdido após commit - UNKNOWN_OUTCOME")

        return {"caso_externo_id": caso_externo_id, "duplicata": False}

    def buscar_por_chave_idempotencia(self, chave):
        if self.modo == "lag_replica_busca":
            return None
        return self.store.get(chave)
