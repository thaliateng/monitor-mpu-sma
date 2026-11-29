"""Agente Comparador (BDI). Etapa E4.

Crenças:   resultados de prazo recebidos (um por número de processo; se o
           processo voltar atualizado, o resultado novo substitui o antigo)
Objetivo:  Goal("consolidar", n_esperado), recebido via achieve
Planos:    guardar cada resultado_prazo; quando tiver n_esperado resultados,
           calcular os indicadores (nucleo.indicadores) por vara e por desfecho
Envia:     tell Belief("indicador", (vara, n_validos, pct_fora, mediana_h, referencia_pct))
           -> Alerta e Gestor
referencia_pct = percentil das varas, usado pelo Alerta no modo "relativo".
"""
from maspy import Agent


class Comparador(Agent):
    pass  # TODO (E4)
