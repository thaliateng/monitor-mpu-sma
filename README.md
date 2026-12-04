# Monitor multiagente de prazos de medidas protetivas de urgência

Projeto Final da disciplina Sistemas Multiagentes desenvolvido por Desiree Santiago, Filipe Leitzke e Thalia Teng (PPGCA/UTFPR, Profª Celia Ghedini Ralha).

Sistema multiagente em [MASPY](https://github.com/laca-is/MASPY) que mede, com metadados públicos
do [DataJud](https://datajud-wiki.cnj.jus.br/api-publica/acesso) (CNJ), o tempo entre a conclusão
para decisão e a 1ª decisão sobre a medida protetiva, compara com o prazo legal de 48 h
(Lei 11.340/2006, art. 18) e alerta por vara. Não usa dados pessoais.

## Situação atual

**A API pública do DataJud está instável.** De 01/12 a 03/12/2026 toda consulta devolveu o erro
429 com a mensagem `es_rejected_execution_exception`, que indica sobrecarga no servidor do CNJ,
em mais de um tribunal (TJPR e TJAC) e mesmo na consulta mais leve possível. A chave pública
foi conferida e não é a causa. Desde a noite de 03/12/2026 a API voltou a responder às vezes:
parte das chamadas funciona (em 40 a 50 s), parte ainda devolve 429 ou 504 (tempo esgotado).

Nas janelas em que a API respondeu, foi possível contar os processos, investigar as classes
usadas pelos tribunais e gravar processos reais de exemplo em `tests/dados/`. A rodada completa
com dados reais (`python main.py`) depende de a API responder por tempo suficiente. Enquanto isso,
o sistema roda com **dados simulados** (`python main.py --simulacao`).

| Parte | Situação |
|---|---|
| Cliente da API (consulta e paginação) | pronto e testado; conferido com a API real |
| Regra do prazo de 48 h | pronta e testada |
| Indicadores por vara e por desfecho da decisão | prontos e testados |
| Agentes Coletor, Prazo, Comparador, Alerta e Gestor | prontos e testados |
| Painel público (`docs/painel/`) | em finalização |
| Amostra de processos reais (`tests/dados/`) | 5 processos do TJPR ajuizados em 2025 |
| Rodada completa com dados reais | aguardando a API ficar estável |

## Tribunal escolhido: TJPR

O sistema monitora o **Tribunal de Justiça do Paraná (TJPR)**. O TJSC e o TJRS foram avaliados
como 2º tribunal e descartados, porque quase não aparecem processos de MPU na API pública
(contagens de 03/12/2026, classe 1268):

| Tribunal | Processos na classe 1268 |
|---|---|
| TJPR | 42.487 |
| TJRS | 621 |
| TJSC | 208 |

Esses números estão inflados por processos ajuizados antes de 2025 (ver
[Limitações](#limitações)), mas a diferença de escala entre os tribunais é clara.

Para entender a diferença, `exemplos/investigar_classes.py` procura os processos que têm um
movimento de **decisão sobre MPU** e conta em quais classes eles estão:

- **TJPR:** 36.494 processos, **90% deles na classe 1268**, a que o sistema usa. O restante está
  em Ação Penal, Inquérito Policial e outras classes, e parte nem é Lei Maria da Penha (por
  exemplo, MPU do Estatuto do Idoso).
- **TJSC:** cerca de 750 processos, só **um terço na classe 1268**. O resto está em Inquérito
  Policial, Petição Criminal, Ação Penal e outras classes.

Mesmo somando todas as classes, o TJSC tem uma fração dos processos do TJPR. A explicação mais
provável é que a maior parte das MPUs do TJSC tramita em segredo de justiça e não é enviada à
API pública. Por isso, comparar os dois tribunais mostraria mais a diferença de transparência
entre eles do que a diferença nos prazos.

O sistema continua preparado para vários tribunais: basta acrescentar a sigla em `TRIBUNAIS`
no `config.py`.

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
python exemplos/investigar_classes.py tjpr   # em quais classes o tribunal registra as MPUs
python main.py                       # sistema completo com a API do DataJud
python -m pytest                     # roda os testes automáticos
python exemplos/hello_maspy.py       # testa a instalação do MASPY
```

Com `--simulacao`, o resultado vai para `saida/simulacao/` e **nunca** para o painel público:
dados fictícios não podem aparecer como se fossem reais. Sem `--simulacao`, o Gestor grava
`docs/painel/dados.json` (lido pelo painel) e acrescenta os alertas em `saida/alertas.csv`.

Se a coleta na API falhar, o sistema avisa o erro e termina sem publicar nada: o painel anterior
continua como estava.

## Quando a API estiver estável

1. `python exemplos/verificar_api.py`: confirma que a API está respondendo e se os campos usados
   vêm preenchidos.
2. `python exemplos/salvar_amostra.py`: grava até 10 processos reais variados em `tests/dados/`
   (feito em 03/12/2026; repetir só para ampliar a amostra).
3. `python main.py`: faz a rodada real e atualiza o painel público.

Para incluir outro tribunal, acrescente a sigla em `TRIBUNAIS` no `config.py`: o sistema cria um
Coletor para cada tribunal.

## Limitações

- **API instável:** indisponível de 01/12 a 03/12/2026 e, desde então, respondendo só parte
  das chamadas (ver [Situação atual](#situação-atual)). Os indicadores apresentados até a
  rodada real são de simulação.
- **Filtro de data da API:** no TJPR a data de ajuizamento vem num formato só de números
  (`20170801165524`), e o filtro "ajuizados desde 2025" da API deixa passar processos antigos:
  na amostra de 03/12/2026, 5 de 10 processos eram de 2017 a 2024. Por isso o sistema confere a
  data de cada processo depois de baixar e descarta os anteriores a `DATA_INICIO`. O painel fica
  correto, mas as **contagens feitas direto na API** (como as da seção
  [Tribunal escolhido](#tribunal-escolhido-tjpr)) incluem processos antigos.
- **MPUs fora da classe 1268:** cerca de 10% das decisões de MPU do TJPR estão em outras classes
  (Ação Penal, Inquérito Policial etc.) e ficam fora do monitoramento.
- **Segredo de justiça:** processos que o tribunal não envia à API pública não aparecem para o
  sistema, qualquer que seja a classe.
- **Ainda não conferido com dados reais:** a paginação quando dois processos têm o mesmo horário
  de registro.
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
- `exemplos/`: verificação da API, investigação das classes, amostra de processos reais e simulação
- `tests/`: testes automáticos; `tests/dados/` guarda processos reais de exemplo em JSON
- `docs/painel/`: o painel público
- `saida/`: resultados de cada execução (não vai para o GitHub)
