"""Testes dos indicadores por vara com resultados FICTÍCIOS."""
import config
from nucleo.indicadores import indicadores_por_desfecho, indicadores_por_vara, percentil


def res(vara, horas, status, codigo=15486):
    """Um resultado_prazo fictício:
    (numero_processo, vara, horas, codigo, status, tribunal, data_conclusao)."""
    return ("FICTICIO", vara, horas, codigo, status, None, "2025-03-10")  # sem tribunal: nome simples


def test_percentual_fora_e_mediana(monkeypatch):
    monkeypatch.setattr(config, "MIN_PROCESSOS_VARA", 1)
    resultados = [
        res("Vara A", 10.0, "no_prazo"),
        res("Vara A", 20.0, "no_prazo"),
        res("Vara A", 30.0, "no_prazo"),
        res("Vara A", 100.0, "fora"),
    ]
    (vara, n, pct, mediana, _), = indicadores_por_vara(resultados)
    assert (vara, n, pct, mediana) == ("Vara A", 4, 25.0, 25.0)


def test_declinio_e_sem_dados_nao_entram_na_conta():
    resultados = [
        res("Vara A", 10.0, "no_prazo"),
        res("Vara A", 60.0, "fora"),
        res("Vara A", None, "declinio"),
        res("Vara A", None, "sem_dados"),
    ]
    (_, n, pct, mediana, _), = indicadores_por_vara(resultados)
    assert (n, pct, mediana) == (2, 50.0, 35.0)


def test_vara_sem_validos_aparece_com_none():
    (indicador,) = indicadores_por_vara([res("Vara B", None, "sem_dados")])
    assert indicador == ("Vara B", 0, None, None, None)


def test_varas_em_ordem_alfabetica():
    resultados = [res("Vara C", 1.0, "no_prazo"), res("Vara A", 1.0, "no_prazo")]
    assert [i[0] for i in indicadores_por_vara(resultados)] == ["Vara A", "Vara C"]


def test_referencia_usa_so_varas_com_validos_suficientes(monkeypatch):
    monkeypatch.setattr(config, "MIN_PROCESSOS_VARA", 2)
    monkeypatch.setattr(config, "PERCENTIL_REFERENCIA", 75)
    resultados = (
        [res("Vara A", 10.0, "no_prazo")] * 2                                     # 0% fora
        + [res("Vara B", 10.0, "no_prazo"), res("Vara B", 60.0, "fora")]          # 50% fora
        + [res("Vara C", 60.0, "fora")] * 2                                       # 100% fora
        + [res("Vara D", 60.0, "fora")]            # só 1 válido: fora da referência
    )
    indicadores = indicadores_por_vara(resultados)
    # percentil 75 de [0, 50, 100] com interpolação linear = 75
    assert {i[4] for i in indicadores} == {75.0}


def test_sem_varas_elegiveis_referencia_none(monkeypatch):
    monkeypatch.setattr(config, "MIN_PROCESSOS_VARA", 10)
    (indicador,) = indicadores_por_vara([res("Vara A", 10.0, "no_prazo")])
    assert indicador[4] is None


def test_vara_nao_informada():
    (indicador,) = indicadores_por_vara([res(None, 10.0, "no_prazo")])
    assert indicador[0] == "(vara não informada)"


def test_por_desfecho_junta_codigos_antigos_e_novos():
    resultados = [
        res("Vara A", 10.0, "no_prazo", 15486),   # concedida (novo)
        res("Vara B", 60.0, "fora", 11423),       # concedida (antigo)
        res("Vara A", 20.0, "no_prazo", 15488),   # não concedida
        res("Vara A", None, "sem_dados", 15487),  # não entra: não é válido
        res("Vara A", None, "declinio", 941),     # não entra: 941 não é desfecho
    ]
    assert indicadores_por_desfecho(resultados) == [
        ("concedida", 2, 50.0, 35.0),
        ("concedida_em_parte", 0, None, None),
        ("nao_concedida", 1, 0.0, 20.0),
    ]


def test_por_desfecho_sempre_devolve_os_tres():
    assert [d[0] for d in indicadores_por_desfecho([])] == [
        "concedida", "concedida_em_parte", "nao_concedida"]


def test_percentil_igual_ao_excel():
    # Excel: =PERCENTIL.INC({10;20;30;40}; 0,75) = 32,5
    assert percentil([10, 20, 30, 40], 75) == 32.5
    assert percentil([7], 75) == 7
    assert percentil([], 75) is None


def test_medicoes_para_painel_sem_numero_e_so_validos():
    from nucleo.indicadores import medicoes_para_painel
    resultados = [
        ("0000001", "Vara B", 60.0, 15488, "fora", "TJSC", "2025-04-02"),
        ("0000002", "Vara A", 10.0, 11423, "no_prazo", "TJPR", "2025-03-10"),
        ("0000003", "Vara A", None, 941, "declinio", "TJPR", "2025-03-11"),
        ("0000004", "Vara A", None, None, "sem_dados", "TJPR", None),
    ]
    assert medicoes_para_painel(resultados) == [
        {"tribunal": "TJPR", "vara": "Vara A (TJPR)", "data": "2025-03-10", "horas": 10.0,
         "status": "no_prazo", "desfecho": "concedida"},
        {"tribunal": "TJSC", "vara": "Vara B (TJSC)", "data": "2025-04-02", "horas": 60.0,
         "status": "fora", "desfecho": "nao_concedida"},
    ]


def test_varas_com_mesmo_nome_em_tribunais_diferentes_ficam_separadas():
    resultados = [
        ("1", "1ª Vara Criminal", 10.0, 15486, "no_prazo", "TJPR", "2025-03-10"),
        ("2", "1ª Vara Criminal", 60.0, 15486, "fora", "TJSC", "2025-03-10"),
        ("3", "1ª Vara Criminal", 70.0, 15486, "fora", "TJSC", "2025-03-11"),
    ]
    assert [(i[0], i[1], i[2]) for i in indicadores_por_vara(resultados)] == [
        ("1ª Vara Criminal (TJPR)", 1, 0.0),
        ("1ª Vara Criminal (TJSC)", 2, 100.0),
    ]


def test_vara_sem_nome_leva_o_tribunal():
    from nucleo.indicadores import nome_da_vara
    assert nome_da_vara(("1", None, 10.0, 15486, "no_prazo", "TJPR", None)) == "(vara não informada, TJPR)"
    assert nome_da_vara(("1", None, 10.0, 15486, "no_prazo", None, None)) == "(vara não informada)"
