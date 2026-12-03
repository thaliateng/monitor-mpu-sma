"""Agente Coletor (BDI). Etapa E6.

Crenças:   tribunal; fonte dos dados ("api" ou "simulacao"); data da última
           atualização já coletada (usada no modo contínuo)
Objetivo:  Goal("coletar")
Planos:    @pl(gain, Goal("coletar")) -> baixa o lote (coletar_lote) e envia processo a processo;
           no modo contínuo, espera INTERVALO_COLETA_S e coleta de novo
Envia:     tell Belief("processo", dict)         -> AgentePrazo
           tell Belief("fim_lote", n_processos)  -> AgentePrazo
Um Coletor por tribunal: Coletor("tjpr"), Coletor("tjsc")...

Três cuidados:
- o lote é baixado INTEIRO antes de enviar o 1º processo. Se a API falhar no meio,
  nada é enviado: o sistema não publica um painel com metade dos dados;
- se a 1ª coleta falhar, não há nada válido para publicar: o Coletor encerra o sistema
  e o painel anterior fica como estava. No modo contínuo, se uma coleta posterior falhar,
  o Coletor avisa, manda fim_lote 0 ("nada novo") e tenta de novo no próximo intervalo;
- a 1ª coleta de cada execução é sempre completa. Só as seguintes (modo contínuo) pedem
  apenas os processos atualizados depois da última coleta.
"""
from maspy import Admin, Agent, Belief, Goal, gain, pl, tell

import config
from datajud.cliente import paginar
from datajud.datas import ler_data
from datajud.simulado import lote_ficticio


def coletar_lote(tribunal, fonte="api", desde=None):
    """Baixa um lote de processos de MPU. Não usa MASPY (dá para testar sozinha).

    fonte: "api" (DataJud) ou "simulacao" (processos fictícios, sem chamar a API).
    desde: se informado, só processos atualizados depois dessa data (modo contínuo).
    Devolve (processos, ultima_atualizacao): a maior dataHoraUltimaAtualizacao do lote,
    como veio da API (ou o próprio 'desde', se nenhum processo trouxer o campo).
    Se a API falhar, o erro sobe para quem chamou.
    """
    if fonte == "simulacao":
        processos = lote_ficticio(tribunal)
    elif fonte == "api":
        processos = list(paginar(tribunal, desde))
    else:
        raise ValueError(f"fonte desconhecida: {fonte!r} (use 'api' ou 'simulacao')")
    return processos, mais_recente(processos, desde)


def mais_recente(processos, desde=None):
    """A maior dataHoraUltimaAtualizacao entre os processos (texto original da API)."""
    ultima = desde
    for p in processos:
        texto = p.get("dataHoraUltimaAtualizacao")
        data = ler_data(texto)
        if data is not None and (ler_data(ultima) is None or data > ler_data(ultima)):
            ultima = texto
    return ultima


class Coletor(Agent):
    def __init__(self, tribunal, fonte="api", **kwargs):
        super().__init__(f"Coletor_{tribunal}", goals=Goal("coletar"), **kwargs)
        self.tribunal = tribunal
        self.fonte = fonte
        self.desde = None     # última atualização já coletada (modo contínuo)
        self.falhou = False   # True se a 1ª coleta falhou (main.py usa para avisar)

    @pl(gain, Goal("coletar"))
    def coletar(self, src):
        primeira = True
        while True:
            enviados = self.rodada(desde=None if primeira else self.desde, primeira=primeira)
            if enviados is None:  # 1ª coleta falhou: encerra sem publicar
                self.falhou = True
                Admin().stop_system()
                return
            primeira = False
            if not config.MODO_CONTINUO:
                self.stop_cycle()
                return
            self.print(f"próxima coleta em {config.INTERVALO_COLETA_S} s")
            self.wait(config.INTERVALO_COLETA_S)

    def rodada(self, desde, primeira):
        """Uma coleta: baixa o lote e envia ao AgentePrazo. Devolve quantos enviou
        (ou None se a 1ª coleta falhou)."""
        origem = "dados FICTÍCIOS" if self.fonte == "simulacao" else "API do DataJud"
        self.print(f"coletando {self.tribunal.upper()} ({origem})"
                   + (f", atualizados depois de {desde}" if desde else ""))
        try:
            processos, ultima = coletar_lote(self.tribunal, self.fonte, desde)
        except Exception as erro:  # noqa: BLE001 - qualquer falha da API vira aviso
            self.print(f"ERRO na coleta do {self.tribunal.upper()}: "
                       f"{type(erro).__name__}: {str(erro)[:200]}")
            if primeira:
                self.print("Nada foi publicado; o painel anterior continua como estava.")
                return None
            self.print("Tento de novo no próximo intervalo.")
            processos, ultima = [], desde

        teto = config.MAX_PROCESSOS_POR_LOTE
        if self.fonte == "api" and teto is not None and len(processos) >= teto:
            self.print(f"ATENÇÃO: chegou ao teto de {teto} processos (MAX_PROCESSOS_POR_LOTE); "
                       "o lote pode estar incompleto.")
        for processo in processos:
            self.send("AgentePrazo", tell, Belief("processo", processo))
        self.send("AgentePrazo", tell, Belief("fim_lote", len(processos)))
        self.desde = ultima
        self.print(f"enviados {len(processos)} processos do {self.tribunal.upper()}")
        return len(processos)
