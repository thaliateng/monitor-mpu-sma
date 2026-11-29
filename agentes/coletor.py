"""Agente Coletor (BDI). Etapa E6.

Crenças:   tribunal, última atualização já coletada (modo contínuo)
Objetivo:  Goal("coletar")
Planos:    consultar a API página a página; esperar e tentar de novo no 429;
           no modo contínuo, voltar a coletar a cada INTERVALO_COLETA_S
Envia:     tell Belief("processo", dict)         -> AgentePrazo
           tell Belief("fim_lote", n_processos)  -> AgentePrazo
Um Coletor por tribunal: Coletor("tjpr"), Coletor("tjsp")...
"""
from maspy import Agent


class Coletor(Agent):
    pass  # TODO (E6)
