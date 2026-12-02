"""Agente Gestor (reativo). Etapa E7.

Representa a Coordenadoria da Mulher / o público.
Recebe:    indicador (todas as varas) e alerta (varas acima do limite)
Ação:      atualiza docs/painel/dados.json, que o dashboard público lê,
           e grava saida/alertas.csv

Versão mínima (E4): junta indicadores e alertas da rodada e imprime um relatório.
A rodada termina quando chegaram fim_indicadores (do Comparador) e fim_alertas
(do Alerta) e todas as mensagens anunciadas por eles.
TODO (E7): gravar o painel e o CSV em vez de só imprimir.
"""
import threading

from maspy import Agent, Any, Belief, gain, pl

import config


class Gestor(Agent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.trava = threading.Lock()
        self.indicadores = []
        self.alertas = []
        self.n_varas = None     # anunciado pelo Comparador (fim_indicadores)
        self.n_alertas = None   # anunciado pelo Alerta (fim_alertas)

    @pl(gain, Belief("indicador", (Any, Any, Any, Any, Any)))
    def receber_indicador(self, src, indicador):
        self.rm(Belief("indicador", indicador, src))
        with self.trava:
            self.indicadores.append(indicador)
        self.verificar_fim()

    @pl(gain, Belief("alerta", (Any, Any, Any, Any)))
    def receber_alerta(self, src, alerta):
        self.rm(Belief("alerta", alerta, src))
        with self.trava:
            self.alertas.append(alerta)
        self.verificar_fim()

    @pl(gain, Belief("fim_indicadores", Any))
    def fim_indicadores(self, src, n_varas):
        self.rm(Belief("fim_indicadores", n_varas, src))
        with self.trava:
            self.n_varas = n_varas
        self.verificar_fim()

    @pl(gain, Belief("fim_alertas", Any))
    def fim_alertas(self, src, n_alertas):
        self.rm(Belief("fim_alertas", n_alertas, src))
        with self.trava:
            self.n_alertas = n_alertas
        self.verificar_fim()

    def verificar_fim(self):
        """Quando a rodada estiver completa, publica o relatório."""
        with self.trava:
            if self.n_varas is None or self.n_alertas is None:
                return
            if len(self.indicadores) < self.n_varas or len(self.alertas) < self.n_alertas:
                return
            indicadores, alertas = sorted(self.indicadores), sorted(self.alertas)
            self.indicadores, self.alertas = [], []
            self.n_varas, self.n_alertas = None, None
        self.publicar(indicadores, alertas)
        if not config.MODO_CONTINUO:
            self.stop_cycle()

    def publicar(self, indicadores, alertas):
        """E4: imprime o relatório. E7: vai gravar o painel e o CSV."""
        linhas = ["", "Relatório da rodada", f"{'vara':30s} {'válidos':>8s} {'% fora':>7s} "
                  f"{'mediana h':>9s} {'ref %':>6s}"]
        for vara, n, pct, mediana, ref in indicadores:
            linhas.append(f"{vara:30s} {n:8d} {fmt(pct):>7s} {fmt(mediana):>9s} {fmt(ref):>6s}")
        linhas.append(f"Alertas: {len(alertas)}")
        for vara, pct, limite, n in alertas:
            linhas.append(f"  {vara}: {pct}% fora do prazo (limite {limite}%, {n} processos)")
        self.print("\n".join(linhas))


def fmt(valor):
    return "-" if valor is None else str(valor)
