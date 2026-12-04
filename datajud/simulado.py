"""Fonte de dados SIMULADA: processos fictícios no mesmo formato que a API do DataJud devolve.

Usada pelo Coletor quando o sistema roda com  python main.py --simulacao
(por exemplo, enquanto a API está fora do ar). Nada aqui é dado real.

Varas fictícias e o que se espera delas (modo absoluto, limite de 30%), com um tribunal:
- Vara Fictícia A: 12 processos medidos, 1 fora do prazo (8,3%)  -> sem alerta
                   + 1 declínio (fica fora da conta)
- Vara Fictícia B: 12 processos medidos, 6 fora do prazo (50%)   -> ALERTA
                   + 1 sem dados (fica fora da conta)
- Vara Fictícia C: 3 processos, todos fora (100%), mas menos de 10 válidos -> sem alerta
"""
import datetime as dt

INICIO = dt.datetime(2025, 3, 1, 9, 0)
# Desfechos variados, misturando códigos novos e antigos:
# concedida (15486, 11423), em parte (15487), não concedida (15488, 11425)
CODIGOS_DECISAO = [15486, 15486, 15487, 15488, 11423, 11425]


def data(d):
    return d.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def processo_ficticio(i, vara, tipo, horas=None, tribunal="tjpr"):
    """Monta um processo inventado. tipo: "medido", "declinio" ou "sem_dados".

    O número leva a sigla do tribunal para não repetir quando há mais de um Coletor.
    """
    base = INICIO + dt.timedelta(days=6 * i)  # espalha os pedidos de março a agosto de 2025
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
        "numeroProcesso": f"FICTICIO-{tribunal.upper()}-{i:03d}",
        "tribunal": tribunal.upper(),
        "dataAjuizamento": data(base),  # sempre em 2025: passa pelo filtro de DATA_INICIO
        "orgaoJulgador": {"nome": vara},
        "classe": {"codigo": 1268},
        "movimentos": movimentos,
    }


def lote_ficticio(tribunal="tjpr"):
    """Os 29 processos fictícios descritos no início deste arquivo."""
    casos = (
        [("Vara Fictícia A", "medido", h) for h in [5, 10, 12, 15, 20, 24, 30, 36, 40, 44, 47, 60]]
        + [("Vara Fictícia A", "declinio", None)]
        + [("Vara Fictícia B", "medido", h) for h in [6, 18, 30, 40, 46, 48, 49, 55, 72, 90, 97, 120]]
        + [("Vara Fictícia B", "sem_dados", None)]
        + [("Vara Fictícia C", "medido", h) for h in [50, 70, 100]]
    )
    return [processo_ficticio(i, vara, tipo, h, tribunal)
            for i, (vara, tipo, h) in enumerate(casos, start=1)]
