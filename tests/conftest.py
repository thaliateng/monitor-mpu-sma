"""Configuração comum a todos os testes."""
import pytest

import config


@pytest.fixture(autouse=True)
def progresso_em_pasta_temporaria(tmp_path, monkeypatch):
    """O progresso da coleta vai para uma pasta temporária, nunca para saida/ de verdade
    (assim um teste não retoma uma coleta real em andamento, nem deixa arquivo para trás)."""
    monkeypatch.setattr(config, "ARQUIVO_PROGRESSO", str(tmp_path / "progresso_{tribunal}.json"))
