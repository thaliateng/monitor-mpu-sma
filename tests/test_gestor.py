"""Testes das saídas do Gestor (painel JSON e CSV de alertas), sem MASPY e com dados fictícios."""
import json
import subprocess
import sys
from pathlib import Path

from agentes.gestor import gravar_alertas_csv, gravar_painel, montar_painel

RAIZ = Path(__file__).resolve().parent.parent

INDICADORES = [
    ("Vara Fictícia B", 12, 50.0, 48.5, 39.6),
    ("Vara Fictícia A", 12, 8.3, 27.0, 39.6),
    ("Vara Fictícia C", 0, None, None, 39.6),
]
ALERTAS = [("Vara Fictícia B", 50.0, 30.0, 12)]


def test_montar_painel_desfechos_em_ordem_fixa():
    por_desfecho = [("nao_concedida", 3, 0.0, 10.0), ("concedida", 5, 20.0, 30.0),
                    ("concedida_em_parte", 0, None, None)]
    dados = montar_painel(INDICADORES, ALERTAS, "x", por_desfecho)
    assert [d["desfecho"] for d in dados["desfechos"]] == [
        "concedida", "concedida_em_parte", "nao_concedida"]
    assert dados["desfechos"][0] == {"desfecho": "concedida", "n_validos": 5,
                                     "pct_fora": 20.0, "mediana_h": 30.0}


def test_montar_painel():
    dados = montar_painel(INDICADORES, ALERTAS, "2026-12-01T10:00:00")
    assert dados["gerado_em"] == "2026-12-01T10:00:00"
    assert dados["resumo"] == {"n_varas": 3, "n_varas_com_alerta": 1, "n_processos_validos": 24}
    assert [v["vara"] for v in dados["varas"]] == ["Vara Fictícia A", "Vara Fictícia B", "Vara Fictícia C"]
    assert [v["alerta"] for v in dados["varas"]] == [False, True, False]
    assert dados["varas"][2]["pct_fora"] is None
    assert dados["alertas"] == [
        {"vara": "Vara Fictícia B", "pct_fora": 50.0, "limite": 30.0, "n_validos": 12}
    ]


def test_gravar_painel_utf8_e_sem_temporario(tmp_path):
    caminho = tmp_path / "painel" / "dados.json"
    gravar_painel(montar_painel(INDICADORES, ALERTAS, "x"), caminho)
    texto = caminho.read_text(encoding="utf-8")
    assert "Vara Fictícia A" in texto            # acentos gravados como letras, não í
    assert json.loads(texto)["resumo"]["n_varas"] == 3
    assert not (tmp_path / "painel" / "dados.tmp").exists()


def test_csv_acumula_historico_formato_excel(tmp_path):
    caminho = tmp_path / "alertas.csv"
    gravar_alertas_csv(ALERTAS, caminho, "2026-12-01T10:00:00")
    gravar_alertas_csv(ALERTAS, caminho, "2026-12-02T10:00:00")
    linhas = caminho.read_text(encoding="utf-8-sig").splitlines()
    assert linhas == [
        "gerado_em;vara;pct_fora;limite;n_validos",
        "2026-12-01T10:00:00;Vara Fictícia B;50,0;30,0;12",
        "2026-12-02T10:00:00;Vara Fictícia B;50,0;30,0;12",
    ]


def test_rodada_sem_alertas_cria_so_cabecalho(tmp_path):
    caminho = tmp_path / "alertas.csv"
    gravar_alertas_csv([], caminho, "x")
    assert caminho.read_text(encoding="utf-8-sig").splitlines() == ["gerado_em;vara;pct_fora;limite;n_validos"]


def test_simulacao_grava_fora_do_painel_publico():
    """A simulação (dados fictícios) grava em saida/simulacao/ e não toca em docs/painel/."""
    painel_publico = RAIZ / "docs" / "painel" / "dados.json"
    antes = painel_publico.read_bytes() if painel_publico.exists() else None
    subprocess.run([sys.executable, str(RAIZ / "exemplos" / "simular_lote.py")],
                   capture_output=True, timeout=60, cwd=RAIZ, check=True)
    depois = painel_publico.read_bytes() if painel_publico.exists() else None
    assert antes == depois
    dados = json.loads((RAIZ / "saida" / "simulacao" / "dados.json").read_text(encoding="utf-8"))
    assert dados["resumo"]["n_varas_com_alerta"] == 1
    assert dados["simulacao"] is True
    assert len(dados["desfechos"]) == 3
    assert sum(d["n_validos"] for d in dados["desfechos"]) == dados["resumo"]["n_processos_validos"]
