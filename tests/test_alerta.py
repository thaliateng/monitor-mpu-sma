"""Testes da regra do Agente Alerta e do sistema inteiro com dados fictícios."""
import os
import subprocess
import sys
from pathlib import Path

import config
from agentes.alerta import regra_alerta

RAIZ = Path(__file__).resolve().parent.parent


def ind(pct_fora, n_validos=20, referencia=40.0, vara="Vara Fictícia"):
    """Um indicador fictício: (vara, n_validos, pct_fora, mediana_h, referencia_pct)."""
    return (vara, n_validos, pct_fora, 30.0, referencia)


def test_absoluto_acima_do_limite_alerta(monkeypatch):
    monkeypatch.setattr(config, "MODO_ALERTA", "absoluto")
    monkeypatch.setattr(config, "LIMITE_PCT_FORA", 30.0)
    assert regra_alerta(ind(35.0)) == ("Vara Fictícia", 35.0, 30.0, 20)


def test_absoluto_igual_ao_limite_nao_alerta(monkeypatch):
    monkeypatch.setattr(config, "MODO_ALERTA", "absoluto")
    monkeypatch.setattr(config, "LIMITE_PCT_FORA", 30.0)
    assert regra_alerta(ind(30.0)) is None


def test_relativo_usa_referencia(monkeypatch):
    monkeypatch.setattr(config, "MODO_ALERTA", "relativo")
    assert regra_alerta(ind(35.0, referencia=40.0)) is None
    assert regra_alerta(ind(45.0, referencia=40.0)) == ("Vara Fictícia", 45.0, 40.0, 20)


def test_poucos_processos_nao_alerta(monkeypatch):
    monkeypatch.setattr(config, "MIN_PROCESSOS_VARA", 10)
    assert regra_alerta(ind(100.0, n_validos=9)) is None


def test_sem_numeros_nao_alerta(monkeypatch):
    monkeypatch.setattr(config, "MODO_ALERTA", "relativo")
    assert regra_alerta(ind(None, n_validos=0, referencia=None)) is None
    assert regra_alerta(ind(50.0, referencia=None)) is None


def test_sistema_inteiro_com_lote_ficticio():
    """Roda exemplos/simular_lote.py (todos os agentes MASPY) e confere o relatório final."""
    # PYTHONIOENCODING: força a simulação a imprimir em UTF-8 em qualquer terminal
    # (no Windows, alguns terminais usam outra codificação e o "í" de "Fictícia" quebraria a leitura)
    saida = subprocess.run(
        [sys.executable, str(RAIZ / "exemplos" / "simular_lote.py")],
        capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=RAIZ,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    ).stdout
    assert "Ending MASPY Program" in saida            # o sistema terminou sozinho
    assert "Alertas: 1" in saida
    assert "Vara Fictícia B (TJPR): 50.0% fora do prazo" in saida
