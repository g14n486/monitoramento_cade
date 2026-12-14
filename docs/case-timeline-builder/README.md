[Documentação](../README.md) › case-timeline-builder

# case-timeline-builder: a linha do tempo do processo

Pacote que lê o que o `sei-collector` guardou e monta, por processo, uma **tabela de variáveis que mudam no tempo** (rito, representadas, advogados e escritórios, consultorias, resultado…). Cada linha diz *qual variável*, *qual valor*, *desde quando* e *de qual documento ou andamento veio*. Não há inteligência artificial: o pacote usa regras declaradas, dicionários e o texto das peças já baixadas (extraído com `pdftotext`, sem OCR) para montar variáveis, participações, valores extraídos e a cronologia de fatos. O que as regras não preenchem fica `a_preencher` e entra pelo comando `record`.


**Páginas desta etapa**

- [Verificações por tipo de caso](verificacoes_por_tipo.md): do geral ao AC sumário e ordinário
- [Gatilhos](triggers.md) · [Eventos](events.md) · [Variáveis e perfis](variables.md) · [Extração de valores e participações](extraction.md)
- [Premissas](premises.md) · [Decisões](decisions.md) · [Amostras reais e fixtures](fixtures.md) · [O que ainda falta verificar](pending.md)

## Qual código gerou a linha

`case_timeline_builds` guarda, por build, o `logic_hash` (regras e dicionários), o `dictionaries_hash`, o `git_commit` do código e `code_modified` (arquivos de `packages/` ou `dict/` diferentes do commit; `run_toolkit.code_version`, o mesmo usado pelo runner). Fora de um checkout git o commit fica vazio. Versão do esquema: 12.

## A ideia em uma frase

**Filtrar por documentos específicos para preencher variáveis**: "quem são as representadas?" se responde lendo os despachos de instauração; "o caso era sumário e virou ordinário?" se responde lendo o edital e o despacho de conversão. A tabela já aponta essas peças; o valor lido é gravado ao lado da peça.

## Como o entendimento é montado

```
caso coletado ─► registros-fonte ─► gatilhos ─► linhas da tabela ─► valor atual numa data
 (SEI)           tipo cadastral     (regex)     preenchido | a_preencher    (show --as-of)
                 títulos dos docs
                 andamentos
```

1. **Registros-fonte** (`source_records.py`): o tipo cadastral, o título de cada documento e cada andamento.
2. **Gatilhos** (`triggers/`): dados, não código. Cada gatilho lê um tipo de registro, casa um padrão e faz uma de duas coisas:
   - *gatilho de título* dá nome ao **tipo de documento** (`despacho_instauracao`, `procuracao`, `edital`…). Não afirma nada sobre o conteúdo (P-01);
   - *gatilho de andamento ou de tipo cadastral* **preenche variáveis** direto dos metadados (anexação, apartado restrito, cancelamento, acesso externo, classe, rito cadastrado…).
3. **Variáveis** (`variables.py`): cada uma lista os tipos de documento que a alimentam e os perfis a que se aplica. Cada documento daquele tipo vira uma linha **`a_preencher`** (a preencher) apontando a peça.
4. **Perfis** (`domain/case_profiles.py`): `ac`, `pp`, `ia`, `pa`, `apac`, `consulta`, `desconhecido`, escolhidos pela classe cadastral. `rito` e `complexidade` só existem no `ac`; `representadas`, nos perfis de conduta (`pp`, `ia`, `pa`). Variável que não se aplica não recebe linhas (P-20).
5. **Valor registrado**: quem leu a peça grava o valor com `record`. Ele fica em tabela própria, ligado à linha (processo, variável, referência da peça), e **o `build` nunca o apaga**.
6. **Valor atual**: `show --as-of AAAA-MM-DD` devolve, por variável, a última linha preenchida e válida até a data, com contagem do histórico e das linhas ainda a preencher.

## O que se verifica em cada tipo de caso

