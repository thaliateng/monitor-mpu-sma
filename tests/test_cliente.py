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


def test_buscar_tenta_de_novo_depois_de_504(monkeypatch):
    respostas = []

    class Resposta:
        def __init__(self, status):
            self.status_code = status

        def raise_for_status(self):
            pass

        def json(self):
            return {"hits": {"hits": ["ok"]}}

    sequencia = [Resposta(504), Resposta(429), Resposta(200)]

    def post_falso(url, **kwargs):
        respostas.append(1)
        return sequencia.pop(0)

    monkeypatch.setattr(cliente.requests, "post", post_falso)
    monkeypatch.setattr(cliente.time, "sleep", lambda s: None)
    assert cliente.buscar("tjpr", {}) == {"hits": ["ok"]}
    assert len(respostas) == 3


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


def test_retoma_de_onde_parou_depois_de_falha(monkeypatch):
    """1ª execução: a API cai na 2ª página. 2ª execução: entrega o que já tinha e
    pede só a página seguinte (search_after com o sort salvo), sem repetir a 1ª."""
    def buscar_que_cai(tribunal, corpo):
        if "search_after" in corpo:
            raise RuntimeError("A API continuou recusando (429).")
        return {"hits": [processo_falso(1), processo_falso(2)]}

    monkeypatch.setattr(cliente, "buscar", buscar_que_cai)
    recebidos = []
    try:
        for p in cliente.paginar("tjpr"):
            recebidos.append(p["numeroProcesso"])
    except RuntimeError:
        pass
    assert recebidos == ["0000001", "0000002"]
    assert cliente.arquivo_progresso("tjpr").exists()

    pedidos = api_falsa(monkeypatch, [[processo_falso(3)], []])
    resultado = [p["numeroProcesso"] for p in cliente.paginar("tjpr")]
    assert resultado == ["0000001", "0000002", "0000003"]
    assert pedidos[0]["search_after"] == [1002]   # continuou depois do processo 2
    assert not cliente.arquivo_progresso("tjpr").exists()  # terminou: apagou o progresso


def test_retomada_respeita_o_teto(monkeypatch):
    monkeypatch.setattr(config, "MAX_PROCESSOS_POR_LOTE", 2)
    arquivo = cliente.arquivo_progresso("tjpr")
    cliente.gravar_progresso(arquivo, cliente.chave_progresso("tjpr", None), "2099-01-01T00:00:00",
                             [1001], [{"numeroProcesso": "0000001"}])
    monkeypatch.setattr(cliente.dt, "datetime", _datetime_fixo("2099-01-01T01:00:00"))
    pedidos = api_falsa(monkeypatch, [[processo_falso(2), processo_falso(3)]])
    resultado = [p["numeroProcesso"] for p in cliente.paginar("tjpr")]
    assert resultado == ["0000001", "0000002"]
    assert len(pedidos) == 1 and pedidos[0]["search_after"] == [1001]
    assert arquivo.exists()  # parou no teto: o progresso fica para um teto maior depois


def test_teto_maior_aproveita_o_que_ja_foi_baixado(monkeypatch):
    """Rodada com teto 2 e depois com teto 4: a 2ª não repete as páginas da 1ª."""
    monkeypatch.setattr(config, "MAX_PROCESSOS_POR_LOTE", 2)
    api_falsa(monkeypatch, [[processo_falso(1), processo_falso(2)]])
    assert [p["numeroProcesso"] for p in cliente.paginar("tjpr")] == ["0000001", "0000002"]

    monkeypatch.setattr(config, "MAX_PROCESSOS_POR_LOTE", 4)
    pedidos = api_falsa(monkeypatch, [[processo_falso(3)], []])
    resultado = [p["numeroProcesso"] for p in cliente.paginar("tjpr")]
    assert resultado == ["0000001", "0000002", "0000003"]
    assert pedidos[0]["search_after"] == [1002]
    assert not cliente.arquivo_progresso("tjpr").exists()  # as páginas acabaram: apagou


def test_progresso_de_outra_consulta_e_ignorado(monkeypatch):
    arquivo = cliente.arquivo_progresso("tjpr")
    chave_antiga = {**cliente.chave_progresso("tjpr", None), "data_inicio": "2020-01-01"}
    cliente.gravar_progresso(arquivo, chave_antiga, "2099-01-01T00:00:00", [1001],
                             [{"numeroProcesso": "VELHO"}])
    pedidos = api_falsa(monkeypatch, [[processo_falso(1)], []])
    resultado = [p["numeroProcesso"] for p in cliente.paginar("tjpr")]
    assert resultado == ["0000001"]
    assert "search_after" not in pedidos[0]   # recomeçou do zero


def test_progresso_antigo_e_ignorado(monkeypatch):
    arquivo = cliente.arquivo_progresso("tjpr")
    cliente.gravar_progresso(arquivo, cliente.chave_progresso("tjpr", None), "2020-01-01T00:00:00",
                             [1001], [{"numeroProcesso": "VELHO"}])
    pedidos = api_falsa(monkeypatch, [[processo_falso(1)], []])
    resultado = [p["numeroProcesso"] for p in cliente.paginar("tjpr")]
    assert resultado == ["0000001"]
    assert "search_after" not in pedidos[0]


def _datetime_fixo(agora_iso):
    """Um datetime cujo now() devolve sempre 'agora_iso' (para testar a validade do progresso)."""
    import datetime as dt

    class Fixo(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromisoformat(agora_iso)
    return Fixo


def test_modo_continuo_filtra_por_atualizacao(monkeypatch):
    pedidos = api_falsa(monkeypatch, [[]])
    list(cliente.paginar("tjpr", desde="2025-06-01T00:00:00"))
    filtros = pedidos[0]["query"]["bool"]["filter"]
    faixa = [f["range"]["dataHoraUltimaAtualizacao"] for f in filtros
             if "dataHoraUltimaAtualizacao" in f.get("range", {})]
    assert faixa and "gt" in faixa[0]
