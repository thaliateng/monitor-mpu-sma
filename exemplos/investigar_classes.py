"""Investiga em quais CLASSES cada tribunal registra as medidas protetivas (MPU).

Uso:  python exemplos/investigar_classes.py              (TJSC e TJPR)
      python exemplos/investigar_classes.py tjsc tjrs    (outros tribunais)

Por quê: o sistema busca só as classes de config.CLASSES_MPU. Se um tribunal usa
outra classe para as MPUs, esses processos ficam de fora da contagem.

Como: em vez de filtrar pela classe, procuramos os processos (ajuizados desde
DATA_INICIO) por dois caminhos e pedimos à API só a CONTAGEM POR CLASSE:
  A) processos que têm um movimento de decisão sobre MPU (tabela nacional do CNJ);
  B) processos com assunto de violência doméstica contra a mulher.
size=0: nenhum processo é baixado, só os totais (nenhum dado pessoal).

Cada consulta é UMA chamada, sem nova tentativa. Se vier 429, para na hora.
A chave nunca é mostrada na tela.
"""
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import requests  # noqa: E402

import config  # noqa: E402

TRIBUNAIS_PADRAO = ["tjsc", "tjpr"]
COD_DECISAO_MPU = [11423, 11424, 11425, 15486, 15487, 15488]
MAX_CLASSES = 15  # quantas classes mostrar em cada consulta

CONSULTAS = {
    "A) com movimento de decisão sobre MPU": {"terms": {"movimentos.codigo": COD_DECISAO_MPU}},
    "B) com assunto 'violência doméstica'": {"match_phrase": {"assuntos.nome": "violência doméstica"}},
}


def consultar(tribunal, filtro):
    """Uma chamada: total de processos com o filtro e a contagem por classe."""
    corpo = {
        "size": 0,
        "track_total_hits": True,
        "query": {"bool": {"filter": [
            filtro,
            {"range": {"dataAjuizamento": {"gte": config.DATA_INICIO}}},
        ]}},
        "aggs": {"classes": {
            "terms": {"field": "classe.codigo", "size": MAX_CLASSES},
            # 1 exemplo de cada classe, só para mostrar o nome dela
            "aggs": {"nome": {"top_hits": {"size": 1, "_source": ["classe.nome"]}}},
        }},
    }
    url = config.DATAJUD_URL.format(tribunal=tribunal)
    cab = {"Authorization": f"APIKey {config.DATAJUD_API_KEY}", "Content-Type": "application/json"}
    inicio = time.time()
    try:
        r = requests.post(url, json=corpo, headers=cab, timeout=config.TEMPO_LIMITE_API_S)
    except requests.RequestException as erro:
        print(f"    sem resposta após {time.time() - inicio:.0f} s: {type(erro).__name__}")
        return False
    print(f"    status {r.status_code} em {time.time() - inicio:.1f} s")
    if r.status_code == 429:
        print("    429: a API está sobrecarregada. Parando aqui (sem insistir).")
        return False
    if r.status_code != 200:
        print(f"    resposta inesperada: {r.text[:300]}")
        return False

    dados = r.json()
    total = dados["hits"]["total"]["value"]
    print(f"    processos encontrados: {total}")
    if total == 0:
        print("    (zero: o tribunal pode não enviar esses processos à API pública,"
              " ou o campo não aceita esse tipo de filtro)")
    for balde in dados.get("aggregations", {}).get("classes", {}).get("buckets", []):
        codigo = balde["key"]
        exemplos = balde["nome"]["hits"]["hits"]
        nome = ((exemplos[0]["_source"].get("classe") or {}).get("nome") if exemplos else None) or "?"
        marca = "  <- já usada no sistema" if codigo in config.CLASSES_MPU else ""
        print(f"      classe {codigo:>6}  {balde['doc_count']:>7}  {nome}{marca}")
    time.sleep(config.PAUSA_ENTRE_CHAMADAS_S)
    return True


def main():
    tribunais = [t.lower() for t in sys.argv[1:]] or TRIBUNAIS_PADRAO
    if not config.DATAJUD_API_KEY:
        raise SystemExit("Falta a chave da API: copie .env.exemplo para .env.")

    print(f"Classes usadas hoje no sistema: {config.CLASSES_MPU}")
    print(f"Processos ajuizados desde {config.DATA_INICIO}\n")
    for tribunal in tribunais:
        print(f"== {tribunal.upper()}")
        for titulo, filtro in CONSULTAS.items():
            print(f"  {titulo}")
            if not consultar(tribunal, filtro):
                raise SystemExit(1)
        print()

    print("Como ler: se uma classe que NÃO é usada no sistema aparece com muitos")
    print("processos, ela pode ser o código que esse tribunal usa para as MPUs.")


if __name__ == "__main__":
    main()
