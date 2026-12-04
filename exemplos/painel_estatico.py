"""Gera uma versão autossuficiente do painel, com os dados embutidos no próprio HTML.

Uso:  python exemplos/painel_estatico.py                       (dados da simulação)
      python exemplos/painel_estatico.py caminho/dados.json    (outro arquivo de dados)

Resultado: saida/painel_simulado.html, um arquivo único que abre com dois cliques,
sem servidor (útil para mandar à equipe e validar o layout).
"""
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PAINEL = RAIZ / "docs" / "painel" / "index.html"
DADOS_PADRAO = RAIZ / "saida" / "simulacao" / "dados.json"
SAIDA = RAIZ / "saida" / "painel_simulado.html"
MARCA = '<script>\n"use strict";'  # início do script principal do painel


def main():
    arquivo_dados = Path(sys.argv[1]) if len(sys.argv) > 1 else DADOS_PADRAO
    if not arquivo_dados.exists():
        raise SystemExit(f"Não achei {arquivo_dados}. Rode antes: python exemplos/simular_lote.py")
    dados = json.loads(arquivo_dados.read_text(encoding="utf-8"))
    if not dados.get("simulacao"):
        print("ATENÇÃO: estes dados NÃO são de simulação. Confira antes de compartilhar.")

    html = PAINEL.read_text(encoding="utf-8")
    if MARCA not in html:
        raise SystemExit("Não achei o script principal no painel (o index.html mudou?).")
    # "</" vira "<\/" para o texto dos dados nunca fechar a tag <script> antes da hora
    embutido = json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace(MARCA, f"<script>window.DADOS_EMBUTIDOS = {embutido};</script>\n{MARCA}", 1)

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(html, encoding="utf-8")
    print(f"Painel autossuficiente gravado em {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
