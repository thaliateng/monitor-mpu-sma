"""Roda o sistema multiagente inteiro com processos FICTÍCIOS, sem chamar a API.

Uso:  python exemplos/simular_lote.py

É o mesmo que  python main.py --simulacao,  mas sempre com UM tribunal, para o
resultado bater com o esperado (descrito em datajud/simulado.py):
- Vara Fictícia A: 8,3% fora do prazo -> sem alerta
- Vara Fictícia B: 50% fora do prazo  -> ALERTA
- Vara Fictícia C: 100% fora, mas menos de 10 processos válidos -> sem alerta

O Gestor grava em saida/simulacao/ (fora do GitHub), NUNCA em docs/painel/:
dados fictícios não podem aparecer no painel público.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from main import rodar  # noqa: E402

if __name__ == "__main__":
    rodar(simulacao=True, tribunais=["tjpr"])
