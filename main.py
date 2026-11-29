"""Ponto de entrada: cria os agentes e inicia o sistema.

Uso:  python main.py
"""
from maspy import Admin

import config
from agentes.alerta import Alerta
from agentes.coletor import Coletor
from agentes.comparador import Comparador
from agentes.gestor import Gestor
from agentes.prazo import AgentePrazo


def main():
    if not config.DATAJUD_API_KEY:
        raise SystemExit("Falta a chave da API: copie .env.exemplo para .env e preencha.")
    # TODO (E6): passar o tribunal e o objetivo inicial para cada Coletor
    for _tribunal in config.TRIBUNAIS:
        Coletor()
    AgentePrazo()
    Comparador()
    Alerta()
    Gestor()
    Admin().start_system()


if __name__ == "__main__":
    main()
