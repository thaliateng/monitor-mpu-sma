"""Agente Comparador (BDI). Etapa E4.

Crenças:   resultados de prazo recebidos (um por número de processo; se o
           processo voltar atualizado, o resultado novo substitui o antigo)
Objetivo:  Goal("consolidar", n_esperado), recebido via achieve
Planos:    guardar cada resultado_prazo; quando tiver n_esperado resultados,
           calcular os indicadores (nucleo.indicadores) por vara e por desfecho
Envia:     tell Belief("indicador", (vara, n_validos, pct_fora, mediana_h, referencia_pct))
           -> Alerta e Gestor
           tell Belief("indicador_desfecho", (desfecho, n_validos, pct_fora, mediana_h))
           -> Gestor (sempre 3: concedida, concedida_em_parte, nao_concedida)
           tell Belief("medicoes", {"processos": [...]}) -> Gestor (processos medidos, SEM o
           número, para os filtros do painel; ver nucleo.indicadores.medicoes_para_painel)
           tell Belief("fim_indicadores", n_varas) -> Alerta e Gestor (avisa que a rodada acabou)
referencia_pct = percentil das varas, usado pelo Alerta no modo "relativo".

Sobre a base de crenças: os resultados ficam na tabela self.resultados
({numero_processo: resultado_prazo}), que funciona como a base de crenças do Comparador.
Usamos uma tabela, e não crenças do MASPY, porque (1) um processo atualizado precisa
SUBSTITUIR o resultado antigo e (2) o MASPY ignora uma crença idêntica recebida de novo,
o que travaria a contagem no modo contínuo. Cada crença recebida é passada para a
tabela e apagada da base do MASPY.
"""
import threading

from maspy import Agent, Any, Belief, Goal, gain, pl, tell

import config
from nucleo.indicadores import indicadores_por_desfecho, indicadores_por_vara, medicoes_para_painel

DESTINOS = ["Alerta", "Gestor"]


class Comparador(Agent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.trava = threading.Lock()
        self.resultados = {}    # numero_processo -> resultado_prazo (o mais recente)
        self.recebidos = 0      # resultados recebidos nesta rodada
        self.esperados = None   # n_esperado, conhecido quando chega o objetivo consolidar

    @pl(gain, Belief("resultado_prazo", (Any, Any, Any, Any, Any, Any, Any)))
    def receber(self, src, resultado):
        """Guarda o resultado (substituindo o anterior do mesmo processo)."""
        self.rm(Belief("resultado_prazo", resultado, src))
        with self.trava:
            self.resultados[resultado[0]] = resultado
            self.recebidos += 1
        self.tentar_consolidar()

    @pl(gain, Goal("consolidar", Any))
    def consolidar(self, src, n_esperado):
        """Anota quantos resultados esperar; consolida assim que todos chegarem."""
        with self.trava:
            self.esperados = n_esperado
        self.tentar_consolidar()

    def tentar_consolidar(self):
        """Se já chegaram todos os resultados, calcula e envia os indicadores por vara."""
        with self.trava:
            if self.esperados is None or self.recebidos < self.esperados:
                return  # ainda faltam resultados: espera o próximo
            self.recebidos, self.esperados = 0, None
            resultados = list(self.resultados.values())
            indicadores = indicadores_por_vara(resultados)
            por_desfecho = indicadores_por_desfecho(resultados)
            medicoes = {"processos": medicoes_para_painel(resultados)}
            n_processos = len(self.resultados)
        for indicador in indicadores:
            for destino in DESTINOS:
                self.send(destino, tell, Belief("indicador", indicador))
        for indicador in por_desfecho:
            self.send("Gestor", tell, Belief("indicador_desfecho", indicador))
        self.send("Gestor", tell, Belief("medicoes", medicoes))
        for destino in DESTINOS:
            self.send(destino, tell, Belief("fim_indicadores", len(indicadores)))
        self.print(f"indicadores enviados: {len(indicadores)} varas, {n_processos} processos")
        if not config.MODO_CONTINUO:
            self.stop_cycle()