[verificacoes_por_tipo.md](verificacoes_por_tipo.md), gerado do código: do geral (todo caso) para o AC e, dentro do AC, para cada estágio do rito (sem rito provado, sumário, ordinário), e os ramos de conduta e de APAC e consulta. Cada nível herda o de cima e diz que regras, variáveis e testes acrescenta. Um AC já provado ordinário não é procurado por uma conversão para ordinário: cada regra declara o `rito_vigente` em que ainda lê, e o estágio vem dos documentos anteriores, nunca do tipo cadastral. Os níveis estão em `domain/check_levels.py`.

## Cronologia de fatos (mudança de rito e de classe)

Além das variáveis, a base guarda **fatos datados** em `case_timeline_events`, cada um com o documento ou andamento que o prova (P-29). É daí que se responde "o caso era sumário e virou ordinário?" e "quando o PP virou IA e depois PA?":

```bash
uv run case-timeline-builder chronology 08700.009531/2022-04                    # todos os fatos, em ordem
uv run case-timeline-builder chronology 08700.009531/2022-04 --attribute classe  # só o que muda a classe
uv run case-timeline-builder chronology 08700.009531/2022-04 --as-of 2023-06-01  # classe, rito e complexidade vigentes nesse dia
```

- **De títulos e andamentos** (`events/title_events.py`): instauração, arquivamento, encerramento, edital, distribuição ao relator, pauta, julgamento, ACC, trânsito em julgado, DOU. O gatilho declara o fato; a classe vem do título (`Despacho SG Instauração IA 8`).
- **Do texto** (`events/text_rules.py`): rito pedido pelas requerentes, rito adotado pela SG ou pelo Tribunal, complexidade declarada, conversão explícita de rito e certidão de trânsito em julgado. Só nos casos dos **perfis** e nos tipos de documento de cada regra: rito e complexidade em `ac` e `desconhecido` (onde nada é descartado), trânsito em julgado em todos. Uma ementa de AC citada num PA não é rito do PA.
- **Catálogo de regras em tabela** (`events/sinais_de_texto.csv` e `events/amostras_de_sinais.csv`): uma regra por linha (evento, atributo, perfis, tipos de documento, padrão, valor, premissas, justificativa) e uma amostra por linha (`real`, `sintetica` ou `negativa`). Um analista pode propor uma regra sem ler Python. Ao carregar, uma amostra real que a regra não casa, uma negativa que casa, um evento fora do vocabulário ou um padrão inválido param tudo, com arquivo e linha. A regra é `observado` só com amostra real. As amostras não entram no `logic_hash`: juntar uma amostra não deixa nada velho.
- **O que cada perfil lê** (`extraction/leitura_por_perfil.csv`): por perfil de caso (`ac`, `pp`, `ia`, `pa`, `apac`, `consulta`, `desconhecido`), os tipos de documento lidos para identificar as partes e para achar cada tipo de terceiro. Todo perfil tem todas as finalidades, ou o carregamento para. Entra no `logic_hash`.
- **Derivados** (`events/state_changes.py`): `classe_convertida` e `rito_convertido`, a partir de dois valores provados e diferentes; apontam o documento do valor posterior e dizem de onde vieram.
- **Tipo cadastral**: entra como o fato mais fraco, datado da **coleta** (`date_basis = coleta`); `--as-of` nunca o projeta para trás.
- Views: `v_case_timeline_chronology`, `v_case_timeline_rite_history`, `v_case_timeline_class_history`. Tudo em [events.md](events.md); o que ainda falta verificar, em [pending.md](pending.md).

## Conferência automática do contexto (`checks/context_checks.py`)

O que uma regra extraiu ganha uma nota ao lado, em `case_timeline_checks`, refeita a cada build; o valor nunca muda por ela. `apoia` é um sinal de que o valor é deste caso; `alerta`, de que pode não ser. Cada verificação nasceu de um caso real:

