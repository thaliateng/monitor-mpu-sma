"""Baixa uma amostra do TJPR e salva 10 processos variados como casos de teste.

Uso:  python exemplos/salvar_amostra.py                 (tudo)
      python exemplos/salvar_amostra.py --so-contagem   (só as contagens, rápido)

O que faz:
1. conta quantos processos de MPU existem no TJPR desde DATA_INICIO, por classe,
   e também no TJSC e no TJRS (só a contagem, para escolher o 2º tribunal);
2. percorre até 300 processos com paginar();
3. escolhe 10 casos variados e grava cada um em tests/dados/<numeroProcesso>.json;
4. mostra quais tipos de caso achou e quais faltaram;
5. mostra se o campo dataHoraUltimaAtualizacao vem preenchido (decide o modo contínuo).
"""
import json
import sys
from collections import Counter
from itertools import islice
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))  # permite importar config e datajud rodando daqui

import config  # noqa: E402
from datajud.cliente import buscar, paginar  # noqa: E402
from datajud.datas import complementos, ler_data  # noqa: E402

TRIBUNAL = "tjpr"
TRIBUNAIS_CANDIDATOS = []  # decidido em 2026-12-03: o projeto fica só no TJPR
LIMITE_AMOSTRA = 300
TAMANHO_PAGINA_AMOSTRA = 20  # páginas menores: a API sobrecarregada dá 504 com 100
MINIMO_PARA_SEGUIR = 30      # se a API cair no meio, segue com o que já veio (se for o bastante)
QTD_CASOS = 10
PASTA_DADOS = RAIZ / "tests" / "dados"

COD_ANTIGOS = {11423, 11424, 11425}
COD_NOVOS = {15486, 15487, 15488}

# Tipos de caso que queremos ter nos testes (nome -> explicação)
TIPOS = {
    "decisao_codigo_antigo": "tem decisão com código antigo (11423/11424/11425)",
    "decisao_codigo_novo": "tem decisão com código novo (15486/15487/15488)",
    "declinio_941": "tem declínio de competência (941)",
    "sem_conclusao_para_decisao": "não tem movimento 51 com complemento 'para decisão'",
    "sem_decisao": "não tem nenhuma decisão sobre a medida",
}


def contar_por_classe(tribunal):
    """Pergunta à API só o TOTAL (size=0 = não manda processos; track_total_hits = conta tudo).

    Se der erro de acesso ou o total for 0, avisa: provavelmente os processos de MPU
    desse tribunal estão em segredo de justiça (não aparecem na API pública).
    """
    print(f"Total de processos de MPU no {tribunal.upper()} ajuizados desde {config.DATA_INICIO}:")
    soma = 0
    for codigo in config.CLASSES_MPU:
        corpo = {
            "size": 0,
            "track_total_hits": True,
            "query": {"bool": {"filter": [
                {"term": {"classe.codigo": codigo}},
                {"range": {"dataAjuizamento": {"gte": config.DATA_INICIO}}},
            ]}},
        }
        try:
            total = buscar(tribunal, corpo)["total"]["value"]
        except Exception as erro:  # noqa: BLE001 - queremos avisar e seguir para o próximo
            print(f"  classe {codigo}: ERRO ({type(erro).__name__}: {str(erro)[:120]})")
            print("  AVISO: erro de acesso. Os processos podem estar em segredo de justiça "
                  "ou a API está indisponível.")
            continue
        soma += total
        print(f"  classe {codigo}: {total}")
    if soma == 0:
        print(f"  AVISO: nenhum processo de MPU no {tribunal.upper()}. Provavelmente estão "
              "em segredo de justiça (ou a consulta falhou).")


def tipos_do_processo(proc):
    """Diz em quais tipos de caso (TIPOS) este processo se encaixa."""
    movimentos = proc.get("movimentos") or []
    codigos = {m.get("codigo") for m in movimentos}
    tem_conclusao = any(
        m.get("codigo") == config.COD_CONCLUSAO
        and any("decis" in c.lower() for c in complementos(m))
        for m in movimentos
    )
    tipos = set()
    if codigos & COD_ANTIGOS:
        tipos.add("decisao_codigo_antigo")
    if codigos & COD_NOVOS:
        tipos.add("decisao_codigo_novo")
    if config.COD_DECLINIO in codigos:
        tipos.add("declinio_941")
    if not tem_conclusao:
        tipos.add("sem_conclusao_para_decisao")
    if not codigos & (COD_ANTIGOS | COD_NOVOS):
        tipos.add("sem_decisao")
    return tipos


def vara(proc):
    return (proc.get("orgaoJulgador") or {}).get("nome") or "?"


