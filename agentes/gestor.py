"""Agente Gestor (reativo). Etapa E7.

Representa a Coordenadoria da Mulher / o público.
Recebe:    indicador (todas as varas), indicador_desfecho (os 3 desfechos),
           medicoes (processos medidos, sem número, para os filtros do painel)
           e alerta (varas acima do limite)
Ação:      atualiza docs/painel/dados.json, que o dashboard público lê,
           e grava saida/alertas.csv

A rodada termina quando chegaram fim_indicadores (do Comparador) e fim_alertas
(do Alerta), a lista de medicoes e todas as mensagens anunciadas por eles. Aí o Gestor publica.

As funções de montar e gravar ficam fora da classe para poderem ser testadas sem MASPY.
"""
import csv
import datetime as dt
import json
import os
import threading
from pathlib import Path

from maspy import Agent, Any, Belief, gain, pl

import config
from nucleo.indicadores import DESFECHOS

RAIZ = Path(config.__file__).resolve().parent
PAINEL_PADRAO = RAIZ / config.ARQUIVO_PAINEL
ALERTAS_PADRAO = RAIZ / config.PASTA_SAIDA / "alertas.csv"
COLUNAS_CSV = ["gerado_em", "vara", "pct_fora", "limite", "n_validos"]


def montar_painel(indicadores, alertas, gerado_em, por_desfecho=(), simulacao=False, processos=()):
    """Monta o conteúdo do dados.json (um dicionário) a partir da rodada.

    indicadores:  lista de (vara, n_validos, pct_fora, mediana_h, referencia_pct)
    alertas:      lista de (vara, pct_fora, limite, n_validos)
    por_desfecho: lista de (desfecho, n_validos, pct_fora, mediana_h)
    simulacao:    True quando os dados são fictícios (o painel mostra um aviso)
    processos:    lista de dicionários de nucleo.indicadores.medicoes_para_painel()
                  (sem número do processo); o painel usa nos filtros de tribunal e período
    """
    ordem = {d: i for i, d in enumerate(DESFECHOS)}
    varas_com_alerta = {a[0] for a in alertas}
    return {
        "gerado_em": gerado_em,
        "simulacao": simulacao,
        "tribunais": config.TRIBUNAIS,
        "data_inicio": config.DATA_INICIO,
        "prazo_legal_h": config.PRAZO_LEGAL_H,
        "modo_alerta": config.MODO_ALERTA,
        "limite_pct_fora": config.LIMITE_PCT_FORA,
        "percentil_referencia": config.PERCENTIL_REFERENCIA,
        "min_processos_vara": config.MIN_PROCESSOS_VARA,
        "resumo": {
            "n_varas": len(indicadores),
            "n_varas_com_alerta": len(varas_com_alerta),
            "n_processos_validos": sum(i[1] for i in indicadores),
        },
        "varas": [
            {
                "vara": vara,
                "n_validos": n,
                "pct_fora": pct,
                "mediana_h": mediana,
                "referencia_pct": ref,
                "alerta": vara in varas_com_alerta,
            }
            for vara, n, pct, mediana, ref in sorted(indicadores)
        ],
        "alertas": [
            {"vara": vara, "pct_fora": pct, "limite": limite, "n_validos": n}
            for vara, pct, limite, n in sorted(alertas)
        ],
        "desfechos": [
            {"desfecho": desfecho, "n_validos": n, "pct_fora": pct, "mediana_h": mediana}
            for desfecho, n, pct, mediana in sorted(por_desfecho, key=lambda d: ordem.get(d[0], 99))
        ],
        "processos": list(processos),
    }


def gravar_painel(dados, caminho):
    """Grava o dados.json de forma segura.

    Escreve primeiro num arquivo temporário e só depois troca pelo definitivo: assim o
    painel nunca lê um arquivo pela metade.
    """
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".tmp")
    temporario.write_text(json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temporario, caminho)


def gravar_alertas_csv(alertas, caminho, gerado_em):
    """Acrescenta os alertas da rodada ao CSV (um histórico: uma linha por alerta por rodada).

    Formato pensado para abrir direto no Excel em português: separador ";", vírgula
    decimal e codificação UTF-8 com BOM (para os acentos aparecerem certos).
    """
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = not caminho.exists()
    with open(caminho, "a", newline="", encoding="utf-8-sig" if novo else "utf-8") as f:
        escritor = csv.writer(f, delimiter=";")
        if novo:
            escritor.writerow(COLUNAS_CSV)
        for vara, pct, limite, n in sorted(alertas):
            escritor.writerow([gerado_em, vara, decimal_br(pct), decimal_br(limite), n])


