"""Ponto de entrada: cria os agentes e inicia o sistema.

Uso:  python main.py               coleta na API do DataJud e atualiza o painel público
      python main.py --simulacao   usa processos FICTÍCIOS (sem chamar a API) e grava
                                   em saida/simulacao/, nunca no painel público
"""
import sys
from pathlib import Path

from maspy import Admin

import config
from agentes.alerta import Alerta
from agentes.coletor import Coletor
from agentes.comparador import Comparador
from agentes.gestor import Gestor
from agentes.prazo import AgentePrazo

RAIZ = Path(__file__).resolve().parent
PASTA_SIMULACAO = RAIZ / config.PASTA_SAIDA / "simulacao"


def rodar(simulacao=False, tribunais=None, pasta_simulacao=PASTA_SIMULACAO):
    """Cria os agentes, roda o sistema até o fim e devolve True se a coleta deu certo.

    tribunais: lista de siglas (padrão: config.TRIBUNAIS); um Coletor por tribunal.
    pasta_simulacao: onde a simulação grava o painel e os alertas.
    """
    tribunais = tribunais or config.TRIBUNAIS
    if not simulacao and not config.DATAJUD_API_KEY:
        raise SystemExit("Falta a chave da API: copie .env.exemplo para .env e preencha.")

    fonte = "simulacao" if simulacao else "api"
    coletores = [Coletor(tribunal, fonte=fonte) for tribunal in tribunais]
    AgentePrazo(n_coletores=len(coletores))
    Comparador()
    Alerta()
    if simulacao:
        # dados fictícios NUNCA vão para docs/painel/ (o painel público)
        pasta = Path(pasta_simulacao)
        Gestor(arquivo_painel=pasta / "dados.json", arquivo_alertas=pasta / "alertas.csv",
               simulacao=True)
    else:
        Gestor()
    Admin().start_system()
    return not any(c.falhou for c in coletores)


def main():
    ok = rodar(simulacao="--simulacao" in sys.argv)
    if not ok:
        raise SystemExit("A coleta falhou; nada foi publicado. Veja o erro acima.")


if __name__ == "__main__":
    main()
