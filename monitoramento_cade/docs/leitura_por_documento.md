[Documentação](README.md) › Leitura por documento

# Leitura por documento: o que foi construído e como usar

Estado em 16/12/2026. Esta página descreve o código que executa o [plano de leitura por documento](plano_fichas_leitura_por_documento.md): um modelo lê cada documento no esquema das fichas, e o SQL consolida o processo. **Nada foi lido ainda.** Nenhum documento baixado passou pelo modelo e nenhuma base real foi consolidada com leituras. Os números de custo e de acerto dependem do piloto (seção [O que espera o piloto](#o-que-espera-o-piloto)).

## O fluxo, de ponta a ponta

Um comando só, que impõe a ordem (a etapa `restante` precisa das âncoras já importadas, porque o escopo dela sai dos atos verificados):

```sh
tools/ler_documentos.sh                    # sem custo: o que seria lido e quantas chamadas faltam; nada vai ao modelo
tools/ler_documentos.sh --executar         # âncoras: export, run, import; restante: export, run, import; build; fichas
tools/ler_documentos.sh --executar 08700.000001/2026-01   # só um processo (um piloto)
```

Parar no meio (o limite diário da assinatura) não perde nada: rodar de novo pula as pastas já lidas e retoma. Os passos, um a um:

```sh
uv run ai-reading plan-readings                 # sem custo: o que seria lido, por nível e família, e por que o resto fica de fora
uv run ai-reading export-readings --etapa ancoras --output var/ai/leituras-ancoras.jsonl
uv run ai-reading pending --packs var/ai/leituras-ancoras.jsonl --answers var/ai/leituras-ancoras.jsonl.respostas   # sem custo
uv run ai-reading run --packs var/ai/leituras-ancoras.jsonl --answers var/ai/leituras-ancoras.jsonl.respostas
uv run ai-reading import-readings               # confere e guarda na base as pastas que o runner gravou
uv run ai-reading export-readings --etapa restante --output var/ai/leituras-restante.jsonl   # com o escopo que as âncoras permitem
uv run ai-reading run --packs var/ai/leituras-restante.jsonl --answers var/ai/leituras-restante.jsonl.respostas
uv run ai-reading import-readings
uv run consolidation build                              # leitura, afirmacao, ato, ..., ficha_processo e as views
uv run consolidation fichas                             # um ficha.md por processo, gerado da base
```

`--etapa todas` (o padrão) exporta tudo de uma vez, sem a leitura em duas etapas. Os comandos `plan-readings`, `export-readings`, `import-readings` e `fichas` não chamam modelo nem rede. Só o `run` do runner chama o modelo, e rodá-lo é decisão do dono do projeto.

A pasta da leitura é o único registro dela. O runner não escreve uma leitura no arquivo de `--answers`, que é o de `import-answers`; ali fica só o registro da execução (`<arquivo>.runner.json`). `pending` e `run` contam o que falta pela pasta, para o modelo e o esforço escolhidos (`--model`, `--effort` ou `[ai_runner]`).

| Etapa | Pacote e módulo | O que faz |
|---|---|---|
| Triagem | `ai-reading`, `by_document/schema.py` e `by_document/nivel_por_tipo.csv` | o tipo do documento dá o nível: `completo`, `partes`, `atos`, `curto` ou `metadados`. Metadados (e-mails, recibos, certidões simples) não vão ao modelo |
| Esquema | `by_document/vocabulary.py` e `by_document/schema.py` | um esquema JSON por família do art. 48 × órgão emissor × nível, com a poda por competência legal (plano, 5.7.1) |
| Texto | `by_document/text_cleaning.py` | tira o carimbo de assinatura, os códigos verificadores, as URLs e as linhas repetidas em toda página. Na página do DOU, fica só o bloco do processo |
| Pacote | `by_document/pack.py` | trechos numerados; um documento longo vira pedaços, cortados entre trechos; a chave da leitura |
| Duas etapas | `by_document/anchor_scope.py` | âncoras legais primeiro; depois, a via rápida do AC aprovado sem restrições e a dispensa do PP do art. 66, § 6º |
| Chamada | `ai-reading`, `reading_files.py` e `cli_metrics.py` | uma pasta por leitura, com tudo o que o CLI mediu; uma leitura já feita não volta ao modelo |
| Conferência | `by_document/answer_check.py` | a resposta tem a forma do esquema, cada `trecho_id` existe no pacote e cada `prova` está, palavra por palavra, no trecho que cita |
| Importação | `by_document/folder_import.py` e `storage/reading_tables.py` | tabelas duráveis `case_ai_readings` e listas, refeitas a partir das pastas quando preciso |
| Consolidação | `consolidation`: `load_readings.py`, `reading_schema.py`, `reading_views.py` e `load_ficha_processo.py` | as tabelas longas, as regras de agregação, os invariantes legais, as views de uso e a ficha do processo |
| Leitura humana | `ficha_markdown.py` | `ficha.md` no layout das fichas da pesquisa_cade, nunca editado à mão |

## Configuração: `[leitura]`

```toml
[leitura]
prompt_version = ""          # qual leitura vale no consolidado; vazio: a mais recente de cada documento
modelo = ""                  # idem, pelo modelo usado (ou pedido)
esforco = ""
pedaco_caracteres = 24000    # tamanho do pedaço de documento por chamada (cerca de 6 mil tokens); parâmetro do piloto
justificativa = "motivo"     # "motivo": campo curto, de até 25 palavras; "nenhuma": sem o campo (os braços do piloto, plano 5.4)
diretorio = "leituras"       # relativo a [paths] data: var/data/leituras/
```

O modelo e o esforço da chamada continuam em `[ai_runner]`. `[leitura]` diz só **qual leitura conta** no consolidado. Voltar ao método de uma data passada é mudar uma linha e rodar `consolidation build`. Nada é relido. O carregador (`run_toolkit/reading_settings.py`) recusa chave desconhecida e valor fora do previsto, como o de `[ai_runner]`.

## A pasta de cada leitura

```
var/data/leituras/<sha256 do documento>/<prompt_version>__<modelo>__<esforco>__<pack_id>/
    entrada.md      o prompt como enviado (system e user)
    pacote.json     o pacote exportado: trechos, esquema e chave
    resposta.json   a resposta estruturada, ou null
    meta.json       a chave, a medição da chamada e o commit
    cli.json        a saída inteira do CLI, sem `result`
```

Diferenças em relação ao plano (3.2):

- **`pacote.json` a mais.** Com ele, a importação confere e localiza cada trecho sem o arquivo JSONL do export, e a base se refaz só a partir das pastas.
- **O `pack_id` no nome da pasta.** Ele resume extrator, contexto, prompt, esquema, tamanho do pedaço e número do pedaço. Sem isso, dois pedaços do mesmo documento, ou o mesmo arquivo em dois processos com contextos diferentes, cairiam na mesma pasta.

A pasta é gravada com nome temporário e renomeada. Uma execução interrompida nunca deixa meia leitura, que seria tomada por feita. Uma pasta com `resposta.json` nulo (resposta fora do formato, ou sem resposta) **é pedida de novo** na execução seguinte; a pasta nova substitui a antiga, e `import-readings` troca a leitura já importada (mesmo `id_leitura`, `executado_em` mais novo).

A chave da leitura é `(sha256, extrator, hash do contexto, prompt_version, schema_version, pedaco_caracteres, pedaço)`, mais o modelo e o esforço. Dicionário, data e caminho não entram nela. Por isso, um dicionário que cresce não obriga a reler nada (5.6). O contexto é classe, número e interessados da autuação. Ele entra no hash: o mesmo arquivo em dois processos é lido duas vezes, uma em cada contexto.

## Esquema por família, órgão e nível

As famílias do art. 48 são: `ac` (AC); `condutas` (PP, IA, PA e TCC); `apac_consulta` (APAC e Consulta); e `geral`, para a classe desconhecida, sem poda. O órgão emissor vem do papel do autor que o builder atribui pela unidade: `sg`, `tribunal`, `procade`, `dee`, `parte` ou `outro`.

| Regra de poda (plano, 5.7.1) | Onde está |
|---|---|
| Em AC, a SG só oferece `aprovado_sem_restricoes` e `impugnado_ao_tribunal` (arts. 54, I, e 57) | `DECISIONS_SG_AC` |
| A SG nunca condena; a opinião do art. 74 é `recomendacao_sg` | `DECISIONS_SG_CONDUTAS`, `RECOMMENDATIONS_SG` |
| `declarado_complexo` só existe para a SG em AC (art. 56) | `FIELDS["declarado_complexo"]` |
| `medida_preventiva` só para a SG e o Tribunal (art. 84); o pedido da parte é o ato `pedido_medida_preventiva` | `FIELDS`, `ACTS` |
| Prorrogação do art. 88, § 9º: 60 dias a pedido das partes, 90 por decisão do Tribunal | `FIELDS["prorrogacao_prazo_ac"]` |
| Representação nunca é podada por competência (5.7.5, item 4) | o nível `partes` e o `completo` sempre a trazem |

O esquema depende só de (família, órgão, nível, justificativa, escopo). As chamadas de uma família compartilham o mesmo esquema, byte a byte, e o prefixo em cache pode funcionar (5.2). O `schema_version` legível tem a forma `ac.sg.completo.motivo/1.<hash>`. O hash muda quando qualquer lista muda.

O pacote leva o esquema duas vezes. `response_schema` vai ao modelo e não tem `minimum`, `maximum`, `minLength` nem `maxLength`, que a saída estruturada recusa (erro 400). O limite passa para a `description` do campo, como fazem os SDKs. `esquema_conferencia` é o esquema inteiro, com esses limites, e é contra ele que `answer_check.py` confere a resposta. O `anyOf` das afirmações fica sozinho dentro de `items`, e o `pattern` da data é simples. A retirada é **precaução**: a referência é a documentação de structured outputs da API (16/12/2026), e o runner chama o CLI (`claude -p --json-schema`), cujo comportamento não foi verificado sem uma chamada real. A primeira chamada do piloto confirma. Um esquema recusado não custa nada: o runner para no primeiro erro. Contados sem chamada, os esquemas enviados ficam dentro dos limites da API: no máximo 16 propriedades opcionais (limite 24) e 1 união (limite 16).

## Prova de tudo o que se extrai

Cada item da resposta (ato, afirmação, parte, representação, processo citado, diligência) leva três coisas além dos valores:

| Campo | O que é | Quem garante |
|---|---|---|
| `trecho_id` | o número do trecho que prova | o código: o trecho existe no pacote (`verificado`) |
| `prova` | as palavras que provam, copiadas do trecho, ao menos duas | o código: estão no trecho, sem diferenciar acento, caixa e espaços (`prova_conferida`) |
| `contexto` | uma frase que diz o que a prova mostra; numa mudança, de quê para quê: "o rito mudou de sumário para ordinário" | ninguém: é a leitura do modelo, guardada como ele a escreveu, para quem confere |

A categoria do documento também tem prova (`categoria_prova`, em geral o título ou a abertura). A `descricao` é um resumo do documento inteiro e não prova nada. Uma prova que não está no trecho (palavras inteiras: "ovo sem" não vale dentro de "Aprovo sem") é erro de conferência (`erros_conferencia`) e fica com `prova_conferida = 0`; o item continua guardado, para ser visto, mas **não entra** em `ato_vigente`, `afirmacao_vigente`, na ficha do processo (`ficha_processo`, `ficha_lista`, `ficha_vinculo`) nem nas afirmações válidas de `uso_por_execucao` (a regra está em `reading_schema.proved`). A correção de uma pessoa conta sem prova copiada: a pessoa é a prova. As leituras feitas antes da prova (prompt `ficha-doc-1`, esquema revisão 1) não têm `prova` nem `contexto`: ficam com `prova_conferida = 0` e contam pelo trecho, como antes (`leitura.pede_prova = 0`, tirado da revisão do esquema em `schema_version`); só voltam a ter prova se o documento for lido de novo.

## Tabelas na base de processamento (ai-reading, esquema 7)

`case_ai_readings` guarda uma linha por chamada ou pedaço. Ela traz a chave, o modelo pedido e o **usado**, os tokens separados (entrada, cache de 5 min e de 1 h, cache lido, saída e raciocínio), o custo equivalente e a base do preço, as durações (total, da API e até o primeiro token), os turnos, o `stop_reason`, a conferência e o commit. As listas ficam em `case_ai_reading_assertions`, `_acts`, `_parties`, `_representation` e `_citations`. Cada item leva `trecho_id`, página, trecho e `verificado`, que diz se o trecho existe no pacote. O `ensure_ai_tables` (qualquer comando do ai-reading) passa a base da versão 5 para a 6 sem tocar nas propostas. A consolidação aceita a 5 e a 6 (`contract.py`): na 5 não há leituras e as tabelas delas ficam vazias. Assim, `tools/atualizar_painel.sh`, que não passa pelo ai-reading, continua funcionando numa base antiga.

## O consolidado

Tabelas (em `reading_schema.py`):

| Tabela | O que guarda |
|---|---|
| `leitura` | toda leitura, com `vigente = 1` num **conjunto** por documento: a leitura mais recente entre as que `[leitura]` admite escolhe o método (prompt, modelo, esforço e número de pedaços), e cada pedaço desse método entra pela sua leitura mais recente. Pedaços de outro corte (outro `pedaco_caracteres`) nunca se misturam. Comparar modelos é um `JOIN` |
| `afirmacao` | os campos que cada documento afirma, com `trecho`, `prova`, `contexto` e `prova_conferida`; `metodo = 'humano'` vem de `dict/correcoes.csv` e vence qualquer leitura (a pessoa é a prova: o motivo vai em `contexto`) |
| `ato` | os atos datados de cada documento, com a prova como em `afirmacao` |
| `parte_citada` | as partes, com `nome_key`, raiz de CNPJ, o trecho e a prova |
| `representacao` | uma linha por entidade (escritório ou consultoria): um item com os dois vira duas linhas, porque escritório é linha, nunca coluna; o nome do dicionário quando a chave casa (`origem = 'dicionario'`) |
| `leitura_processo_citado` | os processos citados, com página, trecho e prova |
| `regra_agregacao` e `invariante` | cópias de `regra_agregacao.csv` e `invariantes.csv`, versionados no git |
| `ficha_processo`, `ficha_lista`, `ficha_vinculo` e `ficha_observacao` | a ficha de cada processo (3.4) |

Views (em `reading_views.py`):

| View | O que responde |
|---|---|
| `afirmacao_vigente`, `ato_vigente` | o que conta: trecho verificado, leitura vigente ou pessoa, e sem rejeição por invariante |
| `caso_campo_historico` | cada valor afirmado, com o anterior: o estado do caso em qualquer data |
| `caso_campo_vigente` | o valor de cada campo pela regra: `primeira`, `ultima`, `decisoria` (Tribunal acima da SG, embargos à parte) ou `qualquer_ato` ("sim" só com o ato exigido). A correção de uma pessoa vence em todas, inclusive em `qualquer_ato` |
| `caso_campo_conflito` | valores diferentes no mesmo nível (`mesmo_nivel`), ou um "sim" sem o ato que o prove (`sem_ato_que_prove`) |
| `caso_linha_do_tempo` | os atos em ordem (Tabela 3) |
| `invariante_violacao`, `invariante_desempenho` | os invariantes legais da seção 5.7.3 e quantas vezes cada um disparou |
| `conferencia_regra_leitura` | o builder como conferência: rito, desfecho e complexidade da regra contra a leitura do mesmo documento |
| `uso_por_documento`, `uso_por_processo`, `uso_por_familia`, `uso_por_execucao` | tokens, US$, tempo e acerto do cache; em `uso_por_execucao`, o **US$ por afirmação válida**, contada em **cada** execução (trecho verificado e sem rejeição por invariante), vigente ou não: é ali que os braços do piloto se comparam |
| `rendimento_por_campo` | propostas, com trecho válido, rejeitadas por invariante e corrigidas por pessoa |

`tela_custo_ia` copia `uso_por_execucao` para a tela. Ela é aditiva, então o contrato do painel continua 3, e nenhuma página a mostra ainda.

Os `painel_*` continuam lendo o builder. Apontá-los para as views novas é o passo 4 do plano (3.8) e depende do piloto: com zero leituras, o painel ficaria vazio.

### Correções humanas: `dict/correcoes.csv`

Arquivo opcional, com as colunas `processo;campo;valor;autor;data;motivo`. Cada linha vira uma afirmação de `metodo = 'humano'`, que vence qualquer leitura e sobrevive a qualquer releitura. O `build` recusa o arquivo se as colunas forem outras.

## O que espera o piloto

Estes itens ficam documentados e não implementados, porque dependem de medição na base real ou de decisão do dono:

| Item do plano | Situação |
|---|---|
| 3.8, passo 2, e 5.8, passo 3: piloto nos 6 processos, com cada alavanca ligada e desligada | não rodado: exige chamar o modelo |
| 5.4: três braços da justificativa; 3.1: tamanho do pedaço | os parâmetros existem (`justificativa` e `pedaco_caracteres` em `[leitura]`, esforço em `[ai_runner]`); falta medir |
| 5.5: cascata de modelos e releitura de 5% para teste-reteste | os critérios externos já existem (esquema, trecho, invariante e conflito); falta a regra de subida, que depende do piloto |
| 5.5: Batch API para a carga histórica | não feito: o runner usa o CLI na assinatura |
| Esquema aceito pelo CLI (`--json-schema`) | a primeira chamada do piloto confirma; os limites numéricos já saem do esquema enviado |
| 5.3: vários documentos curtos por chamada | não feito: o runner faz uma chamada por pacote, e a resposta por documento precisa de um esquema de lote |
| 3.5: síntese e `resumo_busca` | colunas vazias em `ficha_processo`; a chamada curta sobre os fatos consolidados não foi escrita |
| 3.7: importar o acervo da pesquisa_cade | não feito: `metodo = 'importado'` já é aceito em `afirmacao` |
| 3.8, passo 4: `painel_*` sobre as views novas | depois do piloto |
| 5.7.4: coleta priorizada pelos prazos legais | não feito: a coleta lê a base de processamento, e a fila por prazo precisa dos atos lidos |
| 5.9: gabarito com dois anotadores, κ e F1 por campo | não feito: `invariante_desempenho.disparos_confirmados_como_erro` fica nulo até lá |

## Testes

Todos usam dados sintéticos e um CLI falso, sem rede e sem documento real:

- `tests/test_reading_by_document.py`: de ponta a ponta, do export à importação, à consolidação e ao `ficha.md`; também dois modelos lado a lado em `uso_por_execucao`, a correção humana num campo `qualquer_ato`, a nova tentativa depois de uma resposta nula e uma base na versão 5;
- `tests/test_reading_script.py`: `tools/ler_documentos.sh` com um `uv` falso: sem `--executar` nada vai ao modelo, e o restante só é exportado depois da importação das âncoras;
- `packages/ai-reading/tests/test_reading_packs.py`: triagem, poda, limpeza, pedaços, conferência e escopo;
- `packages/ai-reading/tests/test_runner_reading_files.py`: métricas do CLI e pastas;
- `packages/run-toolkit/tests/test_reading_settings.py`: a seção `[leitura]`;
- `tests/test_vocabulary_between_packages.py`: as categorias, os desfechos e a chave de nome iguais entre os pacotes.
