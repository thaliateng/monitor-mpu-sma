"""Agente de Prazo (BDI). Etapa E4.

Crenças:   processo recebido; prazo legal de 48 h
Objetivo:  determinar o tempo até a 1ª decisão sobre a medida
Planos:    @pl(gain, Belief("processo", Any))    -> nucleo.prazo.avaliar_processo()
           @pl(gain, Belief("fim_lote", Any))    -> pede consolidação ao Comparador
Envia:     tell Belief("resultado_prazo", (numero_processo, vara, horas, codigo, status)) -> Comparador
           achieve Goal("consolidar", n_esperado) -> Comparador

Atenção (MASPY): quem recebe uma tupla de 5 valores precisa do padrão
Belief("resultado_prazo", (Any, Any, Any, Any, Any)).
"""
from maspy import Agent


class AgentePrazo(Agent):
    pass  # TODO (E4)
