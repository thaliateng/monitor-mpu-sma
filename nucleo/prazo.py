"""Regra do prazo (sem MASPY). Etapa E2.

Do 1º movimento 51 com complemento "para decisão" até a 1ª decisão sobre a
medida depois dele. Resultado: horas e status
  no_prazo (<= 48 h) | fora (> 48 h) | declinio (941) | sem_dados.

Regras combinadas com o grupo:
1. Início: o 1º movimento 51 cujo complemento contém "decis" (conclusão para decisão).
   Segue o art. 18 da Lei 11.340/2006: o prazo corre desde que o pedido chega ao juiz,
   e não "zera" se o processo vai e volta (por exemplo, para ouvir o MP).
2. Fim: a 1ª decisão sobre a medida (códigos de config.DESFECHO_POR_CODIGO).
3. 941 (declínio de competência) ANTES da decisão, ou sem decisão nenhuma -> "declinio".
   941 DEPOIS da decisão é ignorado: a vara decidiu, então as horas contam.
4. Sem decisão, ou sem 51 "para decisão" antes da decisão -> "sem_dados"
   (não dá para medir; não quer dizer que não houve decisão).
5. Até 48 h (inclusive) -> "no_prazo"; acima -> "fora".
"""
import config
from datajud.datas import complementos, ler_data

STATUS_NO_PRAZO = "no_prazo"
STATUS_FORA = "fora"
STATUS_DECLINIO = "declinio"
STATUS_SEM_DADOS = "sem_dados"


def movimentos_em_ordem(processo):
    """Lista de (data, movimento) em ordem cronológica.

    A API não garante a ordem dos movimentos, por isso ordenamos pela data.
    Movimentos sem data legível são descartados (não há como posicioná-los no tempo).
    """
    lista = []
    for mov in processo.get("movimentos") or []:
        quando = ler_data(mov.get("dataHora"))
        if quando is not None:
            lista.append((quando, mov))
    lista.sort(key=lambda par: par[0])
    return lista


def e_conclusao_para_decisao(mov):
    """True se for movimento 51 com complemento contendo "decis" (ex.: "para decisão")."""
    return mov.get("codigo") == config.COD_CONCLUSAO and any(
        "decis" in c.lower() for c in complementos(mov)
    )


def e_decisao_sobre_medida(mov):
    """True se o código for de 1ª decisão sobre a medida (concedida, em parte ou não)."""
    return mov.get("codigo") in config.DESFECHO_POR_CODIGO


def avaliar_processo(processo):
    """Mede o prazo de decisão de UM processo.

    Devolve a tupla (numero_processo, vara, horas, codigo, status, tribunal, data_conclusao):
    - numero_processo: o número do processo no DataJud;
    - vara: nome do órgão julgador;
    - horas: horas entre a conclusão para decisão e a decisão (None se não deu para medir);
    - codigo: código TPU da decisão (941 no caso de declínio; None se não houve decisão);
    - status: "no_prazo", "fora", "declinio" ou "sem_dados";
    - tribunal: sigla do tribunal, em maiúsculas (ex.: "TJPR");
    - data_conclusao: dia ("AAAA-MM-DD") da conclusão para decisão em que as 48 h começaram
      a contar (None se não houver). É a data que o painel usa no filtro de período.
    """
    numero = processo.get("numeroProcesso")
    vara = (processo.get("orgaoJulgador") or {}).get("nome")
    tribunal = (processo.get("tribunal") or "").upper() or None
    movimentos = movimentos_em_ordem(processo)

    # Fim da contagem: a 1ª decisão sobre a medida.
    decisao = next(((d, m) for d, m in movimentos if e_decisao_sobre_medida(m)), None)
    data_decisao = decisao[0] if decisao else None
    codigo = decisao[1]["codigo"] if decisao else None

    # Início da contagem: o 1º 51 "para decisão" (até o momento da decisão, se houver).
    inicio = next(
        (d for d, m in movimentos
         if e_conclusao_para_decisao(m) and (data_decisao is None or d <= data_decisao)),
        None,
    )
    data_conclusao = inicio.date().isoformat() if inicio else None

    def resultado(horas, codigo_final, status):
        return (numero, vara, horas, codigo_final, status, tribunal, data_conclusao)

    # Declínio antes da decisão (ou declínio sem decisão): fica fora da conta.
    declinou = any(
        m.get("codigo") == config.COD_DECLINIO and (data_decisao is None or d < data_decisao)
        for d, m in movimentos
    )
    if declinou:
        return resultado(None, config.COD_DECLINIO, STATUS_DECLINIO)

    if decisao is None or inicio is None:
        return resultado(None, codigo, STATUS_SEM_DADOS)

    horas = (data_decisao - inicio).total_seconds() / 3600
    status = STATUS_NO_PRAZO if horas <= config.PRAZO_LEGAL_H else STATUS_FORA
    return resultado(round(horas, 2), codigo, status)
