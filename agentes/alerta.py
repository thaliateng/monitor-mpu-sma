"""Agente Alerta (reativo, reflexivo simples). Etapa E4.

Sem objetivos nem deliberação: uma regra condição -> ação.
Regra:     se n_validos >= MIN_PROCESSOS_VARA e pct_fora > limite -> alerta
           limite = LIMITE_PCT_FORA (modo absoluto) ou referencia_pct (modo relativo)
Envia:     tell Belief("alerta", (vara, pct_fora, limite, n_validos)) -> Gestor
           tell Belief("fim_alertas", n_alertas) -> Gestor (avisa que a rodada acabou)

O Alerta não guarda os indicadores: reage a cada um e o esquece (apaga a crença).
Os únicos números que ele guarda são contadores, para saber quando a rodada terminou.
"""
import threading

from maspy import Agent, Any, Belief, gain, pl, tell

import config


def regra_alerta(indicador):
    """A regra condição -> ação. Devolve o alerta (vara, pct_fora, limite, n_validos) ou None."""
    vara, n_validos, pct_fora, _mediana, referencia_pct = indicador
    limite = config.LIMITE_PCT_FORA if config.MODO_ALERTA == "absoluto" else referencia_pct
    if n_validos < config.MIN_PROCESSOS_VARA or pct_fora is None or limite is None:
        return None  # poucos processos ou sem número para comparar: não alerta
    if pct_fora > limite:
        return (vara, pct_fora, limite, n_validos)
    return None


class Alerta(Agent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.trava = threading.Lock()
        self.tratados = 0       # indicadores tratados nesta rodada
        self.n_alertas = 0      # alertas enviados nesta rodada
        self.esperados = None   # n_varas, conhecido quando chega fim_indicadores

    @pl(gain, Belief("indicador", (Any, Any, Any, Any, Any)))
    def reagir(self, src, indicador):
        """Aplica a regra; se for o caso, envia o alerta ao Gestor."""
        self.rm(Belief("indicador", indicador, src))
        alerta = regra_alerta(indicador)
        if alerta:
            self.send("Gestor", tell, Belief("alerta", alerta))
            self.print(f"ALERTA: {alerta[0]} com {alerta[1]}% fora do prazo (limite {alerta[2]}%)")
        with self.trava:
            self.tratados += 1
            self.n_alertas += 1 if alerta else 0
        self.verificar_fim()

    @pl(gain, Belief("fim_indicadores", Any))
    def fim_indicadores(self, src, n_varas):
        self.rm(Belief("fim_indicadores", n_varas, src))
        with self.trava:
            self.esperados = n_varas
        self.verificar_fim()

    def verificar_fim(self):
        """Se já tratou todos os indicadores, avisa o Gestor quantos alertas mandou."""
        with self.trava:
            if self.esperados is None or self.tratados < self.esperados:
                return
            n_alertas = self.n_alertas
            self.tratados, self.n_alertas, self.esperados = 0, 0, None
        self.send("Gestor", tell, Belief("fim_alertas", n_alertas))
        if not config.MODO_CONTINUO:
            self.stop_cycle()