| Verificação | Em quê | Resultado |
|---|---|---|
| `contexto.processo_no_trecho` | evento lido do texto | `apoia` quando o trecho cita o próprio processo; `alerta` quando cita só outro (uma ementa de precedente, a certidão de outro caso) |
| `formato.digito_verificador` | processo citado | `alerta` quando os dígitos verificadores não seguem a regra do NUP (módulo 11). O número foi mal escrito no documento ou é de outra numeração; o detalhe traz os dígitos esperados. Confere nos 10 processos coletados. Na base de 10/12/2026, os números citados distintos que passam são: até 2002, 8 de 14; 2003–2009, 40 de 42; 2010–2014, 48 de 59; desde 2015, 212 de 240. Ou seja, a falha não se concentra na numeração antiga |
| `formato.cnae_inexistente` | CNAE | `alerta` quando o código não está na tabela oficial de subclasses (`dict/cnae_subclasses.csv`, IBGE). Pega o código mal digitado de divisão existente, ex.: `4364-6/02` (comércio atacadista de aves, escrito no lugar de `4634-6/02`), e o código de versão anterior da CNAE, ex.: `6201-5/00`, que não está na tabela atual. Na base de 10/12/2026: 2 alertas no desenvolvimento e 2 no teste |
| `formato.cnae_divisao_inexistente` | CNAE | só sem a tabela oficial: `alerta` quando a divisão (2 primeiros dígitos) não pertence a nenhuma seção de `dict/setores_cnae.csv` |
| `contexto.outra_empresa_no_trecho` | CNAE com dono | `alerta` quando o trecho nomeia outra empresa (tabela de CNAEs de um grupo: Oi e Paggo, Seara e Seara Alimentos Norte). Na base real, 18 de 134 |

Nenhuma nota não é "confirmado": só um modelo ou uma pessoa confirmam, na etapa seguinte (pacotes `conferencia` do `case-timeline-ai-filler`). A view `v_case_timeline_checkable_items` diz o que essa etapa confere: eventos lidos do texto e CNAEs com dono. Cada evento e observação tem uma chave que sobrevive aos builds (`event_key`, `observation_key`: regra ou tipo, documento, página, valor e dono), e é por ela que notas e veredictos apontam o item.

## Auditar antes de criar regra: `mentions`

Antes de transformar uma frase em regra, veja onde as palavras aparecem. Os dicionários `dict/termos_de_rito.csv` e `dict/termos_de_fases.csv` listam, por assunto, os termos que **sugerem** algo (sem provar). `mentions` mostra cada ocorrência com documento SEI, tipo, data, página, o trecho antes e depois e `covered_by` (a regra de texto que já lê aquele trecho; vazio = nenhuma regra lê, então é candidata a regra nova ou é ruído):

```bash
uv run case-timeline-builder mentions 08700.000726/2021-08 --summary
uv run case-timeline-builder mentions 08700.000726/2021-08 --topic rito_ordinario --topic complexidade --kind despacho_sg --uncovered
```

É uma camada **à parte** dos fatos: não grava nada na base e não cria evento.

## Organização do código

```
case_timeline_builder/        (cada pasta só importa as de cima da lista; um teste confere)
  domain/       núcleo: gatilho, variável, perfil, premissa, linha da tabela, vocabulário dos eventos
  triggers/     gatilhos declarativos (tipo cadastral, títulos, andamentos), um módulo por assunto
  entries/      construtor das linhas da tabela e invalidação por cancelamento
  extraction/   o que se lê do texto
    values/       cnpj, cnae, oab, valores e processos citados, com atribuição à parte
    parties/      partes do processo e papel do interessado
    third_parties/ escritórios, consultorias, procuração e substabelecimento
  events/       fatos datados: de títulos, de texto e derivados; estado numa data
  analysis/     análise de um processo (o que ler, o que extrair) reunindo tudo acima
  storage/      tabelas, views, migração e gravação
  audit/        menções dos dicionários de termos, para conferência humana
  pattern_validation/  hipóteses de leitura medidas na divisão desenvolvimento/teste (comando patterns)
  pattern_cli.py  proof_cli.py   comandos que só leem a base (patterns; extract e mostrar)
  cli.py  pipeline.py  docs_generator.py  logic_fingerprint.py
```

## Uso

```bash
uv run case-timeline-builder build                                   # (re)constrói as linhas dos processos que mudaram
uv run case-timeline-builder build --full                            # refaz todos
uv run case-timeline-builder to-fill --variable representadas --document-kind despacho_instauracao
uv run case-timeline-builder to-fill 08700.003978/2026-95 --variable rito
uv run case-timeline-builder record 08700.003978/2026-95 --variable rito \
    --source-ref protocol:1859894 --value '{"rito": "ordinario"}' --recorded-by revisor.exemplo
uv run case-timeline-builder show 08700.003978/2026-95 --as-of 2026-06-30
uv run case-timeline-builder party-roles 08700.009531/2022-04         # papel de cada interessado e o documento que o prova
uv run case-timeline-builder docs --check                            # documentação gerada em dia?
```

