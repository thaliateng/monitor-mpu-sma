"""Agente Alerta (reativo, reflexivo simples). Etapa E4.

Sem objetivos nem deliberação: uma regra condição -> ação.
Regra:     se n_validos >= MIN_PROCESSOS_VARA e pct_fora > limite -> alerta
           limite = LIMITE_PCT_FORA (modo absoluto) ou referencia_pct (modo relativo)
Envia:     tell Belief("alerta", (vara, pct_fora, limite, n_validos)) -> Gestor
"""
from maspy import Agent


class Alerta(Agent):
    pass  # TODO (E4)