def decimal_br(valor):
    return "" if valor is None else str(valor).replace(".", ",")


class Gestor(Agent):
    def __init__(self, *args, arquivo_painel=PAINEL_PADRAO, arquivo_alertas=ALERTAS_PADRAO,
                 simulacao=False, **kwargs):
        """arquivo_painel / arquivo_alertas: onde gravar (a simulação usa outra pasta,
        para dados fictícios nunca irem para o painel público).
        simulacao: marca o painel como dados fictícios."""
        super().__init__(*args, **kwargs)
        self.simulacao = simulacao
        self.arquivo_painel = Path(arquivo_painel)
        self.arquivo_alertas = Path(arquivo_alertas)
        self.trava = threading.Lock()
        self.indicadores = []
        self.por_desfecho = []  # sempre chegam len(DESFECHOS) por rodada
        self.alertas = []
        self.medicoes = None    # lista de processos medidos (chega uma vez por rodada)
        self.n_varas = None     # anunciado pelo Comparador (fim_indicadores)
        self.n_alertas = None   # anunciado pelo Alerta (fim_alertas)

    @pl(gain, Belief("indicador", (Any, Any, Any, Any, Any)))
    def receber_indicador(self, src, indicador):
        self.rm(Belief("indicador", indicador, src))
        with self.trava:
            self.indicadores.append(indicador)
        self.verificar_fim()

    @pl(gain, Belief("indicador_desfecho", (Any, Any, Any, Any)))
    def receber_desfecho(self, src, indicador):
        self.rm(Belief("indicador_desfecho", indicador, src))
        with self.trava:
            self.por_desfecho.append(indicador)
        self.verificar_fim()

    @pl(gain, Belief("medicoes", Any))
    def receber_medicoes(self, src, medicoes):
        self.rm(Belief("medicoes", medicoes, src))
        with self.trava:
            self.medicoes = medicoes["processos"]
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
        """Quando a rodada estiver completa, publica."""
        with self.trava:
            if self.n_varas is None or self.n_alertas is None or self.medicoes is None:
                return
            if (len(self.indicadores) < self.n_varas or len(self.alertas) < self.n_alertas
                    or len(self.por_desfecho) < len(DESFECHOS)):
                return
            indicadores, alertas = sorted(self.indicadores), sorted(self.alertas)
            por_desfecho, medicoes = self.por_desfecho, self.medicoes
            self.indicadores, self.alertas, self.por_desfecho, self.medicoes = [], [], [], None
            self.n_varas, self.n_alertas = None, None
        self.publicar(indicadores, alertas, por_desfecho, medicoes)
        if not config.MODO_CONTINUO:
            self.stop_cycle()

    def publicar(self, indicadores, alertas, por_desfecho, medicoes=()):
        """Grava o painel e o CSV de alertas e imprime um relatório curto."""
        gerado_em = dt.datetime.now().isoformat(timespec="seconds")
        dados = montar_painel(indicadores, alertas, gerado_em, por_desfecho, self.simulacao,
                              medicoes)
        gravar_painel(dados, self.arquivo_painel)
        gravar_alertas_csv(alertas, self.arquivo_alertas, gerado_em)

        linhas = ["", "Relatório da rodada", f"{'vara':30s} {'válidos':>8s} {'% fora':>7s} "
                  f"{'mediana h':>9s} {'ref %':>6s}"]
        for vara, n, pct, mediana, ref in indicadores:
            linhas.append(f"{vara:30s} {n:8d} {fmt(pct):>7s} {fmt(mediana):>9s} {fmt(ref):>6s}")
        linhas.append(f"\n{'desfecho':30s} {'válidos':>8s} {'% fora':>7s} {'mediana h':>9s}")
        for desfecho, n, pct, mediana in por_desfecho:
            linhas.append(f"{desfecho:30s} {n:8d} {fmt(pct):>7s} {fmt(mediana):>9s}")
        linhas.append(f"Alertas: {len(alertas)}")
        for vara, pct, limite, n in alertas:
            linhas.append(f"  {vara}: {pct}% fora do prazo (limite {limite}%, {n} processos)")
        linhas.append(f"Painel gravado em: {caminho_curto(self.arquivo_painel)}")
        linhas.append(f"Alertas gravados em: {caminho_curto(self.arquivo_alertas)}")
        self.print("\n".join(linhas))


def fmt(valor):
    return "-" if valor is None else str(valor)


def caminho_curto(caminho):
    """Caminho relativo à pasta do projeto, quando possível (mais fácil de ler)."""
    try:
        return str(Path(caminho).resolve().relative_to(RAIZ))
    except ValueError:
        return str(caminho)