**Build incremental.** Cada processo guarda, em `case_timeline_case_inputs`, a marca do build que o fez. A marca é um hash de tudo que a análise vê:
- o processo guardado: página, peças com o sha256 do arquivo, andamentos, interessados;
- o contexto: regras (`logic_hash`), dicionário, commit do código e extratores de texto.

Um processo com a mesma marca é pulado e conta em `cases_unchanged`. Código com mudanças não commitadas não tem identidade estável, então refaz todos. O resumo traz o estado do processo no dia do build; esse estado só muda na data de um fato registrado para depois, e a marca vale até esse dia (`valid_until`). A marca é gravada depois das linhas do processo: um build interrompido no meio refaz o processo na próxima vez. Na base de 10/12/2026, o build sem mudança leva 0,4 s, contra 9,9 s do build completo.

`to-fill` lista, para cada documento a ler: processo, variável, tipo de documento, número SEI, título, data e base da data, `public_url`, `local_file` (caminho do arquivo baixado, vazio se não baixado), `access_status` e o status do gatilho.

## Dicionários editáveis, participações e valores extraídos

Dois CSV em `dict/` (caminho em `config.toml`, `[paths] dict`), preenchíveis em planilha por quem não é técnico: `escritorios_de_direito.csv` e `consultorias_economicas.csv` (nome, apelidos, domínios de e-mail e pessoas conhecidas de cada um). Empresas e CNAEs **não** têm dicionário: as partes vêm da base (interessados do processo) e os CNAEs dos documentos. O carregador está em `case_timeline_builder.domain.dictionaries`, para qualquer etapa usar. Guia para quem preenche: [`dict/README.md`](../../dict/README.md). `case-timeline-builder dictionaries` confere os arquivos (erro com arquivo e linha) e um erro para o `build`.

O `build` também **lê o texto** dos documentos baixados (camada de texto do PDF com `pdftotext`, ou HTML; sem OCR e sem IA; cache por hash em `paths.cache/text`). Só são lidos os tipos de documento que fazem sentido para o perfil do caso e para o tipo de entidade: [extraction.md](extraction.md). Duas saídas:

- **Participações** (`participations`): onde uma entidade aparece (nome, apelido, pessoa do dicionário ou domínio de e-mail) em títulos, andamentos ou texto de peças. Cada linha traz o documento SEI, a página, o trecho, a força da evidência (`direto`; `indicio` para domínio ou andamento) e a **parte beneficiada**, ligada pelo menor trecho compartilhado (`mesmo_paragrafo`, `titulo`, `mesmo_documento`) ou `indeterminado`. "LCA com a FFU, com a Sports Media ou com ambas" é uma linha por parte. Filtros: `--entity` (nome ou apelido), `--party`, `--sei-document`, processo.
- **Observações** (`observations`): CNPJ (com dígito verificador), CNAE, OAB, valores em reais, processos e documentos SEI citados. Um valor **nunca é descartado por falta de dono**: sem parte provada, `subject` fica vazio e `candidates` lista as partes do menor trecho que cita alguma (linha, parágrafo, documento, ou as do processo). `--unattributed` lista só esses, para uma etapa posterior consolidar sem reler o documento.

`partes_interessadas` junta tudo por interessado: o **papel hipotético** que o tipo de caso sugere (requerente em AC, denunciante ou representada em conduta…), os CNAEs lidos nos documentos e ligados à parte e, à parte, `cnaes_candidatos`. `case_timeline_documents.text_status` diz, por documento, se o texto foi lido.

## Versões do dicionário: `case-timeline-builder dict`

Os CSV de `dict/` continuam sendo a única fonte que alguém edita. A base guarda **cada versão por comando**, com todos os arquivos em bytes, o hash e o que mudou nas entidades. Assim dá para saber qual dicionário gerou um resultado e recuperar um arquivo perdido.

