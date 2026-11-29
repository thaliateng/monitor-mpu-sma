# Monitor multiagente de prazos de medidas protetivas de urgência

Projeto Final da disciplina Sistemas Multiagentes desenvolvido por Desiree Santiago, Filipe Leitzke e Thalia Teng (PPGCA/UTFPR, Profª Celia Ghedini Ralha).

Sistema multiagente em [MASPY](https://github.com/laca-is/MASPY) que mede, com metadados públicos
do [DataJud](https://datajud-wiki.cnj.jus.br/api-publica/acesso) (CNJ), o tempo entre a conclusão
para decisão e a 1ª decisão sobre a medida protetiva, compara com o prazo legal de 48 h
(Lei 11.340/2006, art. 18) e alerta por vara. Não usa dados pessoais.

## Agentes

| Agente | Tipo | Recebe | Envia |
|---|---|---|---|
| Coletor (um por tribunal) | BDI | objetivo `coletar` | `processo`, `fim_lote` → Prazo |
| Agente de Prazo | BDI | `processo`, `fim_lote` | `resultado_prazo` (tell), `consolidar` (achieve) → Comparador |
| Comparador | BDI | `resultado_prazo`, `consolidar` | `indicador` → Alerta e Gestor |
| Alerta | reativo | `indicador` | `alerta` → Gestor |
| Gestor | reativo | `indicador`, `alerta` | atualiza o painel público |

## Instalação (Python 3.12)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.exemplo .env    # Windows: copy .env.exemplo .env
```

Abra o `.env` e cole a chave pública do DataJud. O `.env` **nunca** vai para o GitHub.

## Uso

```bash
python exemplos/hello_maspy.py   # testa a instalação do MASPY
python -m pytest                 # roda os testes
python main.py                   # roda o sistema
```

## Estrutura

- `config.py`: tribunal, classes, códigos da TPU, limite do alerta
- `datajud/`: acesso à API (cliente) e leitura de datas
- `nucleo/`: regras de cálculo, sem MASPY (prazo e indicadores)
- `agentes/`: os 5 agentes MASPY
- `tests/`: testes automáticos; `tests/dados/` tem processos de exemplo em JSON
- `docs/`: diagramas e o painel público (`docs/painel/`)
- `saida/`: resultados de cada execução (não vai para o GitHub)
