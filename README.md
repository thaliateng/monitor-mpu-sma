# Monitor multiagente de prazos de medidas protetivas de urgência

Projeto Final da disciplina Sistemas Multiagentes desenvolvido por Desiree Santiago, Filipe Leitzke e Thalia Teng (PPGCA/UTFPR, Profª Celia Ghedini Ralha).

Sistema multiagente em [MASPY](https://github.com/laca-is/MASPY) que mede, com metadados públicos
do [DataJud](https://datajud-wiki.cnj.jus.br/api-publica/acesso) (CNJ), o tempo entre a conclusão
para decisão e a 1ª decisão sobre a medida protetiva, compara com o prazo legal de 48 h
(Lei 11.340/2006, art. 18) e alerta por vara. Não usa dados pessoais.

## Situação atual

**A API pública do DataJud está indisponível desde 01/12/2026.** Toda consulta devolve o erro
429 com a mensagem `es_rejected_execution_exception`, que indica sobrecarga no servidor do CNJ.
O erro se repetiu em mais de um tribunal (TJPR e TJAC), inclusive na consulta mais leve possível
(1 processo, sem filtro). A chave pública foi conferida e não é a causa.

Por isso o sistema roda, por enquanto, com **dados simulados** (`python main.py --simulacao`).
O caminho da API está pronto e testado com respostas no formato do DataJud. Quando a API
voltar, basta seguir os passos de [Quando a API voltar](#quando-a-api-voltar), sem mudar o código.

| Parte | Situação |
|---|---|
| Cliente da API (consulta e paginação) | pronto e testado |
| Regra do prazo de 48 h | pronta e testada |
| Indicadores por vara e por desfecho da decisão | prontos e testados |
| Agentes Coletor, Prazo, Comparador, Alerta e Gestor | prontos e testados |
| Painel público (`docs/painel/`) | em finalização |
| Validação com dados reais | aguardando a API |

## Agentes

| Agente | Tipo | Recebe | Envia |
|---|---|---|---|
| Coletor (um por tribunal) | BDI | objetivo `coletar` | `processo`, `fim_lote` → Prazo |
| Agente de Prazo | BDI | `processo`, `fim_lote` | `resultado_prazo` (tell), `consolidar` (achieve) → Comparador |
| Comparador | BDI | `resultado_prazo`, `consolidar` | `indicador` → Alerta e Gestor; `indicador_desfecho` → Gestor; `fim_indicadores` → Alerta e Gestor |
| Alerta | reativo | `indicador`, `fim_indicadores` | `alerta`, `fim_alertas` → Gestor |
| Gestor | reativo | `indicador`, `indicador_desfecho`, `alerta`, `fim_indicadores`, `fim_alertas` | atualiza o painel e o histórico de alertas |

Com mais de um tribunal, o Agente de Prazo espera o `fim_lote` de todos os Coletores antes de
pedir a consolidação ao Comparador.

## Como o prazo é medido

- **Início:** o 1º movimento 51 (conclusão) com complemento "para decisão".
- **Fim:** a 1ª decisão do processo sobre a medida (concedida, concedida em parte ou não
  concedida; códigos 11423/11424/11425, antigos, e 15486/15487/15488, novos).
- **No prazo:** até 48 h, inclusive. **Fora do prazo:** acima de 48 h.
- **Declínio de competência** (movimento 941) antes da decisão: o processo fica fora da conta.
- **Sem dados:** sem decisão, ou sem conclusão "para decisão" antes dela. Significa "não dá para
  medir", e não "não houve decisão". Esses processos ficam fora da conta e são informados.
- **Alerta:** a vara com mais de 30% dos processos fora do prazo, desde que tenha pelo menos
  10 processos medidos. O limite e o modo do alerta estão em `config.py`.

## Instalação (Python 3.12)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     Mac/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.exemplo .env    # Windows: copy .env.exemplo .env
```

O `.env.exemplo` já traz a chave pública divulgada pelo CNJ na
[wiki do DataJud](https://datajud-wiki.cnj.jus.br/api-publica/acesso). Se o CNJ trocar a chave,
atualize o `.env`. O `.env` **nunca** vai para o GitHub.

## Uso

```bash
python main.py --simulacao           # sistema completo com dados FICTÍCIOS (não precisa da API)
python exemplos/verificar_api.py     # 1 chamada à API para ver se ela está respondendo
python main.py                       # sistema completo com a API do DataJud
python -m pytest                     # roda os testes automáticos
python exemplos/hello_maspy.py       # testa a instalação do MASPY
```

Com `--simulacao`, o resultado vai para `saida/simulacao/` e **nunca** para o painel público:
dados fictícios não podem aparecer como se fossem reais. Sem `--simulacao`, o Gestor grava
`docs/painel/dados.json` (lido pelo painel) e acrescenta os alertas em `saida/alertas.csv`.

Se a coleta na API falhar, o sistema avisa o erro e termina sem publicar nada: o painel anterior
continua como estava.

## Quando a API voltar

1. `python exemplos/verificar_api.py`: confirma que a API voltou e se os campos usados vêm preenchidos.
2. `python exemplos/salvar_amostra.py --so-contagem`: conta os processos de MPU no TJPR, TJSC e
   TJRS, para escolher o 2º tribunal.
3. `python exemplos/salvar_amostra.py`: grava 10 processos reais variados em `tests/dados/`.
4. `python main.py`: faz a rodada real e atualiza o painel público.

Para incluir outro tribunal, acrescente a sigla em `TRIBUNAIS` no `config.py`: o sistema cria um
Coletor para cada tribunal.

## Limitações

- **API indisponível:** desde 01/12/2026 (ver [Situação atual](#situação-atual)). Os números
  apresentados até a API voltar são de simulação.
- **Pontos ainda não conferidos com dados reais:** o filtro de data de ajuizamento, a paginação
  quando dois processos têm o mesmo horário de registro, e se os processos de MPU aparecem na API
  pública ou estão em segredo de justiça.
- **Registros incompletos:** a medição depende de os tribunais registrarem os movimentos. Quando
  falta a conclusão "para decisão", o processo vira "sem dados".
- **Demora com motivo:** o sistema mede o tempo, não o motivo. Uma demora pode ter justificativa
  legítima que os metadados públicos não mostram.
- **Modo contínuo** (coletar de novo a cada 24 h, `MODO_CONTINUO` no `config.py`): implementado,
  mas desligado e ainda não testado numa execução longa.

## Estrutura

- `main.py`: cria os agentes e inicia o sistema (`--simulacao` para dados fictícios)
- `config.py`: tribunais, classes, códigos da TPU, limite do alerta, modo contínuo
- `datajud/`: acesso à API (`cliente.py`), leitura de datas e a fonte simulada (`simulado.py`)
- `nucleo/`: regras de cálculo, sem MASPY (prazo e indicadores)
- `agentes/`: os 5 agentes MASPY
- `exemplos/`: verificação da API, amostra de processos reais e simulação
- `tests/`: testes automáticos; `tests/dados/` recebe processos reais de exemplo em JSON
- `docs/painel/`: o painel público
- `saida/`: resultados de cada execução (não vai para o GitHub)
