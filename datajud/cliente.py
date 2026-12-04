"""Cliente da API pública do DataJud (etapa E1).

- buscar(): faz UMA chamada à API (e espera/tenta de novo se vier erro 429).
- montar_consulta(): escreve o filtro da pesquisa (classe, data de ajuizamento,
  e, no modo contínuo, data da última atualização).
- reduzir(): de cada processo, guarda só os campos que o sistema usa.
- paginar(): percorre todas as páginas de resultado, entregando um processo por vez,
  e guarda o progresso em disco para continuar de onde parou se a API cair.
"""
import datetime as dt
import json
import time
from pathlib import Path

import requests

import config
from datajud.datas import ler_data

RAIZ = Path(__file__).resolve().parent.parent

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


# Erros de sobrecarga do servidor: vale esperar e tentar de novo.
# 429 = muitas consultas; 502/503/504 = servidor fora ou demorou demais (visto em 12/2026).
STATUS_TEMPORARIOS = {429, 502, 503, 504}


def buscar(tribunal, corpo):
    """Faz uma consulta Elasticsearch. Espera e tenta de novo quando a API está sobrecarregada."""
    url = config.DATAJUD_URL.format(tribunal=tribunal)
    cab = {"Authorization": f"APIKey {config.DATAJUD_API_KEY}", "Content-Type": "application/json"}
    for tentativa in range(config.MAX_TENTATIVAS_429):
        r = requests.post(url, json=corpo, headers=cab, timeout=config.TEMPO_LIMITE_API_S)
        if r.status_code in STATUS_TEMPORARIOS:
            time.sleep(15 * (tentativa + 1))
            continue
        r.raise_for_status()
        time.sleep(config.PAUSA_ENTRE_CHAMADAS_S)
        return r.json()["hits"]
    raise RuntimeError(f"A API continuou recusando ({r.status_code}). "
                       "Espere alguns minutos e rode de novo.")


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

    Progresso: depois de cada página, os processos já baixados e o "sort" da última
    página são gravados em ARQUIVO_PROGRESSO. Se a API cair no meio, a próxima execução
    entrega primeiro o que já estava salvo e continua da página seguinte, em vez de
    recomeçar do zero. Quando as páginas acabam (página vazia), o arquivo é apagado.
    Quando para no teto, o arquivo FICA: se o teto aumentar depois (ex.: de 500 para 2000),
    a próxima execução aproveita o que já foi baixado e só busca o que falta. Ele vale por
    VALIDADE_PROGRESSO_H; depois disso a coleta recomeça do zero com dados novos.

    É um gerador (usa yield): não baixa tudo de uma vez; entrega um processo, espera
    quem chamou pedir o próximo, e só busca outra página quando a atual acabar.

    desde: se informado, traz só processos atualizados depois dessa data (modo contínuo).
    """
    teto = config.MAX_PROCESSOS_POR_LOTE
    arquivo = arquivo_progresso(tribunal)
    chave = chave_progresso(tribunal, desde)
    salvos, ultimo_sort, criado_em = ler_progresso(arquivo, chave)
    if salvos or ultimo_sort is not None:
        print(f"Retomando a coleta do {tribunal.upper()}: {len(salvos)} processos já baixados")

    entregues = 0
    for processo in list(salvos):
        yield processo
        entregues += 1
        if teto is not None and entregues >= teto:
            return  # chegou ao teto do lote (progresso fica: ver docstring)

    base = {
        "size": config.TAMANHO_PAGINA,
        "query": montar_consulta(desde),
        "sort": [{"@timestamp": {"order": "asc"}}],
        "_source": CAMPOS,  # pede à API só os campos que vamos usar (resposta menor)
    }
    while True:
        corpo = dict(base)  # cópia nova a cada página
        if ultimo_sort is not None:
            corpo["search_after"] = ultimo_sort
        itens = buscar(tribunal, corpo)["hits"]
        if not itens:
            arquivo.unlink(missing_ok=True)
            return  # página vazia: acabou
        # ajuizados antes de DATA_INICIO saem aqui (o filtro da API falha no TJPR)
        validos = [p for p in (reduzir(item["_source"]) for item in itens) if ajuizado_no_periodo(p)]
        ultimo_sort = itens[-1]["sort"]
        salvos.extend(validos)
        gravar_progresso(arquivo, chave, criado_em, ultimo_sort, salvos)
        for processo in validos:
            yield processo
            entregues += 1
            if teto is not None and entregues >= teto:
                return  # chegou ao teto do lote (progresso fica: ver docstring)


# --- Progresso da coleta (para continuar de onde parou) -----------------------

def arquivo_progresso(tribunal):
    return RAIZ / config.ARQUIVO_PROGRESSO.format(tribunal=tribunal)


def chave_progresso(tribunal, desde):
    """O que precisa ser igual para o progresso salvo valer (mesma consulta)."""
    return {"tribunal": tribunal, "desde": desde,
            "data_inicio": config.DATA_INICIO, "classes": list(config.CLASSES_MPU)}


def ler_progresso(arquivo, chave):
    """Devolve (processos, ultimo_sort, criado_em). Sem progresso válido: ([], None, agora).

    O progresso é ignorado se for de outra consulta ou mais antigo que VALIDADE_PROGRESSO_H.
    """
    agora = dt.datetime.now().isoformat(timespec="seconds")
    if not arquivo.exists():
        return [], None, agora
    try:
        estado = json.loads(arquivo.read_text(encoding="utf-8"))
        criado = dt.datetime.fromisoformat(estado["criado_em"])
        valido = (estado["chave"] == chave
                  and dt.datetime.now() - criado < dt.timedelta(hours=config.VALIDADE_PROGRESSO_H))
    except (ValueError, KeyError, TypeError):
        valido = False
    if not valido:
        print("Progresso anterior ignorado (outra consulta, antigo ou ilegível): recomeçando.")
        return [], None, agora
    return estado["processos"], estado["ultimo_sort"], estado["criado_em"]


def gravar_progresso(arquivo, chave, criado_em, ultimo_sort, processos):
    """Grava num arquivo temporário e depois troca: se cair no meio, o anterior fica inteiro."""
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    temporario = arquivo.with_suffix(".tmp")
    temporario.write_text(json.dumps({
        "chave": chave, "criado_em": criado_em,
        "ultimo_sort": ultimo_sort, "processos": processos,
    }, ensure_ascii=False), encoding="utf-8")
    temporario.replace(arquivo)
