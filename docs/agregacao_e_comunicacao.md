# Agregação por vara e performativas do MASPY

Respostas conferidas no código, para a RQ2 e a seção de comunicação.

## 1. O Comparador agrupa por vara (orgaoJulgador)?

Sim. O caminho é este:

- O Agente Prazo lê o campo `orgaoJulgador.nome` de cada processo
  ([nucleo/prazo.py](../nucleo/prazo.py), linha 68) e põe o nome da vara no
  resultado que manda ao Comparador.
- O Comparador junta esses resultados por vara
  ([nucleo/indicadores.py](../nucleo/indicadores.py), linhas 45–59). A vara é
  identificada pelo par **tribunal + nome**: o nome usado é, por exemplo,
  "1ª Vara de Violência Doméstica (TJPR)". Para cada vara ele calcula:
  - quantos processos têm medição válida;
  - o **% decidido depois de 48 h**;
  - a **mediana de horas** até a decisão;
  - um percentil entre as varas, que o Alerta usa como referência no modo
    "relativo" (linhas 73–96).
- Processos sem vara informada entram num grupo próprio por tribunal,
  "(vara não informada, TJPR)", em vez de serem descartados.
- Além disso, o Comparador calcula os mesmos números **por desfecho** (concedida,
  concedida em parte, não concedida), somando todas as varas.

**Varas com o mesmo nome em tribunais diferentes:** ficam separadas, porque a
sigla do tribunal faz parte da identificação da vara. Antes da correção, o
agrupamento usava só o nome, e duas varas homônimas de tribunais diferentes
seriam somadas como uma só. O agrupamento ainda não usa o **código** do órgão
julgador: se o mesmo tribunal mudar o nome de uma vara no meio do período, os
processos dela aparecem em duas linhas.

## 2. Quais performativas do MASPY o código usa?

Só duas: **`tell`** e **`achieve`**. Nenhuma das outras aparece no código
(`askOne`, `askAll`, `tellHow`, `untell`, `unachieve`).

| De → Para | Performativa | Mensagem |
|---|---|---|
| Coletor → Agente Prazo | tell | `processo` (um por processo), depois `fim_lote` |
| Agente Prazo → Comparador | tell | `resultado_prazo` (um por processo) |
| Agente Prazo → Comparador | **achieve** | `Goal("consolidar", n_esperado)`: o único pedido de objetivo entre agentes |
| Comparador → Alerta e Gestor | tell | `indicador` (um por vara), depois `fim_indicadores` |
| Comparador → Gestor | tell | `indicador_desfecho` (3), `medicoes` |
| Alerta → Gestor | tell | `alerta` (um por vara acima do limite), depois `fim_alertas` |

Mais duas observações para a seção de comunicação:

- O objetivo `coletar` do Coletor não chega por mensagem: o agente já nasce com
  ele ([agentes/coletor.py](../agentes/coletor.py), linha 60).
- O Gestor só recebe mensagens, não envia nenhuma.
