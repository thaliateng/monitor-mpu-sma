"""Testes do cliente do DataJud SEM chamar a API de verdade.

Com monkeypatch, trocamos a função buscar() por uma "API falsa" que devolve páginas
prontas e anota cada pedido recebido. Assim conferimos a lógica de paginação.
"""
import config
from datajud import cliente


def processo_falso(n):
    """Um item no formato que a API devolve: _source (o processo) + sort (valor de ordenação)."""
    return {
        "_source": {
            "numeroProcesso": f"000000{n}",
            "tribunal": "TJPR",
            "dataAjuizamento": "2025-02-01T10:00:00.000Z",
            "dataHoraUltimaAtualizacao": "2025-03-01T10:00:00.000Z",
            "classe": {"codigo": 1268, "nome": "MPU"},
            "orgaoJulgador": {"codigo": 1, "nome": "Vara X"},
            "movimentos": [],
            "campoQueNaoUsamos": "deve sumir",
        },
        "sort": [1000 + n],
    }


def api_falsa(monkeypatch, paginas):
    """Troca cliente.buscar por uma função que devolve 'paginas' em ordem e guarda os pedidos."""
    pedidos = []
    restantes = list(paginas)

    def buscar_falso(tribunal, corpo):
        pedidos.append(corpo)
        return {"hits": restantes.pop(0) if restantes else []}

    monkeypatch.setattr(cliente, "buscar", buscar_falso)
    return pedidos


def test_junta_duas_paginas_e_para_na_vazia(monkeypatch):
    pedidos = api_falsa(monkeypatch, [
        [processo_falso(1), processo_falso(2)],
        [processo_falso(3)],
        [],
    ])
    resultado = list(cliente.paginar("tjpr"))
    assert [p["numeroProcesso"] for p in resultado] == ["0000001", "0000002", "0000003"]
    assert len(pedidos) == 3  # 2 páginas com dados + 1 vazia que encerra


def test_search_after_usa_sort_do_ultimo_item(monkeypatch):
    pedidos = api_falsa(monkeypatch, [[processo_falso(1), processo_falso(2)], []])
    list(cliente.paginar("tjpr"))
    assert "search_after" not in pedidos[0]          # 1ª chamada não tem search_after
    assert pedidos[1]["search_after"] == [1002]      # 2ª usa o sort do último item da 1ª
    assert pedidos[0]["sort"] == [{"@timestamp": {"order": "asc"}}]


def test_respeita_teto_do_lote(monkeypatch):
    monkeypatch.setattr(config, "MAX_PROCESSOS_POR_LOTE", 3)
    pedidos = api_falsa(monkeypatch, [
        [processo_falso(1), processo_falso(2)],
        [processo_falso(3), processo_falso(4)],
        [processo_falso(5)],
    ])
    resultado = list(cliente.paginar("tjpr"))
    assert len(resultado) == 3
    assert len(pedidos) == 2  # não pediu a 3ª página


def test_processo_reduzido_aos_campos_combinados(monkeypatch):
    api_falsa(monkeypatch, [[processo_falso(1)], []])
    (proc,) = list(cliente.paginar("tjpr"))
    assert set(proc) == set(cliente.CAMPOS)
    assert "campoQueNaoUsamos" not in proc


def test_paginar_repassa_o_tribunal(monkeypatch):
    tribunais = []
    monkeypatch.setattr(cliente, "buscar", lambda tribunal, corpo: tribunais.append(tribunal) or {"hits": []})
    list(cliente.paginar("tjsc"))
    assert tribunais == ["tjsc"]


def test_buscar_monta_url_do_tribunal(monkeypatch):
    urls = []

    class RespostaFalsa:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"hits": {"hits": []}}

    def post_falso(url, **kwargs):
        urls.append(url)
        return RespostaFalsa()

    monkeypatch.setattr(cliente.requests, "post", post_falso)
    monkeypatch.setattr(config, "PAUSA_ENTRE_CHAMADAS_S", 0)
    cliente.buscar("tjrs", {})
    assert urls == ["https://api-publica.datajud.cnj.jus.br/api_publica_tjrs/_search"]


def test_filtros_da_consulta(monkeypatch):
    pedidos = api_falsa(monkeypatch, [[]])
    list(cliente.paginar("tjpr"))
    filtros = pedidos[0]["query"]["bool"]["filter"]
    assert {"terms": {"classe.codigo": [1268, 15309]}} in filtros
    assert any("dataAjuizamento" in f.get("range", {}) for f in filtros)
    assert not any("dataHoraUltimaAtualizacao" in f.get("range", {}) for f in filtros)


def processo_ajuizado_em(n, data):
    item = processo_falso(n)
    item["_source"]["dataAjuizamento"] = data
    return item


def test_descarta_ajuizados_antes_de_data_inicio(monkeypatch):
    # No TJPR a data vem compacta e o filtro da API deixou passar processos antigos.
    api_falsa(monkeypatch, [[
        processo_ajuizado_em(1, "20170801165524"),            # 2017, compacto: sai
        processo_ajuizado_em(2, "20250129171851"),            # 2025, compacto: fica
        processo_ajuizado_em(3, "2024-12-31T23:59:59.000Z"),  # 2024, ISO: sai
        processo_ajuizado_em(4, "2025-01-01T00:00:00.000Z"),  # exatamente DATA_INICIO: fica
        processo_ajuizado_em(5, None),                        # sem data: sai
    ], []])
    resultado = list(cliente.paginar("tjpr"))
    assert [p["numeroProcesso"] for p in resultado] == ["0000002", "0000004"]


def test_descartados_nao_contam_para_o_teto(monkeypatch):
    monkeypatch.setattr(config, "MAX_PROCESSOS_POR_LOTE", 2)
    api_falsa(monkeypatch, [
        [processo_ajuizado_em(1, "20170801165524"), processo_ajuizado_em(2, "20230724193154")],
        [processo_falso(3), processo_falso(4), processo_falso(5)],
    ])
    resultado = list(cliente.paginar("tjpr"))
    assert [p["numeroProcesso"] for p in resultado] == ["0000003", "0000004"]


def test_modo_continuo_filtra_por_atualizacao(monkeypatch):
    pedidos = api_falsa(monkeypatch, [[]])
    list(cliente.paginar("tjpr", desde="2025-06-01T00:00:00"))
    filtros = pedidos[0]["query"]["bool"]["filter"]
    faixa = [f["range"]["dataHoraUltimaAtualizacao"] for f in filtros
             if "dataHoraUltimaAtualizacao" in f.get("range", {})]
    assert faixa and "gt" in faixa[0]
