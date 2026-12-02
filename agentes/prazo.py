"""Agente de Prazo (BDI). Etapa E4.

Crenças:   processo recebido; prazo legal de 48 h
Objetivo:  determinar o tempo até a 1ª decisão sobre a medida
Planos:    @pl(gain, Belief("processo", Any))    -> nucleo.prazo.avaliar_processo()
           @pl(gain, Belief("fim_lote", Any))    -> pede consolidação ao Comparador
Envia:     tell Belief("resultado_prazo", (numero_processo, vara, horas, codigo, status)) -> Comparador
           achieve Goal("consolidar", n_esperado) -> Comparador

Atenção (MASPY): quem recebe uma tupla de 5 valores precisa do padrão
Belief("resultado_prazo", (Any, Any, Any, Any, Any)).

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
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.trava = threading.Lock()  # protege os contadores (planos rodam em paralelo)
        self.avaliados = 0             # processos avaliados neste lote
        self.esperados = None          # tamanho do lote, conhecido quando chega fim_lote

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
        """O Coletor terminou: pede ao Comparador que consolide quando tiver n resultados."""
        self.send("Comparador", achieve, Goal("consolidar", n_processos))
        self.rm(Belief("fim_lote", n_processos, src))
        with self.trava:
            self.esperados = n_processos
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
