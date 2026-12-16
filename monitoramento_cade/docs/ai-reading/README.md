[Documentação](../README.md) › ai-reading

# ai-reading

A etapa de IA (3 e 4 da metodologia), **separada** do `timeline-builder` (que continua sem IA): prepara perguntas pequenas e específicas para as linhas que as regras não preencheram, as responde com o modelo (`runner/`, comandos `pending` e `run`), confere as respostas que voltam e só registra as que uma pessoa confirmou.


**Páginas desta etapa**

- [Indícios de jurisprudência e o modelo mais barato](../resumo_jurisprudencia_ia.md): citações, dossiês e o resultado da execução na base
- [Perguntas por lacunas: embasamento teórico e como validar](../metodologia_ia_lacunas.md): literatura, protocolos 1 a 3, métricas e gabarito

## Ideia central

As partes e os fatos aparecem em muitos documentos. O que se pergunta depende de **um documento específico**: cada linha `a_preencher` do builder (variável × documento) vira um **pacote** com só as páginas daquele documento que importam (primeira, última e as que citam o assunto, conforme `dict/termos_*.csv`; para `representadas`, as que citam partes do caso), mais o que o caso já provou (partes, classe/rito/fase na data do documento). Nada de varrer o processo inteiro.

## O que a etapa não faz

- **Não fala com o modelo fora de `runner/`, nem com a rede.** A troca é por arquivo: `export-packs` grava JSONL; quem responde (o `run`, uma pessoa) devolve outro JSONL; `import-answers` lê. Testes proíbem o pacote de importar rede ou SDK de modelo, proíbem `runner/` de abrir a base ou importar outro código do projeto além do `run-toolkit`, e só deixam `cli.py` chegar a `runner/`.
- **Não pergunta datas, números SEI ou páginas.** Isso vem dos metadados.
- **Não promove sozinho.** Resposta vira valor do processo só com `promote --reviewer`, e o nome de quem respondeu e de quem confirmou ficam em `recorded_by`.

## Fluxo

```bash
uv run ai-reading plan                                   # sem custo: pacotes, tamanho estimado, motivos de linhas sem pacote
uv run ai-reading export-packs --variable rito --output var/packs/rito.jsonl
# ... alguém responde, uma linha por pacote: {"pack_id": "...", "answer": {"rito": "ordinario"}, "quote": "trecho literal", "page": 2,
#                                             "contexto": "o rito mudou de sumário para ordinário"}
#     ou {"pack_id": "...", "answer": null, "reason": "só cita o despacho anterior"}
uv run ai-reading import-answers --packs var/packs/rito.jsonl --answers var/packs/rito.respostas.jsonl --model "nome e versão de quem respondeu"
uv run ai-reading report --runs var/packs/rito.jsonl.run.json var/packs/rito.respostas.jsonl.run.json --output var/packs/rito   # relatório consolidado
uv run ai-reading proposals 08700.003978/2026-95 --status valida
uv run ai-reading promote 08700.003978/2026-95 --pack-id <id> --reviewer revisor.exemplo [--model claude-sonnet-5-5]
```

`plan` mostra por variável os pacotes prontos, os caracteres e uma estimativa grosseira de tokens (caracteres ÷ 4), e por que uma linha não tem pacote: `sem_arquivo_baixado`, `texto_nao_lido:<situação>`, `origem_nao_e_documento`, `ja_lido_por_regra` (uma regra de texto já achou o fato naquele documento) ou `caso_ja_provado_por_regra` (rito ou complexidade que uma regra já provou em documento anterior; um rito só *pedido* não conta, porque a pergunta é o rito adotado). Custo dessa economia: um documento posterior que contradiga a regra, sem conversão explícita, não é mais perguntado.

## Registro de execução e relatório

