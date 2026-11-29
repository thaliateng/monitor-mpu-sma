from datajud.datas import complementos, ler_data


def test_data_iso():
    assert ler_data("2025-03-10T14:30:00Z").hour == 14


def test_data_compacta():
    assert ler_data("20250310143000").minute == 30


def test_data_vazia():
    assert ler_data("") is None


def test_complemento_corrige_codificacao():
    mov = {"complementosTabelados": [{"nome": "para decisÃ£o"}]}
    assert complementos(mov) == ["para decisão"]
