"""Testes do Coletor (E6). Nenhum teste chama a API de verdade."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import agentes.coletor as coletor
from agentes.coletor import coletar_lote, mais_recente

RAIZ = Path(__file__).resolve().parent.parent


def test_simulacao_entrega_lote_ficticio_sem_chamar_api(monkeypatch):
    def proibido(*args, **kwargs):
        raise AssertionError("a simulação não pode chamar a API")
    monkeypatch.setattr(coletor, "paginar", proibido)
    processos, ultima = coletar_lote("tjpr", "simulacao")
    assert len(processos) == 29
    assert processos[0]["numeroProcesso"] == "FICTICIO-TJPR-001"
    assert ultima is None  # processos fictícios não têm dataHoraUltimaAtualizacao


def test_numeros_ficticios_nao_se_repetem_entre_tribunais():
    a, _ = coletar_lote("tjpr", "simulacao")
    b, _ = coletar_lote("tjsc", "simulacao")
    numeros = [p["numeroProcesso"] for p in a + b]
    assert len(numeros) == len(set(numeros))


def test_api_repassa_desde_e_guarda_atualizacao_mais_recente(monkeypatch):
    chamadas = []

    def paginar_falso(tribunal, desde=None):
        chamadas.append((tribunal, desde))
        return iter([
            {"numeroProcesso": "1", "dataHoraUltimaAtualizacao": "2025-05-01T10:00:00.000Z"},
            {"numeroProcesso": "2", "dataHoraUltimaAtualizacao": "20250602080000"},
            {"numeroProcesso": "3"},
        ])
    monkeypatch.setattr(coletor, "paginar", paginar_falso)
    processos, ultima = coletar_lote("tjpr", "api", desde="2025-04-01T00:00:00.000Z")
    assert chamadas == [("tjpr", "2025-04-01T00:00:00.000Z")]
    assert len(processos) == 3
    assert ultima == "20250602080000"  # o texto original, no formato em que veio


def test_erro_da_api_sobe_para_o_agente(monkeypatch):
    def paginar_falho(tribunal, desde=None):
        raise RuntimeError("A API continuou recusando (429).")
        yield  # noqa: unreachable - transforma a função num gerador, como o paginar real
    monkeypatch.setattr(coletor, "paginar", paginar_falho)
    with pytest.raises(RuntimeError):
        coletar_lote("tjpr", "api")


def test_fonte_desconhecida():
    with pytest.raises(ValueError):
        coletar_lote("tjpr", "planilha")


def test_mais_recente_sem_processos_novos_mantem_desde():
    assert mais_recente([], "2025-01-01T00:00:00Z") == "2025-01-01T00:00:00Z"
    assert mais_recente([{"dataHoraUltimaAtualizacao": "2024-12-01T00:00:00Z"}],
                        "2025-01-01T00:00:00Z") == "2025-01-01T00:00:00Z"


def rodar_python(codigo):
    return subprocess.run(
        [sys.executable, "-c", codigo], capture_output=True, text=True, encoding="utf-8",
        timeout=90, cwd=RAIZ, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )


def test_sistema_com_dois_coletores(tmp_path):
    """Dois tribunais simulados: o AgentePrazo espera o fim_lote dos DOIS antes de consolidar."""
    r = rodar_python(
        "import main\n"
        f"ok = main.rodar(simulacao=True, tribunais=['tjpr', 'tjsc'], pasta_simulacao={str(tmp_path)!r})\n"
        "print('RESULTADO', ok)\n"
    )
    assert "RESULTADO True" in r.stdout, r.stdout + r.stderr
    dados = json.loads((tmp_path / "dados.json").read_text(encoding="utf-8"))
    assert dados["simulacao"] is True
    assert dados["resumo"]["n_processos_validos"] == 2 * 27  # 29 por tribunal, menos 2 fora da conta
    # as varas fictícias têm o mesmo nome nos 2 tribunais, mas ficam SEPARADAS: 3 + 3 varas,
    # e a Vara Fictícia B tem alerta em cada tribunal
    assert dados["resumo"]["n_varas"] == 6
    assert [a["vara"] for a in dados["alertas"]] == ["Vara Fictícia B (TJPR)", "Vara Fictícia B (TJSC)"]
    # lista para os filtros do painel: um item por processo medido, dos 2 tribunais, sem número
    processos = dados["processos"]
    assert len(processos) == 54
    assert {p["tribunal"] for p in processos} == {"TJPR", "TJSC"}
    assert all(set(p) == {"tribunal", "vara", "data", "horas", "status", "desfecho"} for p in processos)


def test_sistema_inteiro_pelo_caminho_da_api(tmp_path):
    """Caminho REAL da API (cliente -> Coletor -> 5 agentes -> painel), trocando só o servidor
    do CNJ por respostas prontas no formato do Elasticsearch: páginas de 10 processos com
    _source e sort. O resultado tem que ser igual ao da simulação."""
    r = rodar_python(
        "import functools\n"
        "import config, main\n"
        "from datajud import cliente\n"
        "from datajud.simulado import lote_ficticio\n"
        "from agentes.gestor import Gestor\n"
        "itens = [{'_source': {**p, 'campoExtra': 'x'}, 'sort': [i]}\n"
        "         for i, p in enumerate(lote_ficticio('tjpr'))]\n"
        "pedidos = []\n"
        "class Resposta:\n"
        "    status_code = 200\n"
        "    def __init__(self, hits): self.hits = hits\n"
        "    def raise_for_status(self): pass\n"
        "    def json(self): return {'hits': {'hits': self.hits}}\n"
        "def post_falso(url, json=None, headers=None, timeout=None):\n"
        "    pedidos.append((url, json))\n"
        "    depois = json.get('search_after', [-1])[0]\n"
        "    return Resposta([it for it in itens if it['sort'][0] > depois][:10])\n"
        "cliente.requests.post = post_falso\n"
        "config.PAUSA_ENTRE_CHAMADAS_S = 0\n"
        "config.TAMANHO_PAGINA = 10\n"
        "config.DATAJUD_API_KEY = 'chave-de-teste'\n"
        f"config.ARQUIVO_PROGRESSO = {str(tmp_path / 'progresso_{tribunal}.json')!r}\n"
        f"main.Gestor = functools.partial(Gestor, arquivo_painel={str(tmp_path / 'dados.json')!r},"
        f" arquivo_alertas={str(tmp_path / 'alertas.csv')!r})\n"
        "ok = main.rodar(tribunais=['tjpr'])\n"
        "print('RESULTADO', ok, 'PEDIDOS', len(pedidos), pedidos[0][0])\n"
    )
    # 29 processos em páginas de 10: 3 páginas com dados + 1 vazia que encerra
    assert ("RESULTADO True PEDIDOS 4 https://api-publica.datajud.cnj.jus.br/api_publica_tjpr/_search"
            in r.stdout), r.stdout + r.stderr
    dados = json.loads((tmp_path / "dados.json").read_text(encoding="utf-8"))
    assert dados["simulacao"] is False
    assert dados["resumo"] == {"n_varas": 3, "n_varas_com_alerta": 1, "n_processos_validos": 27}
    assert [a["vara"] for a in dados["alertas"]] == ["Vara Fictícia B (TJPR)"]


def test_falha_na_api_nao_publica_nada(tmp_path):
    """Se a 1ª coleta falha, o sistema termina sozinho, sem gravar painel nem alertas."""
    r = rodar_python(
        "import functools\n"
        "import config, main\n"
        "import agentes.coletor as coletor\n"
        "from agentes.gestor import Gestor\n"
        "def falha(tribunal, desde=None):\n"
        "    raise RuntimeError('A API continuou recusando (429).')\n"
        "    yield\n"
        "coletor.paginar = falha\n"
        "config.DATAJUD_API_KEY = 'chave-de-teste'\n"
        f"main.Gestor = functools.partial(Gestor, arquivo_painel={str(tmp_path / 'dados.json')!r},"
        f" arquivo_alertas={str(tmp_path / 'alertas.csv')!r})\n"
        "print('RESULTADO', main.rodar(tribunais=['tjpr']))\n"
    )
    assert "RESULTADO False" in r.stdout, r.stdout + r.stderr
    assert "ERRO na coleta do TJPR" in r.stdout
    assert not (tmp_path / "dados.json").exists()
    assert not (tmp_path / "alertas.csv").exists()