| Comando | O que faz |
|---|---|
| `case-timeline-builder dict status` | a última versão e o que os CSV mudaram desde ela (`mudancas_nao_versionadas`: entidade, apelido, domínio ou pessoa incluídos ou removidos) |
| `case-timeline-builder dict version --autor ana --mensagem "acrescenta sócios"` | guarda os CSV atuais como nova versão; recusa se nada mudou ou se um CSV tem erro |
| `case-timeline-builder dict versions [--versao N]` | lista as versões ou as mudanças de uma delas, com a origem (`pessoa` ou `ia`) |
| `case-timeline-builder dict restore [--versao N] [--sobrescrever]` | reescreve os CSV de uma versão e confere o hash; não apaga edições ainda não versionadas sem `--sobrescrever` |
| `case-timeline-builder dict rebuild-history` | numa base sem versões (perdida ou nova), cada commit do git que tocou `dict/` vira uma versão, do mais antigo ao mais novo |
| `case-timeline-builder dict impact [--max-processos 200]` | para cada sugestão pendente em `dict/sugestoes.csv`, roda a análise do build com o dicionário acrescido e preenche quantas participações **novas** (entidade, documento e página que o dicionário atual não acha) ela criaria e em quantos processos, com exemplos; não grava nada na base. O que o dicionário atual já acha vem do último build, quando a marca do processo ainda vale; senão, de uma segunda análise |
| `case-timeline-builder dict apply` | aplica as decisões de `sugestoes.csv`: as aceitas entram no CSV certo, mudando só a linha da entidade; tudo ou nada, validado pelo carregador do build |
| `case-timeline-builder build --dictionary-version N` | roda o build com uma versão guardada em vez dos CSV atuais |

- **Tabelas próprias** (`dictionary_versions`, `dictionary_version_files`, `dictionary_changes`, versão em `dictionary_meta`), criadas **só** por `dict version`, `dict rebuild-history` e `build --dictionary-version`. Os comandos que só consultam (`status`, `versions`, `restore`) avisam que não há versões e não criam nada.
- **Ligação com o build sem mudar o esquema:** cada versão guarda `dictionaries_fingerprint`, o mesmo valor que o build grava em `case_timeline_builds.dictionaries_hash`. Um build e a versão que ele usou se juntam por esse valor.
- **O git continua sendo o histórico durável.** A versão guarda o commit e se `dict/` estava diferente dele (`git_dirty`). O comando nunca faz commit: versionar no git é `git add dict && git commit`. Com um remoto, a perda da máquina não leva o histórico.
- Uma renomeação aparece como remoção e inclusão. O motivo fica na mensagem da versão.

## Texto, posições e prova: `extract` e `mostrar`

Os textos extraídos ficam com os dados, em `<data>/textos` (`var/data/textos`). Cada arquivo tem no nome o sha256 da peça e o extrator que a leu, e vale enquanto os dois forem os mesmos. Um texto que ainda está no cache antigo (`var/cache/text`) é copiado na primeira leitura, sem ser extraído de novo.

Cada PDF tem duas camadas:
- **texto** (`pdftotext -layout`): é o que o build lê;
- **posições** (`pypdfium2`): os trechos de texto de cada página com a caixa de cada um. É a base para ler tabelas por linha e coluna e para mostrar uma prova.

| Comando | O que faz |
|---|---|
| `case-timeline-builder extract [processo]` | guarda texto e posições de toda peça baixada (pdf e html) que ainda não tem; só lê a base. Primeira vez: 1.407 peças em 2 min; depois, segundos |
| `case-timeline-builder mostrar protocol:N --pagina P --trecho "..." [--ocorrencia K]` | a caixa do trecho na página, em pontos a partir do canto superior esquerdo, e o tamanho da página; `situacao` diz `encontrado`, `nao_encontrado`, `sem_camada_de_texto`, `pagina_inexistente` ou `sem_pagina` (html) |
| `case-timeline-builder mostrar --conferir` | resolve todos os trechos gravados (participações e observações) e conta por origem e situação |

