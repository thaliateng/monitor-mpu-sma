"""Cliente da API pública do DataJud (etapa E1).

- buscar(): faz UMA chamada à API (e espera/tenta de novo se vier erro 429).
- montar_consulta(): escreve o filtro da pesquisa (classe, data de ajuizamento,
  e, no modo contínuo, data da última atualização).
- reduzir(): de cada processo, guarda só os campos que o sistema usa.
- paginar(): percorre todas as páginas de resultado, entregando um processo por vez.
"""
import time

import requests

import config
from datajud.datas import ler_data

# Campos que guardamos de cada processo (todos metadados públicos, sem dados pessoais).
CAMPOS = [
    "numeroProcesso",
    "tribunal",
    "dataAjuizamento",
    "dataHoraUltimaAtualizacao",
    "classe",
    "orgaoJulgador",
    "movimentos",
]


def buscar(tribunal, corpo):
    """Faz uma consulta Elasticsearch. Espera e tenta de novo quando a API devolve 429."""
    url = config.DATAJUD_URL.format(tribunal=tribunal)
    cab = {"Authorization": f"APIKey {config.DATAJUD_API_KEY}", "Content-Type": "application/json"}
    for tentativa in range(config.MAX_TENTATIVAS_429):
        r = requests.post(url, json=corpo, headers=cab, timeout=config.TEMPO_LIMITE_API_S)
        if r.status_code == 429:
            time.sleep(15 * (tentativa + 1))
            continue
        r.raise_for_status()
        time.sleep(config.PAUSA_ENTRE_CHAMADAS_S)
        return r.json()["hits"]
    raise RuntimeError("A API continuou recusando (429). Espere alguns minutos e rode de novo.")


def montar_consulta(desde=None):
    """Monta o filtro da pesquisa.

    Sempre: classe é uma das classes de MPU E ajuizamento a partir de DATA_INICIO.
    Se 'desde' vier preenchido (modo contínuo): só processos atualizados DEPOIS de 'desde'.
    Usamos "filter" (e não "must") porque só queremos filtrar, não dar nota de relevância.
    """
    filtros = [
        {"terms": {"classe.codigo": config.CLASSES_MPU}},
        {"range": {"dataAjuizamento": {"gte": config.DATA_INICIO}}},
    ]
    if desde:
        filtros.append({"range": {"dataHoraUltimaAtualizacao": {"gt": desde}}})
    return {"bool": {"filter": filtros}}


def reduzir(fonte):
    """Recebe o processo completo devolvido pela API e devolve só os campos de CAMPOS."""
    return {campo: fonte.get(campo) for campo in CAMPOS}


def ajuizado_no_periodo(processo):
    """True se o processo foi ajuizado a partir de DATA_INICIO.

    Por que conferir aqui, se a consulta já filtra? Porque no TJPR a data vem no
    formato compacto (20170801165524) e o filtro da API deixa passar processos antigos
    (visto na amostra de 03/12/2026: 5 de 10 eram de 2017 a 2024). ler_data entende
    os dois formatos. Sem data legível, não dá para confirmar o período: descarta.
    """
    data = ler_data(processo.get("dataAjuizamento"))
    return data is not None and data >= ler_data(config.DATA_INICIO)


def paginar(tribunal, desde=None):
    """Entrega os processos de MPU do tribunal, um por vez, página por página.

    Como funciona (método search_after, igual ao exemplo da wiki do DataJud):
    1. pede a 1ª página, ordenada por "@timestamp" do mais antigo ao mais novo;
    2. cada processo da página vem com um campo "sort" (o valor usado na ordenação);
    3. para pedir a página seguinte, manda o "sort" do ÚLTIMO processo em "search_after",
       ou seja: "continue a partir daqui";
    4. para quando a página vem vazia ou quando chega ao teto MAX_PROCESSOS_POR_LOTE.

    Processos ajuizados antes de DATA_INICIO são descartados (ajuizado_no_periodo)
    e não contam para o teto.

    É um gerador (usa yield): não baixa tudo de uma vez; entrega um processo, espera
    quem chamou pedir o próximo, e só busca outra página quando a atual acabar.

    desde: se informado, traz só processos atualizados depois dessa data (modo contínuo).
    """
    teto = config.MAX_PROCESSOS_POR_LOTE
    base = {
        "size": config.TAMANHO_PAGINA,
        "query": montar_consulta(desde),
        "sort": [{"@timestamp": {"order": "asc"}}],
        "_source": CAMPOS,  # pede à API só os campos que vamos usar (resposta menor)
    }
    entregues = 0
    ultimo_sort = None
    while True:
        corpo = dict(base)  # cópia nova a cada página
        if ultimo_sort is not None:
            corpo["search_after"] = ultimo_sort
        itens = buscar(tribunal, corpo)["hits"]
        if not itens:
            return  # página vazia: acabou
        for item in itens:
            processo = reduzir(item["_source"])
            if not ajuizado_no_periodo(processo):
                continue  # ajuizado antes de DATA_INICIO (o filtro da API falhou)
            yield processo
            entregues += 1
            if teto is not None and entregues >= teto:
                return  # chegou ao teto do lote
        ultimo_sort = itens[-1]["sort"]
