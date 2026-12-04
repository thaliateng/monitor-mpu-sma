"""Verifica, com UMA chamada e sem insistir, se a API do DataJud voltou.

Uso:  python exemplos/verificar_api.py          (TJPR)
      python exemplos/verificar_api.py tjsc     (outro tribunal)

O que faz:
1. pede à API 1 processo de MPU (as mesmas classes e data de início do config.py);
2. mostra o status da resposta e quanto tempo levou;
3. se respondeu, confere se os campos que o sistema usa vêm preenchidos e diz o
   próximo passo. Se vier 429 (sobrecarga), para na hora: não tenta de novo.

A chave nunca é mostrada na tela.
"""
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import requests  # noqa: E402

import config  # noqa: E402
from datajud.cliente import CAMPOS, montar_consulta  # noqa: E402


def main():
    tribunal = sys.argv[1].lower() if len(sys.argv) > 1 else config.TRIBUNAIS[0]
    if not config.DATAJUD_API_KEY:
        raise SystemExit("Falta a chave da API: copie .env.exemplo para .env.")

    corpo = {
        "size": 1,
        "track_total_hits": True,
        "query": montar_consulta(),
        "sort": [{"@timestamp": {"order": "asc"}}],
    }
    url = config.DATAJUD_URL.format(tribunal=tribunal)
    cab = {"Authorization": f"APIKey {config.DATAJUD_API_KEY}", "Content-Type": "application/json"}
    print(f"Consultando {tribunal.upper()} (1 chamada, sem nova tentativa)...")
    inicio = time.time()
    try:
        r = requests.post(url, json=corpo, headers=cab, timeout=config.TEMPO_LIMITE_API_S)
    except requests.RequestException as erro:
        print(f"  sem resposta após {time.time() - inicio:.0f} s: {type(erro).__name__}")
        print("  A API continua indisponível. Use: python main.py --simulacao")
        raise SystemExit(1)
    print(f"  status {r.status_code} em {time.time() - inicio:.1f} s")

    if r.status_code == 429:
        print("  429: a API está sobrecarregada. Tente mais tarde; não insista.")
        print("  Enquanto isso: python main.py --simulacao")
        raise SystemExit(1)
    if r.status_code != 200:
        print(f"  resposta inesperada: {r.text[:300]}")
        raise SystemExit(1)

    hits = r.json()["hits"]
    total = hits["total"]["value"]
    print(f"  A API RESPONDEU. Processos de MPU desde {config.DATA_INICIO}: {total}")
    if not hits["hits"]:
        print("  Nenhum processo veio: podem estar em segredo de justiça neste tribunal.")
        raise SystemExit(1)

    item = hits["hits"][0]
    fonte = item["_source"]
    print("\nCampos que o sistema usa (preenchido / vazio):")
    for campo in CAMPOS:
        print(f"  {campo:28s} {'ok' if fonte.get(campo) else 'VAZIO'}")
    print(f"  {'sort (para paginar)':28s} {'ok' if item.get('sort') else 'VAZIO'}")
    print(f"  movimentos neste processo:   {len(fonte.get('movimentos') or [])}")

    print("\nPróximos passos:")
    print("  1. python exemplos/salvar_amostra.py --so-contagem   (escolher o 2º tribunal)")
    print("  2. python exemplos/salvar_amostra.py                 (casos reais para os testes)")
    print("  3. python main.py                                    (rodada real -> painel público)")


if __name__ == "__main__":
    main()