Uma prova é a peça, a página e o trecho. Ela é resolvida quando pedida, pela busca do próprio `pypdfium2` naquela página, e nada a mais é gravado. Os dois extratores quebram linhas e espaços de jeitos diferentes, então os espaços repetidos são ignorados na busca. Na base de 10/12/2026, 99,2% dos trechos em PDF com camada de texto resolvem. Os que não resolvem são nomes partidos entre linhas ou entre células de tabela.

O destaque desenhado numa imagem da página ainda não existe, porque pede uma dependência nova (Pillow). Por enquanto, a saída é a caixa em JSON.

## Validar padrões de leitura: `patterns`

`case-timeline-builder patterns [--divisao validacao/padroes/divisao.csv]` mede as hipóteses de leitura (cabeçalho e rodapé, timbrado, menção repetida por parte, zona de assinatura) separando os processos de **desenvolvimento**, já inspecionados, dos de **teste**, nunca inspecionados. Um processo que o CSV não lista é de teste. O relatório (JSON) traz o hash da divisão e o commit do código.

O comando **só lê** a base: abre o SQLite em modo leitura, não cria tabela e recusa uma base sem build. Lê todas as peças baixadas, não só as que o build usa, então o texto das que ainda não foram extraídas entra no cache (`var/cache/text`).

Os limiares estão no código (`extraction/running_lines.py`, `pattern_validation/hypotheses.py`): mudar um é um commit visível, nunca uma opção de linha de comando. O protocolo e os resultados estão em [validacao_de_padroes.md](../validacao_de_padroes.md).

## O que cada linha guarda (auditoria)

| Coluna | Significado |
|---|---|
| `variable`, `value` | variável e valor (`null` enquanto `a_preencher`) |
| `effective_date`, `date_basis` | data e em que ela se apoia: `documento`, `juntada`, `andamento`, `coleta` ou `incerta` (P-11) |
| `source_kind`, `source_ref`, `source_document_id`, `source_title` | de onde veio: tipo cadastral, `protocol:N` ou `movement:N`; o texto original |
| `document_kind` | tipo de documento dado pelo gatilho |
| `trigger_id`, `trigger_status`, `matched_text` | gatilho, se é `observado` (tem amostra real) ou `hipotese`, e o trecho exato que casou |
| `filled_by` | `case-timeline-builder` (metadados) ou quem registrou o valor |
| `invalidated_by`, `invalidated_at` | documento cancelado: a linha fica, marcada (P-10) |

A lógica completa de cada gatilho está em [triggers.md](triggers.md), os extratores e a escolha de documentos em [extraction.md](extraction.md), as premissas em [premises.md](premises.md), as variáveis e perfis em [variables.md](variables.md) (os três são gerados dos registros e conferidos por teste). Decisões e limites: [decisions.md](decisions.md). Amostras reais e como ampliá-las: [fixtures.md](fixtures.md).

## Tabelas (`case_timeline_*`)

Esquema relacional (chaves estrangeiras ligadas, `PRAGMA foreign_key_check` vazio). Tudo é **derivado** e refeito por processo a cada `build`, exceto `case_timeline_recorded_values`.

```
cases ─┬─ case_timeline_documents ────────┐ (todo documento do processo; situação da leitura do texto)
       ├─ case_timeline_parties ──────────┤ (interessados + partes que as provas citam, ex.: outorgantes)
       ├─ case_timeline_participations ───┘ quem (entidade/pessoa/OAB) · relação · papel · parte · documento ou andamento · página
       ├─ case_timeline_observations ── case_timeline_observation_candidates (dono possível quando não há dono provado)
       └─ case_timeline_entries (variáveis no tempo)        case_timeline_entities = foto dos dicionários
```