`export-packs` e `import-answers` devolvem (e gravam ao lado do arquivo, como `<arquivo>.run.json`) o **mesmo JSON**, com o envelope `schema` (`case-timeline-ai-filler.run/1`), `command`, `scope` (processos e variáveis), `model`, `started_at`, `seconds`, `files` e `metrics`. Em `metrics` há, na exportação: pacotes, caracteres, tokens estimados de entrada, páginas enviadas × disponíveis por variável, maiores pacotes, texto repetido entre pacotes, linhas sem pacote por motivo e **gargalos** ordenados (bloqueios, conteúdo cortado, desperdício); na importação: respostas por status, rendimento, tokens estimados de entrada e de saída, custo estimado por resposta válida e motivos de rejeição.

`report --runs <*.run.json…> --output <prefixo>` é outra função (`reports/combined_runs.py`, pura sobre os registros): soma o fluxo inteiro e grava `<prefixo>.report.json` e `.report.md`. Aponta, por exemplo, variáveis que gastaram tokens sem nenhuma resposta válida. **Todo número é estimado** (caracteres ÷ 4); este pacote não fala com modelo e não conhece o uso medido.

## Conferência em código (`answers/validation.py`)

Uma resposta só é `valida` se: os campos são exatamente os do esquema; cada valor está na lista fechada (rito: sumario/ordinario; complexo: sim/nao) ou, em `representadas`, é nome de parte que o caso já tem; o trecho (`quote`, a prova) tem ao menos 20 caracteres e aparece **literalmente** (sem diferenciar caixa, acento e quebras de linha) na página indicada do pacote. O `contexto` (uma frase sobre o que o trecho mostra) é guardado como veio, em `case_ai_proposals.contexto` e `proposta_ia.contexto`; nas lacunas, o contexto é o enunciado preenchido com as opções escolhidas. Em `representadas`, um nome que o caso ainda não tem (ex.: empresa incluída em instauração posterior) não é rejeitado: fica `nome_fora_das_partes`, com resposta e trecho, para conferência humana (só vira valor com `--reviewer`, e nunca aparece como já conferido). Outras: `rejeitada` (com o motivo) e `sem_resposta` (o documento não afirma, ou só cita). O estado do caso mostrado no pacote deixa de fora os fatos que o próprio documento perguntado estabeleceu.

## Tabelas (próprio prefixo e versão)

`case_ai_meta` (versão 7, independente da versão do builder; a 5 e a 6 passam à 7 sozinhas, ganhando as tabelas da leitura por documento e as colunas da prova (`ALTER TABLE`: nada guardado é reescrito), e uma base mais antiga é recusada antes de qualquer tabela ser criada: as migrações de 1 a 4 saíram do código em 16/12/2026 e ficam no commit 653ba80) e `case_ai_proposals`, chaveada por processo, variável, documento e pacote, **sem** chave para as linhas do builder (elas são reescritas a cada `build`). Guarda o sha256 do documento e o `logic_hash` do builder da época: `proposals` marca `stale` quando o arquivo mudou, e uma proposta desatualizada não é promovida. O `pack_id` muda com o documento, a pergunta, a versão do prompt e a lógica do builder. A regra de "desatualizada" mora numa só view, `v_case_ai_proposals` (coluna `stale`), lida por `proposals` e pelo consolidado.

## Conferência pelo contexto (`conferencia`, `packs/checkable_items.py`)

A etapa seguinte às regras: um pacote por item de `v_case_timeline_checkable_items` (evento lido do texto ou CNAE com dono), com a página que a regra leu e as vizinhas, o que a regra concluiu e o trecho. A resposta é `veredito` (`confirma`, `contesta`, `incerto`) com trecho literal, conferido como qualquer resposta. O pacote **não** leva a conferência automática, para que a leitura seja independente dela.

```bash
uv run ai-reading export-packs --variable conferencia --output var/ai/conferencia.packs.jsonl   # só quando pedida pelo nome
```

A proposta fica guardada pela chave do item (`source_ref`) e fica desatualizada quando o item deixa de ser extraído ou o documento muda; a lógica do construtor não entra no `pack_id`, então mexer numa regra que não toca o item não obriga a perguntar de novo. `promote` só marca a proposta (não há variável da linha do tempo a gravar). Na base real são 149 pacotes (15 eventos, 134 CNAEs), cerca de 1,6 milhão de caracteres; rodar o modelo é decisão do dono do projeto.

