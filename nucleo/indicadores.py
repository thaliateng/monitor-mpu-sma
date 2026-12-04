"""Cálculo dos indicadores por vara e por desfecho (sem MASPY). Etapa E3.

Entrada: lista de resultado_prazo, cada um
(numero_processo, vara, horas, codigo, status, tribunal, data_conclusao),
como sai de nucleo.prazo.avaliar_processo(). Os cálculos usam os 5 primeiros campos e,
para identificar a vara, também o tribunal (6º campo).

Uma vara é identificada pelo par (tribunal, nome): o nome mostrado é "Nome da vara (TJPR)".
Assim, duas varas com o mesmo nome em tribunais diferentes NÃO são somadas como uma só.

Saída: um indicador por vara, (vara, n_validos, pct_fora, mediana_h, referencia_pct):
- n_validos: processos com prazo medido (status "no_prazo" ou "fora");
  "declinio" e "sem_dados" não entram na conta;
- pct_fora: % dos válidos decididos depois de 48 h (None se a vara não tem válidos);
- mediana_h: mediana das horas até a decisão (None se a vara não tem válidos);
- referencia_pct: percentil PERCENTIL_REFERENCIA do pct_fora entre as varas com pelo
  menos MIN_PROCESSOS_VARA válidos. É o mesmo número para todas as varas e é usado
  pelo Alerta no modo "relativo". None se nenhuma vara tiver válidos suficientes.

Também há indicadores_por_desfecho(): os mesmos números, agrupados pelo desfecho da
decisão (concedida, concedida em parte, não concedida), somando todas as varas.
"""
import statistics

import config

VALIDOS = ("no_prazo", "fora")
SEM_VARA = "(vara não informada)"


def percentil(valores, p):
    """Percentil p (0 a 100) com interpolação linear (igual ao PERCENTIL.INC do Excel)."""
    if not valores:
        return None
    if len(valores) == 1:
        return valores[0]
    if p >= 100:
        return max(valores)
    if p <= 0:
        return min(valores)
    # quantiles(n=100) devolve os percentis 1..99; "inclusive" = mesmo método do Excel
    return statistics.quantiles(valores, n=100, method="inclusive")[int(p) - 1]


def nome_da_vara(resultado):
    """Nome que identifica a vara: o nome do órgão julgador com a sigla do tribunal,
    por exemplo "1ª Vara de Violência Doméstica (TJPR)". Sem tribunal, só o nome."""
    tribunal = resultado[5] if len(resultado) > 5 else None
    if not resultado[1]:
        return f"(vara não informada, {tribunal})" if tribunal else SEM_VARA
    return f"{resultado[1]} ({tribunal})" if tribunal else resultado[1]


def agrupar_por_vara(resultados):
    """Junta os resultados por vara (tribunal + nome): {nome_da_vara: [resultado, ...]}."""
    grupos = {}
    for resultado in resultados:
        grupos.setdefault(nome_da_vara(resultado), []).append(resultado)
    return grupos


def resumo_da_vara(resultados_da_vara):
    """Para UM grupo de resultados (uma vara ou um desfecho): (n_validos, pct_fora, mediana_h)."""
    validos = [r for r in resultados_da_vara if r[4] in VALIDOS]
    if not validos:
        return 0, None, None
    n_fora = sum(1 for r in validos if r[4] == "fora")
    pct_fora = round(100 * n_fora / len(validos), 1)
    mediana_h = round(statistics.median(r[2] for r in validos), 2)
    return len(validos), pct_fora, mediana_h


def indicadores_por_vara(resultados):
    """Recebe a lista de resultado_prazo e devolve, por vara,
    (vara, n_validos, pct_fora, mediana_h, referencia_pct), em ordem alfabética de vara.

    Passos:
    1. agrupa os resultados por vara;
    2. para cada vara, conta os válidos, calcula % fora do prazo e mediana de horas;
    3. calcula a referência: percentil das varas com válidos suficientes
       (varas pequenas ficam de fora para não distorcer a referência);
    4. junta tudo num indicador por vara.
    """
    resumos = {vara: resumo_da_vara(lista) for vara, lista in agrupar_por_vara(resultados).items()}

    pcts_elegiveis = [
        pct for n, pct, _ in resumos.values() if n >= config.MIN_PROCESSOS_VARA
    ]
    referencia = percentil(pcts_elegiveis, config.PERCENTIL_REFERENCIA)
    if referencia is not None:
        referencia = round(referencia, 1)

    return [
        (vara, n, pct, mediana, referencia)
        for vara, (n, pct, mediana) in sorted(resumos.items())
    ]


# Ordem fixa dos desfechos (sempre os 3, mesmo sem processos, para o Gestor saber quantos esperar)
DESFECHOS = ["concedida", "concedida_em_parte", "nao_concedida"]


def indicadores_por_desfecho(resultados):
    """Recebe a lista de resultado_prazo e devolve, para cada desfecho da decisão,
    (desfecho, n_validos, pct_fora, mediana_h), somando todas as varas.

    O desfecho vem do código da decisão (config.DESFECHO_POR_CODIGO): códigos antigos e
    novos do mesmo desfecho contam juntos. Serve para ver se, por exemplo, os pedidos
    negados demoram mais que os concedidos. Só entram os válidos (no_prazo / fora).
    """
    grupos = {desfecho: [] for desfecho in DESFECHOS}
    for resultado in resultados:
        desfecho = config.DESFECHO_POR_CODIGO.get(resultado[3])
        if desfecho in grupos:
            grupos[desfecho].append(resultado)
    return [(desfecho, *resumo_da_vara(grupos[desfecho])) for desfecho in DESFECHOS]


def medicoes_para_painel(resultados):
    """Lista dos processos com prazo medido, para os filtros do painel.

    Só entram os válidos (no_prazo / fora) e SEM o número do processo: o painel público
    recebe apenas tribunal, vara, data da conclusão para decisão, horas, status e desfecho.
    Com isso o painel recalcula os números quando alguém filtra por tribunal ou período.
    Ordem fixa (tribunal, vara, data, horas), para o arquivo não mudar à toa entre rodadas.
    """
    lista = [
        {
            "tribunal": r[5],
            "vara": nome_da_vara(r),
            "data": r[6],
            "horas": r[2],
            "status": r[4],
            "desfecho": config.DESFECHO_POR_CODIGO.get(r[3]),
        }
        for r in resultados
        if r[4] in VALIDOS
    ]
    lista.sort(key=lambda m: (m["tribunal"] or "", m["vara"], m["data"] or "", m["horas"]))
    return lista
