"""Agente Gestor (reativo). Etapa E7.

Representa a Coordenadoria da Mulher / o público.
Recebe:    indicador (todas as varas) e alerta (varas acima do limite)
Ação:      atualiza docs/painel/dados.json, que o dashboard público lê,
           e grava saida/alertas.csv
"""
from maspy import Agent


class Gestor(Agent):
    pass  # TODO (E7)
