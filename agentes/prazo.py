"""Agente de Prazo (BDI). Etapa E4.

Crenças:   processo recebido; prazo legal de 48 h
Objetivo:  determinar o tempo até a 1ª decisão sobre a medida
Planos:    @pl(gain, Belief("processo", Any))    -> nucleo.prazo.avaliar_processo()
           @pl(gain, Belief("fim_lote", Any))    -> pede consolidação ao Comparador
Envia:     tell Belief("resultado_prazo",
                (numero_processo, vara, horas, codigo, status, tribunal, data_conclusao)) -> Comparador
           achieve Goal("consolidar", n_esperado) -> Comparador

Atenção (MASPY): quem recebe uma tupla de 7 valores precisa do padrão
Belief("resultado_prazo", (Any, Any, Any, Any, Any, Any, Any)).

Com mais de um tribunal há um Coletor por tribunal, e cada um manda o seu fim_lote.
A rodada só fecha quando chegou o fim_lote de TODOS (n_coletores); aí o pedido de
consolidação vai ao Comparador com a soma dos lotes.

Dois cuidados por causa do MASPY:
- os planos rodam em paralelo (vários processos ao mesmo tempo), então o fim_lote pode
  ser tratado antes de todos os processos. Por isso contamos os avaliados e só paramos
  quando avaliados == n_esperado;
- depois de avaliar, a crença "processo" é apagada: economiza memória e permite receber
  o mesmo processo de novo no modo contínuo (o MASPY ignora uma crença repetida).
"""
import threading

from maspy import Agent, Any, Belief, Goal, achieve, gain, pl, tell

import config
from nucleo.prazo import avaliar_processo


class AgentePrazo(Agent):
    def __init__(self, *args, n_coletores=None, **kwargs):
        """n_coletores: quantos Coletores mandam fim_lote por rodada (padrão: um por tribunal)."""
        super().__init__(*args, **kwargs)
        self.n_coletores = n_coletores or len(config.TRIBUNAIS)
        self.trava = threading.Lock()  # protege os contadores (planos rodam em paralelo)
        self.avaliados = 0             # processos avaliados nesta rodada
        self.fins = 0                  # quantos fim_lote já chegaram nesta rodada
        self.soma_lotes = 0            # soma dos lotes anunciados nesses fim_lote
        self.esperados = None          # total da rodada, conhecido quando chegam todos os fim_lote

    @pl(gain, Belief("processo", Any))
    def avaliar(self, src, processo):
        """Aplica a regra do prazo e manda o resultado ao Comparador."""
        resultado = avaliar_processo(processo)
        self.send("Comparador", tell, Belief("resultado_prazo", resultado))
        self.rm(Belief("processo", processo, src))
        with self.trava:
            self.avaliados += 1
        self.verificar_fim()

    @pl(gain, Belief("fim_lote", Any))
    def fim_lote(self, src, n_processos):
        """Um Coletor terminou. Quando todos terminarem, pede ao Comparador que consolide
        quando tiver a soma dos lotes."""
        self.rm(Belief("fim_lote", n_processos, src))
        with self.trava:
            self.fins += 1
            self.soma_lotes += n_processos
            if self.fins < self.n_coletores:
                return  # ainda falta o fim_lote de algum Coletor
            total = self.soma_lotes
            self.fins, self.soma_lotes = 0, 0
            self.esperados = total
        self.send("Comparador", achieve, Goal("consolidar", total))
        self.verificar_fim()

    def verificar_fim(self):
        """Se já avaliou todo o lote, zera os contadores e (fora do modo contínuo) para."""
        with self.trava:
            if self.esperados is None or self.avaliados < self.esperados:
                return
            n = self.avaliados
            self.avaliados, self.esperados = 0, None
        self.print(f"lote avaliado: {n} processos")
        if not config.MODO_CONTINUO:
            self.stop_cycle()
