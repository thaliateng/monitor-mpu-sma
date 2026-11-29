"""Cliente da API pública do DataJud.

Etapa E1. Hoje tem só a função buscar() do teste, lendo a chave do .env.
Falta (E1): paginação com search_after, filtro por classe/data e filtro por
dataHoraUltimaAtualizacao para o modo contínuo.
"""
import time

import requests

import config


def buscar(tribunal, corpo):
    """Faz uma consulta Elasticsearch. Espera e tenta de novo quando a API devolve 429."""
    url = config.DATAJUD_URL.format(tribunal=tribunal)
    cab = {"Authorization": f"APIKey {config.DATAJUD_API_KEY}", "Content-Type": "application/json"}
    for tentativa in range(config.MAX_TENTATIVAS_429):
        r = requests.post(url, json=corpo, headers=cab, timeout=60)
        if r.status_code == 429:
            time.sleep(15 * (tentativa + 1))
            continue
        r.raise_for_status()
        time.sleep(config.PAUSA_ENTRE_CHAMADAS_S)
        return r.json()["hits"]
    raise RuntimeError("A API continuou recusando (429). Espere alguns minutos e rode de novo.")


def paginar(tribunal, desde=None):
    """TODO (E1): gera os processos página a página com search_after.

    desde: se informado, traz só processos atualizados depois dessa data (modo contínuo).
    """
    raise NotImplementedError
