"""Roda o sistema multiagente inteiro com processos FICTÍCIOS, sem chamar a API.

Uso:  python exemplos/simular_lote.py

Um ColetorFicticio faz o papel do Coletor (etapa E6): manda 29 processos inventados
ao AgentePrazo e depois o fim_lote. Os demais agentes são os de verdade.

Varas fictícias e o que se espera delas (modo absoluto, limite de 30%):
- Vara Fictícia A: 12 processos medidos, 1 fora do prazo (8,3%)  -> sem alerta
                   + 1 declínio (fica fora da conta)
- Vara Fictícia B: 12 processos medidos, 6 fora do prazo (50%)   -> ALERTA
                   + 1 sem dados (fica fora da conta)
- Vara Fictícia C: 3 processos, todos fora (100%), mas menos de 10 válidos -> sem alerta

O Gestor grava em saida/simulacao/ (fora do GitHub), NUNCA em docs/painel/:
dados fictícios não podem aparecer no painel público.
"""
import datetime as dt
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
PASTA_SIMULACAO = RAIZ / "saida" / "simulacao"

from maspy import Admin, Agent, Belief, Goal, gain, pl, tell  # noqa: E402

from agentes.alerta import Alerta  # noqa: E402
from agentes.comparador import Comparador  # noqa: E402
from agentes.gestor import Gestor  # noqa: E402
from agentes.prazo import AgentePrazo  # noqa: E402

INICIO = dt.datetime(2025, 3, 1, 9, 0)
# Desfechos variados, misturando códigos novos e antigos:
# concedida (15486, 11423), em parte (15487), não concedida (15488, 11425)
CODIGOS_DECISAO = [15486, 15486, 15487, 15488, 11423, 11425]


def data(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def processo_ficticio(i, vara, tipo, horas=None):
    """Monta um processo inventado. tipo: "medido", "declinio" ou "sem_dados"."""
    base = INICIO + dt.timedelta(days=i)
    conclusao = {"codigo": 51, "dataHora": data(base),
                 "complementosTabelados": [{"nome": "para decisão"}]}
    if tipo == "medido":
        codigo = CODIGOS_DECISAO[i % len(CODIGOS_DECISAO)]
        movimentos = [conclusao, {"codigo": codigo, "dataHora": data(base + dt.timedelta(hours=horas))}]
    elif tipo == "declinio":
        movimentos = [conclusao, {"codigo": 941, "dataHora": data(base + dt.timedelta(hours=5))}]
    else:  # sem_dados: decisão sem conclusão para decisão antes
        movimentos = [{"codigo": 15486, "dataHora": data(base)}]
    return {
        "numeroProcesso": f"FICTICIO-{i:03d}",
        "tribunal": "FICTICIO",
        "orgaoJulgador": {"nome": vara},
        "classe": {"codigo": 1268},
        "movimentos": movimentos,
    }


def lote_ficticio():
    casos = (
        [("Vara Fictícia A", "medido", h) for h in [5, 10, 12, 15, 20, 24, 30, 36, 40, 44, 47, 60]]
        + [("Vara Fictícia A", "declinio", None)]
        + [("Vara Fictícia B", "medido", h) for h in [6, 18, 30, 40, 46, 48, 49, 55, 72, 90, 97, 120]]
        + [("Vara Fictícia B", "sem_dados", None)]
        + [("Vara Fictícia C", "medido", h) for h in [50, 70, 100]]
    )
    return [processo_ficticio(i, vara, tipo, h) for i, (vara, tipo, h) in enumerate(casos, start=1)]


class ColetorFicticio(Agent):
    """Faz o papel do Coletor: em vez de chamar a API, manda o lote fictício."""

    @pl(gain, Goal("coletar"))
    def coletar(self, src):
        processos = lote_ficticio()
        for processo in processos:
            self.send("AgentePrazo", tell, Belief("processo", processo))
        self.send("AgentePrazo", tell, Belief("fim_lote", len(processos)))
        self.print(f"enviados {len(processos)} processos fictícios")
        self.stop_cycle()


if __name__ == "__main__":
    ColetorFicticio(goals=Goal("coletar"))
    AgentePrazo()
    Comparador()
    Alerta()
    Gestor(
        arquivo_painel=PASTA_SIMULACAO / "dados.json",
        arquivo_alertas=PASTA_SIMULACAO / "alertas.csv",
        simulacao=True,
    )
    Admin().start_system()