| Tabela | Papel |
|---|---|
| `case_timeline_documents` | cada documento do processo: número SEI, tipo, título, data e `text_status` (`ok`, `sem_camada_de_texto`, `formato_nao_suportado`, `ilegivel`, `nao_lido`): ausência de achado só vale para os `ok` |
| `case_timeline_parties` | partes do processo; `origin` (`interessado`, `outorgante`), `role` e `role_basis` (hipótese pelo tipo de caso) |
| `case_timeline_entities` | foto dos dicionários (escritórios e consultorias) usada pelas participações |
| `case_timeline_participations` | **relação provada por documento**: `relation` = `representacao` (advogados), `assessoria_economica` (autor do parecer) ou `mencao`; `role` (`outorgado`, `substabelecido`, `peca_da_parte`, `autor_do_parecer`, `citado`, `mencionado`); `party_name` + `party_basis` (`outorgante`, `titulo`, `mesmo_paragrafo`, `mesmo_documento`, `indeterminado`, `candidatas`); `document_ref` **ou** `movement_ref`; `referenced_process` e `applies_to_case` (substabelecimento de outro processo fica registrado e marcado como não aplicável) |
| `case_timeline_participation_candidates` | uma **menção** perto de várias partes que não prova nenhuma é **uma** linha em `case_timeline_participations` (`party_name` vazio, `party_basis = candidatas`), e as partes ficam aqui, uma por linha, com a base de cada uma. Antes, a menção virava uma linha por parte: no desenvolvimento, 668 linhas para 248 ocorrências; agora, 254. Representação e parecer continuam com uma linha por parte, porque provam para quem a entidade atua |
| `case_timeline_observations` + `_observation_candidates` | valores extraídos dos textos, com documento, página, trecho, dono provado (`subject_party`) e, sem dono, as partes candidatas |
| `case_timeline_entries` | variáveis no tempo; `advogados_e_escritorios` e `consultorias_economicas` vêm das participações provadas e apontam o documento |
| `case_timeline_recorded_values` | valores **registrados**; chave (processo, variável, `source_ref`); nunca tocada pelo `build` |
| `case_timeline_builds` | cada construção: `logic_hash`, `dictionaries_hash`, contagens |
| `case_timeline_checks` | a conferência automática do contexto: item (`evento` ou `observacao`) e sua chave, documento, página, verificação, `apoia` ou `alerta`, detalhe |
| `case_timeline_meta` | versão do esquema (14; o `user_version` do núcleo não muda) |

Perguntas prontas (views): `v_case_timeline_representation` (quem advogou para quem, com o documento), `v_case_timeline_economic_advice` (qual consultoria assessorou quem), `v_case_timeline_rite_signals` (tipo cadastral e sinais de rito/conversão/complexidade nos textos) e `v_case_timeline_participants` (todas as partes e participantes do processo). Exemplo:

```sql
SELECT party_name, entity_name, person_name, person_oab, sei_document_id, document_title
FROM v_case_timeline_representation WHERE case_number = '08700.003978/2026-95' AND applies_to_case = 1;
```

Ordem das verificações na construção (da mais barata e específica para a mais cara): tipo cadastral e título → gatilho só da fonte do registro, texto normalizado uma vez por registro → leitura de texto só dos tipos de documento que fazem sentido para o perfil → instrumentos (procuração e substabelecimento, lidos estruturalmente e não procurados de novo por nome) → busca por nome, apelido, pessoa e domínio, com "quem protocolou" (título) antes de "quem aparece perto" (parágrafo) e antes do documento inteiro. Palavra coletiva ("Requerentes") só amplia o vínculo em título, andamento e parágrafo, nunca no documento inteiro.

## Limites conhecidos

- **O tipo cadastral é o de agora.** O SEI não registra mudança de tipo nos andamentos; por isso `classe_processual`, `natureza` e `rito` vindos do tipo têm data de **coleta**. O histórico do rito vem das peças (`edital`, `despacho_conversao`, `despacho_sg`, `despacho_decisorio`), a registrar.
- **Gatilhos hipótese** (sem amostra real) existem e marcam toda linha que geram; ver `trigger_status`.
- **Sem OCR:** PDF digitalizado fica `sem_camada_de_texto`; nada é inferido dele.
- **CNAE/CNPJ por valor, não por consulta:** nenhum dado vem de fonte externa; sem texto lido o CNAE de uma parte fica vazio.
- **Rodadas de diligência (P-23)** não são agrupadas: cada ofício e questionário é uma linha. "Questionário <empresa>" pode ser a resposta, não o questionário enviado.
- A referência cita "despacho ordinário"; o único tipo de título parecido é `Despacho Ordinatório` (impulso do processo, sem variável). Para as representadas a referência aponta representação, despacho de instauração, nota técnica e despachos da SG.