def escolher_casos(processos):
    """Escolhe até QTD_CASOS processos variados.

    1º) um processo para cada tipo de TIPOS, preferindo uma vara ainda não usada;
    2º) completa até QTD_CASOS preferindo varas novas e a classe menos representada.
    """
    escolhidos = []
    varas_usadas = set()

    def pegar(proc):
        escolhidos.append(proc)
        varas_usadas.add(vara(proc))

    for tipo in TIPOS:
        candidatos = [p for p in processos if tipo in p["_tipos"] and p not in escolhidos]
        if candidatos:
            candidatos.sort(key=lambda p: vara(p) in varas_usadas)  # vara nova primeiro
            pegar(candidatos[0])

    while len(escolhidos) < QTD_CASOS:
        resto = [p for p in processos if p not in escolhidos]
        if not resto:
            break
        classes = [p["classe"]["codigo"] for p in escolhidos if p.get("classe")]
        resto.sort(key=lambda p: (
            vara(p) in varas_usadas,                                  # vara nova primeiro
            classes.count((p.get("classe") or {}).get("codigo")),     # classe menos usada
            -len(p["_tipos"]),                                        # mais tipos de caso
        ))
        pegar(resto[0])
    return escolhidos


def main():
    for tribunal in [TRIBUNAL] + TRIBUNAIS_CANDIDATOS:
        contar_por_classe(tribunal)
        print()
    if "--so-contagem" in sys.argv:
        return

    print(f"\nPercorrendo até {LIMITE_AMOSTRA} processos com paginar()...")
    config.TAMANHO_PAGINA = TAMANHO_PAGINA_AMOSTRA  # vale só para esta execução
    processos = []
    try:
        for proc in islice(paginar(TRIBUNAL), LIMITE_AMOSTRA):
            processos.append(proc)
    except Exception as erro:  # noqa: BLE001 - API caiu no meio: aproveita o que já veio
        print(f"  a API falhou depois de {len(processos)} processos: {type(erro).__name__}")
        if len(processos) < MINIMO_PARA_SEGUIR:
            raise SystemExit(1)
        print("  seguindo com os processos já recebidos")
    print(f"  recebidos: {len(processos)}")
    for p in processos:
        p["_tipos"] = tipos_do_processo(p)  # marca temporária, não vai para o arquivo

    print("\nQuantos dos processos lidos se encaixam em cada tipo:")
    for tipo in TIPOS:
        print(f"  {tipo:28s} {sum(tipo in p['_tipos'] for p in processos):4d}")

    casos = escolher_casos(processos)
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    print(f"\nCasos de teste gravados em {PASTA_DADOS.relative_to(RAIZ)}:")
    for p in casos:
        tipos = sorted(p.pop("_tipos"))
        arquivo = PASTA_DADOS / f"{p['numeroProcesso']}.json"
        arquivo.write_text(json.dumps(p, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  {arquivo.name}  classe={p['classe']['codigo']}  vara={vara(p)}  tipos={tipos}")

    print("\nResumo dos tipos de caso:")
    cobertos = set()
    for p in casos:
        cobertos |= tipos_do_processo(p)
    for tipo, explicacao in TIPOS.items():
        marca = "ENCONTRADO" if tipo in cobertos else "FALTOU    "
        print(f"  [{marca}] {explicacao}")
    n_varas = len({vara(p) for p in casos})
    print(f"  [{'ENCONTRADO' if n_varas >= 2 else 'FALTOU    '}] pelo menos 2 varas diferentes "
          f"({n_varas} varas)")

    print("\nCampo dataHoraUltimaAtualizacao (decide se o modo contínuo é viável):")
    preenchidos = [p["dataHoraUltimaAtualizacao"] for p in processos if p.get("dataHoraUltimaAtualizacao")]
    print(f"  preenchido em {len(preenchidos)} de {len(processos)} processos")
    if preenchidos:
        print(f"  exemplo do formato: {preenchidos[0]!r}")
        formatos = Counter("ISO (com '-')" if "-" in s else "compacto (só dígitos)" for s in preenchidos)
        print(f"  formatos encontrados: {dict(formatos)}")
        datas = [d for d in map(ler_data, preenchidos) if d]
        if datas:
            print(f"  mais antiga / mais recente: {min(datas)} / {max(datas)}")
    ajuiz = [p["dataAjuizamento"] for p in processos if p.get("dataAjuizamento")]
    if ajuiz:
        print(f"  (para comparar) exemplo de dataAjuizamento: {ajuiz[0]!r}")


if __name__ == "__main__":
    main()