## Perguntas por lacunas (`--formato lacunas`, `cloze/`)

O mesmo princípio de "o cavalo tem ___ patas": o código escreve tudo o que já sabe num enunciado e o modelo só escolhe, em cada lacuna, uma opção de uma lista fechada (`nao_afirma` sempre está entre elas). Para provar, ele aponta números de trechos (`F1`, `F2`…), em vez de copiar texto. Cada pacote leva o próprio `response_schema`: as opções e os números de trecho viram `enum`, e o `ai-reading` passa esse esquema ao modelo. A conferência (`cloze/validation.py`) segue esta ordem:

1. Opções válidas e trechos existentes.
2. Combinações impossíveis.
3. A pergunta, em código, transforma as escolhas na linha da base, ou em "sem fato" com o motivo.
4. Um fato exige ao menos um trecho citado que contenha o item perguntado: o código por dígitos, o nome por texto normalizado.

| Variável | O que se pergunta | Vira |
|---|---|---|
| `rito` (versão 3) | quem decide e o que faz com o rito no documento | o rito, só quando SG ou Tribunal **adota** |
| `cnae_dono` | de qual parte é o CNAE sem dono e se é principal, secundário, do grupo ou do mercado relevante | `{cnae, parte, papel}` |
| `consultoria_papel` | o que a consultoria fez onde as regras só acharam o nome | assessoria econômica (estudo de autoria dela para uma parte) ou menção com o tipo |
| `escritorio_assinatura` | de quem é a OAB sem dono e de qual escritório do dicionário | representação como indício |
| `dicionario_termo` | se um nome mais longo ("LCA Consultoria Econômica") ou um domínio de e-mail achados pelo código na página de uma entidade são dela | sugestão em `dict/sugestoes.csv`, **nunca** o dicionário direto |

As perguntas por item só saem quando pedidas pelo nome e guardam a resposta em `protocol:N#<chave do item>`: a parte do documento decide quando a resposta fica desatualizada. `promote` só marca a proposta.

```bash
uv run ai-reading export-packs --variable rito --formato lacunas --output var/ai/rito.v3.jsonl
uv run ai-reading export-packs --variable dicionario_termo --formato lacunas --output var/ai/termos.jsonl
# ... respostas, importadas como as outras ...
uv run ai-reading suggest-terms        # respostas confirmadas e atuais -> dict/sugestoes.csv
uv run timeline-builder dict impact            # quantas participações e processos cada sugestão criaria
# a pessoa escreve aceitar/rejeitar em dict/sugestoes.csv
uv run timeline-builder dict apply
uv run timeline-builder dict version --autor ana --mensagem "sugestões aceitas"
```

**Três protocolos, lado a lado** (`--protocolo 1|2|3`, padrão 1), cada um com uma mudança a mais que o anterior. O 2 pede a prova antes da resposta e embaralha as opções numa ordem fixa por item, com `nao_afirma` por último. O 3 faz o mesmo e não mostra os fatos já supostos (`priors`; no rito, o tipo no SEI hoje e o que foi provado antes). A versão do pacote registra o protocolo (`3/p2`, `3/p3`), então as respostas ficam separadas e podem ser comparadas. O porquê de cada mudança está em [metodologia_ia_lacunas.md](../metodologia_ia_lacunas.md).

**Medir, não supor:**

```bash
uv run ai-reading agreement --variable rito                       # concordância e kappa entre modelos e protocolos, com as divergências
uv run ai-reading gold-template --variable rito --formato lacunas --amostra 60 --semente 1 --output validacao/gabarito_rito.csv   # amostra fixa dos itens elegíveis, sem a resposta dos modelos
uv run ai-reading score-gold --variable rito --gabarito validacao/gabarito_rito.csv   # acurácia (IC 95% de Wilson), precisão, dois recalls, tipos de erro, McNemar
```

