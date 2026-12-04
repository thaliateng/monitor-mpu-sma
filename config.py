"""Configurações do Monitor multiagente de prazos de MPU.

Tudo que pode mudar entre execuções fica aqui, e não espalhado no código.
A chave da API NÃO fica aqui: ela é lida do arquivo .env (que não vai para o GitHub).
"""
import os

from dotenv import load_dotenv

load_dotenv()

# --- API do DataJud ---------------------------------------------------------
DATAJUD_API_KEY = os.getenv("DATAJUD_API_KEY", "")
DATAJUD_URL = "https://api-publica.datajud.cnj.jus.br/api_publica_{tribunal}/_search"
TRIBUNAIS = ["tjpr"]          # para outro tribunal, basta acrescentar (um Coletor por tribunal)
TAMANHO_PAGINA = 20           # processos por chamada (era 100; páginas menores passam melhor pela API sobrecarregada)
PAUSA_ENTRE_CHAMADAS_S = 3    # respeita o limite da API
MAX_TENTATIVAS_429 = 6
TEMPO_LIMITE_API_S = 260      # quanto tempo esperar a resposta de cada chamada

# --- Recorte da coleta ------------------------------------------------------
CLASSES_MPU = [1268, 15309]   # MPU Lei Maria da Penha: Criminal e Cível
DATA_INICIO = "2025-01-01"    # processos ajuizados a partir desta data
MAX_PROCESSOS_POR_LOTE = 186  # teto por rodada (None = sem teto). Planejado: 2000. Em 04/12/2026 a API
                              # instável só permitiu juntar 186 processos de 2025; o painel usa esses
                              # (já salvos em saida/, sem chamar a API). Para continuar a coleta: aumentar.

# --- Modo contínuo ----------------------------------------------------------
MODO_CONTINUO = False         # True: o Coletor volta a consultar de tempos em tempos
INTERVALO_COLETA_S = 24 * 3600  # 1 dia (as remessas do DataJud são mensais/diárias)
# A data da última atualização já lida fica na memória do Coletor: a 1ª coleta de cada
# execução é sempre completa (o Comparador começa vazio), então não precisa de arquivo.

# --- Códigos da TPU ---------------------------------------------------------
COD_CONCLUSAO = 51            # só conta se o complemento tiver "decis" (conclusão para decisão)
COD_DECLINIO = 941            # incompetência: fica fora da conta das 48 h

# 1ª decisão sobre a medida -> desfecho. Aceita códigos antigos (até 11/2024) e novos.
DESFECHO_POR_CODIGO = {
    11423: "concedida",          15486: "concedida",
    11424: "concedida_em_parte", 15487: "concedida_em_parte",
    11425: "nao_concedida",      15488: "nao_concedida",
}
# Não contam como 1ª decisão: 339 (liminar), 12164 (outras decisões),
# 12444/12455/15086 (genéricos), 15489 (revogação), 15490 (prorrogação).

PRAZO_LEGAL_H = 48            # Lei 11.340/2006, art. 18

# --- Alerta -----------------------------------------------------------------
# "absoluto": alerta se % fora do prazo da vara > LIMITE_PCT_FORA
# "relativo": alerta se % fora da vara > percentil PERCENTIL_REFERENCIA das varas
MODO_ALERTA = "absoluto"
LIMITE_PCT_FORA = 30.0        # CNJ/Avon (2022): ~30% decididos após 48 h. A calibrar.
PERCENTIL_REFERENCIA = 75
MIN_PROCESSOS_VARA = 10       # vara com menos processos válidos não gera alerta

# --- Saídas -----------------------------------------------------------------
PASTA_SAIDA = "saida"
ARQUIVO_PAINEL = "docs/painel/dados.json"  # lido pelo dashboard público
# Coleta em andamento: as páginas já baixadas ficam aqui. Se a API cair no meio, a próxima
# execução continua de onde parou. O arquivo é apagado quando a coleta termina.
ARQUIVO_PROGRESSO = "saida/coleta_em_andamento_{tribunal}.json"
VALIDADE_PROGRESSO_H = 24     # progresso mais antigo que isso é descartado (recomeça do zero)
