"""Testes da regra do prazo com processos FICTÍCIOS (números e varas inventados).

Cada processo tem só os campos que a regra usa. Quando houver casos reais em
tests/dados/, eles entram como testes adicionais.
"""
from nucleo.prazo import avaliar_processo


def mov(codigo, data_hora, complemento=None):
    """Um movimento no formato do DataJud."""
    m = {"codigo": codigo, "dataHora": data_hora}
    if complemento:
        m["complementosTabelados"] = [{"nome": complemento}]
    return m


def processo(*movimentos):
    return {
        "numeroProcesso": "FICTICIO-0001",
        "tribunal": "TJPR",
        "orgaoJulgador": {"nome": "Vara Fictícia A"},
        "movimentos": list(movimentos),
    }


CONCLUSAO = "para decisão"


def test_decidido_no_prazo():
    p = processo(
        mov(51, "2025-03-10T09:00:00Z", CONCLUSAO),
        mov(15486, "2025-03-11T05:00:00Z"),
    )
    assert avaliar_processo(p) == ("FICTICIO-0001", "Vara Fictícia A", 20.0, 15486, "no_prazo",
                                  "TJPR", "2025-03-10")


def test_conta_do_primeiro_51_mesmo_com_ida_ao_mp():
    # Exemplo da conversa: concluso, vai ao MP, volta concluso, decide. Conta do 1º 51: 97 h.
    p = processo(
        mov(51, "2025-03-10T09:00:00Z", CONCLUSAO),
        mov(51, "2025-03-13T14:00:00Z", CONCLUSAO),
        mov(15486, "2025-03-14T10:00:00Z"),
    )
    _, _, horas, _, status, *_ = avaliar_processo(p)
    assert horas == 97.0
    assert status == "fora"


def test_exatamente_48h_esta_no_prazo():
    p = processo(
        mov(51, "2025-03-10T09:00:00Z", CONCLUSAO),
        mov(15488, "2025-03-12T09:00:00Z"),
    )
    assert avaliar_processo(p)[2:5] == (48.0, 15488, "no_prazo")


def test_um_minuto_depois_de_48h_esta_fora():
    p = processo(
        mov(51, "2025-03-10T09:00:00Z", CONCLUSAO),
        mov(15487, "2025-03-12T09:01:00Z"),
    )
    assert avaliar_processo(p)[4] == "fora"


def test_codigo_antigo_de_decisao_tambem_vale():
    p = processo(
        mov(51, "2025-01-05T08:00:00Z", CONCLUSAO),
        mov(11425, "2025-01-05T18:00:00Z"),
    )
    assert avaliar_processo(p)[2:5] == (10.0, 11425, "no_prazo")


def test_declinio_antes_da_decisao():
    p = processo(
        mov(51, "2025-03-10T09:00:00Z", CONCLUSAO),
        mov(941, "2025-03-10T15:00:00Z"),
        mov(15486, "2025-03-20T10:00:00Z"),  # decisão já na outra vara
    )
    assert avaliar_processo(p)[2:5] == (None, 941, "declinio")


def test_declinio_sem_decisao():
    p = processo(
        mov(51, "2025-03-10T09:00:00Z", CONCLUSAO),
        mov(941, "2025-03-10T15:00:00Z"),
    )
    assert avaliar_processo(p)[4] == "declinio"


def test_declinio_depois_da_decisao_conta_normalmente():
    p = processo(
        mov(51, "2025-03-10T09:00:00Z", CONCLUSAO),
        mov(15486, "2025-03-10T19:00:00Z"),
        mov(941, "2025-03-11T10:00:00Z"),
    )
    assert avaliar_processo(p)[2:5] == (10.0, 15486, "no_prazo")


def test_sem_decisao_e_sem_dados():
    p = processo(mov(51, "2025-03-10T09:00:00Z", CONCLUSAO))
    assert avaliar_processo(p)[2:5] == (None, None, "sem_dados")


def test_decisao_sem_51_e_sem_dados():
    p = processo(mov(15486, "2025-03-10T19:00:00Z"))
    assert avaliar_processo(p)[2:5] == (None, 15486, "sem_dados")


def test_51_registrado_depois_da_decisao_e_sem_dados():
    p = processo(
        mov(15486, "2025-03-10T19:00:00Z"),
        mov(51, "2025-03-11T09:00:00Z", CONCLUSAO),
    )
    assert avaliar_processo(p)[4] == "sem_dados"


def test_51_para_despacho_nao_conta():
    p = processo(
        mov(51, "2025-03-10T09:00:00Z", "para despacho"),
        mov(15486, "2025-03-10T19:00:00Z"),
    )
    assert avaliar_processo(p)[4] == "sem_dados"


def test_decisoes_que_nao_sao_a_primeira_sobre_a_medida_sao_ignoradas():
    # 339 (liminar) e 12164 (outras decisões) não encerram a contagem.
    p = processo(
        mov(51, "2025-03-10T09:00:00Z", CONCLUSAO),
        mov(339, "2025-03-10T12:00:00Z"),
        mov(12164, "2025-03-11T12:00:00Z"),
        mov(15486, "2025-03-13T09:00:00Z"),
    )
    assert avaliar_processo(p)[2:5] == (72.0, 15486, "fora")


def test_movimentos_fora_de_ordem_sao_ordenados():
    p = processo(
        mov(15486, "2025-03-11T05:00:00Z"),
        mov(51, "2025-03-10T09:00:00Z", CONCLUSAO),
    )
    assert avaliar_processo(p)[2:5] == (20.0, 15486, "no_prazo")


def test_formato_compacto_e_acento_quebrado():
    # Data no formato YYYYMMDDhhmmss e complemento com codificação quebrada ("decisÃ£o").
    p = processo(
        mov(51, "20250310090000", "para decisÃ£o"),
        mov(15486, "20250310210000"),
    )
    assert avaliar_processo(p)[2:5] == (12.0, 15486, "no_prazo")


def test_tribunal_e_data_da_conclusao():
    """Os 2 campos novos: sigla do tribunal e o dia em que as 48 h começaram a contar."""
    p = processo(
        mov(51, "2025-03-10T09:00:00Z", CONCLUSAO),
        mov(51, "2025-03-13T14:00:00Z", CONCLUSAO),
        mov(15486, "2025-03-14T10:00:00Z"),
    )
    assert avaliar_processo(p)[5:] == ("TJPR", "2025-03-10")


def test_sem_conclusao_nao_tem_data():
    p = processo(mov(15486, "2025-03-14T10:00:00Z"))
    assert avaliar_processo(p)[4:] == ("sem_dados", "TJPR", None)