No gabarito, a pessoa responde só os campos que a pergunta decide, listados na coluna `campos` (por exemplo `rito=ordinario` ou `parte=Empresa A S.A.|papel=principal`), ou `sem_fato`; uma linha em branco fica para depois. A amostra inclui os itens que ficaram sem pacote por falta de trecho ou de texto, para que o recall meça também as perdas do seletor. Os cálculos ficam em `reports/answer_labels.py`, `reports/agreement.py`, `reports/gold_file.py` e `reports/gold_scores.py`, sem rede e sem modelo.

`suggest-terms` não sugere de novo um termo que já foi sugerido (qualquer que tenha sido a decisão), um termo que já está no dicionário ou um termo que uma pessoa removeu numa versão. Na versão do dicionário, o que uma sugestão aceita trouxe fica com origem `ia` e a prova (processo, documento, página, trecho).

## Esquemas

`answers/schemas.py` (rito, complexidade, representadas, jurisprudencia, conferencia); as perguntas por lacunas têm o esquema no próprio pacote. Para somar uma variável: um `AnswerSchema` com campos, lista fechada, assuntos de termos e eventos que a dispensam.

## Dossiês de citação (`jurisprudencia`, `packs/citation_dossiers.py`)

Não vêm de uma linha a preencher: um dossiê por par (processo citante, processo citado), lido da view `v_case_timeline_precedent_signals` e da tabela `case_timeline_citation_mentions` do builder. O programa faz o trabalho pesado e o modelo só lê e classifica:

| Parte do dossiê | O que é | Pode ser citado na resposta? |
|---|---|---|
| `citacao.sinais` | contagens e rótulos provados por regra: menções, menções em nota de rodapé (e em nota de nota técnica), documentos e tipos, menções em documentos de decisão, classe dos dois processos (da base ou do rótulo do texto) e se coincidem, se o portal os lista como relacionados, quantos casos da base citam o mesmo processo, primeira data | não (é contexto) |
| `citacao.trechos` | de onde veio cada trecho: documento, SEI, tipo, data, autor da peça (`author_role`), corpo × nota × chamada da nota | não |
| `pages` | trechos **literais**: a frase de cada menção, o texto da nota de rodapé e a frase que chama a nota; notas e documentos de decisão primeiro; até 8 trechos e 5.000 caracteres | sim: o trecho da resposta tem de estar aqui |

Molde da resposta (listas fechadas): `funcao` ∈ precedente_de_merito, precedente_procedimental, processo_conexo, referencia_factual, indeterminado; `materia` ∈ mercado_relevante, efeitos_concorrenciais, remedios_e_acordos, procedimento_e_rito, terceiros_interessados, conduta_investigada, outra; `uso` ∈ segue, distingue, apenas_menciona. `answer: null` com motivo continua valendo.

Onde fica o resultado: `case_ai_proposals` (variável `jurisprudencia`, fonte `citation:<processo citado>`) e a view `v_case_ai_citation_assessments`, que põe a leitura do modelo ao lado dos sinais. Quando mais de um modelo lê o mesmo dossiê, a view tem uma linha por modelo (colunas `model` e `model_id`): para contar citações, filtre um modelo ou só as `promovida`. Um dossiê fica `stale` quando a lógica do builder muda depois dele (não há um arquivo único para conferir). `promote` de um dossiê só marca a proposta como `promovida` (confirmada por pessoa); não há variável da linha do tempo a gravar.

## Leitura por documento (`plan-readings`, `export-readings`, `import-readings`, `by_document/`)

Outra forma de pergunta: em vez de uma variável por pacote, **um documento por pacote**, no esquema das fichas (atos, afirmações, partes, representação e processos citados), com trechos numerados e o esquema podado pela família do art. 48 e pelo órgão que emitiu o documento. `plan-readings` é sem custo; `export-readings --etapa ancoras|restante|todas --output <arquivo>` grava os pacotes; o runner os responde e grava uma pasta por leitura em `<data>/leituras/`; `tools/ler_documentos.sh` faz tudo na ordem certa; `import-readings` confere cada pasta e guarda em `case_ai_readings` e nas listas (esquema 6 deste pacote). Nada disso é promovido a valor da linha do tempo: a ficha do processo sai do SQL da consolidação. Detalhes: [leitura_por_documento.md](../leitura_por_documento.md).

## Quem responde: `runner/` (`pending` e `run`)

Só arquivos, sem base: a única parte da etapa que chama o modelo. Lê o JSONL de `export-packs`, chama `claude -p --model claude-haiku-5-5` (sem ferramentas, sem configurações, sem MCP, sem sessão salva, com saída estruturada cujo esquema vem do `answer_schema` do pacote) e grava uma linha por pacote no formato que `import-answers` lê, com o uso **medido** (`usage`, `cost_usd`). Grava a cada resposta e retoma pelos `pack_id` já respondidos; no primeiro erro (por exemplo, o limite diário da assinatura) para tudo e registra onde parou em `<respostas>.runner.json`. Cada resposta guarda também o que o CLI mediu e antes se perdia (`cli_metrics.py`): o modelo usado, o cache de 5 min e de 1 h, o raciocínio, a base do preço, as durações e os turnos. Um pacote de leitura por documento vai **só** para uma pasta própria (`--leituras`, padrão `<data>/[leitura].diretorio`), nunca para o arquivo de respostas; um pacote já lido ali, com resposta, não volta ao modelo, e um com resposta nula é pedido de novo.

```bash
uv run ai-reading pending --packs var/ai/todos.packs.jsonl --answers var/ai/todos.answers.jsonl     # sem custo
uv run ai-reading run --packs var/ai/todos.packs.jsonl --answers var/ai/todos.answers.jsonl [--variable jurisprudencia] [--limit N] [--workers 3]
```

## Quem produziu cada resposta

`case_ai_proposals` guarda **em colunas próprias** o modelo exato (`model_id`), o esforço (`effort`), a versão do runner (`runner_version`) e o código que fez a pergunta (`git_commit`, `code_modified`, de `run_toolkit.code_version`), além da versão do prompt e do `logic_hash` do builder. A versão do prompt e a do pacote são constantes manuais; o commit é o que muda sozinho com o código. O runner carimba `model`, `effort`, `runner`, `git_commit` e `code_modified` em cada resposta; `import-answers` os lê (`producer.py`). Uma resposta sem carimbo (uma pessoa, ou uma sessão de modelo antiga) fica só com o rótulo em `model` e `model_id` vazio, e nunca é tratada como modelo conhecido. A exceção são as respostas do runner de antes do carimbo (até 10/12/2026): elas já traziam o modelo informado pelo CLI e o uso medido (`usage`), então ficam com o `model_id` exato, `runner_version` = "case-timeline-ai-runner (anterior ao registro da versão)" e esforço e commit vazios, porque não foram registrados. As 5 propostas mais antigas, de antes das colunas do produtor, mantêm o rótulo livre original.

**Vários produtores, lado a lado.** A chave da proposta inclui quem a produziu (`model`, `effort`, `runner_version`, `git_commit`, `code_modified`). O mesmo produtor respondendo de novo substitui a própria resposta; outro modelo fica ao lado, para comparar. `promote` pede `--model` quando o pacote tem respostas de mais de um modelo, e recusa confirmar uma segunda resposta quando outra do mesmo pacote já foi confirmada: só uma vira valor do processo.

O modelo, o esforço e a simultaneidade do runner vêm da seção `[ai_runner]` do `config.toml` (opções `--model`, `--effort`, `--workers` as sobrepõem). Isso é escolha de implantação; prompt, esquemas e regras são código e ficam no git. O `pack_id` não depende do modelo: trocar de modelo não invalida os pacotes.

## Limites conhecidos

- A seleção de páginas depende dos dicionários de termos: o que eles não citam não chega ao pacote. Meça o que escapa lendo documentos sem menção.
- Depois de responder, o trecho ainda precisa ser lido por uma pessoa: a conferência garante que o trecho existe, não que ele prova a resposta.
- Enviar o conteúdo a um serviço externo é uma decisão sua (privacidade e custo); este pacote só prepara e confere. Quem envia é o `ai-reading`, só quando chamado. Os e-mails nos textos têm o usuário ocultado, o resto do texto não.
