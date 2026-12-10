[Documentação](README.md) › Plano: base incremental e relações entre documentos

# Plano: base incremental e relações entre documentos

Escrito em 10/12/2026. **Nada daqui está implementado.** Os tempos e custos que justificam a ordem estão em [custos_e_tempos.md](custos_e_tempos.md). Cada passo começa por um teste que falha. Termina com `tools/check.sh` verde e com o dump das tabelas derivadas igual antes e depois, quando o passo não deve mudar resultado. Nenhum passo precisa da rede nem de modelo.

## Princípio: nada é refeito sem motivo registrado

Cada etapa grava, ao lado do que produziu, a chave que diz quando aquilo ficou velho ([estagios_da_base.md](estagios_da_base.md)). O plano fecha os três lugares onde isso ainda não vale:
- a busca por janelas da coleta;
- a página dos processos parados;
- o build.

## Passo 1. Textos guardados como os documentos

- **Onde ficam:** `var/data/textos/<sha256 do arquivo>/<id do extrator>/`, fora do cache, junto dos dados. O conteúdo de cada pasta:
  - `paginas.json`: o texto por página, como hoje;
  - `normalizado.json`: o texto já preparado para busca (`normalize_for_matching`). Hoje esse passo é refeito a cada build e custa 0,7 s em 10 processos;
  - `imagens/`: as figuras de cada página, extraídas pelo `pypdfium2`, que já é dependência. É a entrada do OCR ([tarefa_ocr.md](tarefa_ocr.md)).
- **Chave por conteúdo.** Um arquivo repetido (8 hoje) é extraído uma vez só.
- **Registro no banco:** tabela `document_extractions`, com (`sha256`, `extractor`, `status`, `page_count`, `chars`, `image_count`, `path`, `extracted_at`). O build pergunta ao banco o que já foi extraído, sem abrir arquivo, e o consolidado pode mostrar a cobertura.
- **Comando `case-timeline-builder extract`:** extrai **todas** as peças baixadas, não só as que o perfil lê hoje. Hoje 701 não têm texto. Leva ~16 s para a base atual e dispensa extrair de novo quando o escopo de leitura mudar.
- **Migração:** os 2.071 textos do cache atual são movidos, não extraídos de novo, porque a chave é a mesma. Mudar o extrator (versão do `pdftotext`, opções) cria outra pasta ao lado; as antigas ficam para comparação até um `extract --prune`.
- **Tabelas:** ficam fora deste passo. Detectar tabelas pede uma biblioteca nova, e o `-layout` já mantém as colunas alinhadas no texto.

## Passo 2. Build incremental

- **Marca de entrada por processo:** gravada em `case_timeline_case_inputs`. É um hash de:
  - o `sha256` da página do processo;
  - a lista (peça, `sha256`, extrator);
  - `logic_hash`, `dictionaries_hash` e o commit do código (árvore suja conta como mudança).
- **Pular:** o processo com marca igual à do último build é pulado e conta em `cases_skipped`, que já existe. `build --full` refaz todos.
- **Teste principal:** mudar um byte de uma peça, uma regra ou o dicionário faz o processo ser refeito.
- **`dict impact`:** reaproveita a análise de base do build em vez de analisar cada processo duas vezes.

## Passo 3. Coleta: não repetir o que já se sabe

- **Janelas de busca antigas.** Hoje a marca de "janela concluída" vale só dentro de uma execução, e cada execução refaz todas as janelas. A mudança: uma janela concluída cujo fim ficou **mais de 30 dias antes** da data em que foi buscada não é buscada de novo. Peças novas de processos antigos ganham data nova e caem na janela atual, então a janela antiga não muda. `--revisit` força a busca.
- **Página do processo, espaçada pela atividade.** Encerrar o processo **não** garante que ele parou:
  - o AC 08700.000726/2021-08 transitou em julgado em 2022 e teve andamento em 27/10/2026;
  - o PA 08700.009531/2022-04 foi encerrado em 2025 e teve andamento em 29/10/2026.

  Por isso nenhum processo deixa de ser consultado de vez; o intervalo cresce com o tempo desde o último andamento. Os valores ficam em `config.toml` e ainda **pedem confirmação**:

  | Último andamento | Intervalo |
  |---|---|
  | menos de 30 dias | 24 h |
  | menos de 1 ano | 7 dias |
  | mais de 1 ano | 30 dias |

- **Peças:** já não são baixadas de novo (`_is_already_stored`). A mudança é não gravar outra vez um arquivo idêntico a outro já guardado: confere o `sha256` antes de mover para o lugar final.

## Passo 4. Busca de texto mais rápida

As regex ocupam ~70% do build.
- **Partes:** uma regex com todos os nomes do processo, numa passada só, em vez de uma por parte. Nomes contidos em outros (por exemplo "Empresa A" e "Empresa A Participações") são conferidos depois, no trecho achado. Ganho estimado: 2 a 3 s em 10 processos.
- **Termos do dicionário por página** (`_matches`, 1,5 s): uma alternância por entidade.
- **Texto normalizado lido do passo 1**, em vez de normalizar de novo.

Teste de cada mudança: dump das tabelas idêntico.

## Passo 5. Relação do documento SEI citado com o processo

Hoje `documento_sei_citado` gera 1.512 observações (684 pares processo-documento), e nada depois as lê. A relação é decidida em duas camadas.

**5a. Sem IA (cruzamento).** O número citado é procurado em `case_protocols.sei_document_id`:

| Resultado | Hoje | Relação gravada |
|---|---|---|
| peça do próprio processo | 336 pares | `peca_deste_processo`, com o tipo e o título da peça |
| peça de outro processo da base | 0 (cresce com a base) | `peca_de_outro_processo`, com o número do processo |
| fora da base | 348 pares | vai para a pergunta 5b |

Quando o mesmo parágrafo traz um número de processo (`processo_citado`), o par fica registrado como pista ao lado da citação. A pista não decide nada.

**5b. Pergunta de lacuna `relacao_documento_citado`.** Um item por (processo, documento citado) com os melhores trechos (ver 5c), segmentos numerados, opções fechadas, `nao_afirma` e o trecho como prova.

| Campo | Opções | Para quê |
|---|---|---|
| `relacao` | `peca_deste_processo`, `jurisprudencia`, `caso_relacionado`, `referencia_factual`, `nao_afirma` | o que o documento citado é para este processo |
| `tipo_de_relacao` (só com `caso_relacionado`) | `processo_de_origem` (o caso que gerou este: AC que virou APAC, representação que virou PA), `apartado_ou_desmembramento`, `acordo_vinculado` (TCC, ACC), `recurso_ou_impugnacao`, `mesmas_partes_ou_mercado`, `outro` | qual o vínculo |
| `funcao` (só com `jurisprudencia`) | `precedente_de_merito`, `precedente_procedimental` | as mesmas opções da pergunta de jurisprudência, para que as duas se comparem |
| `tipo_do_documento` | `voto`, `parecer`, `nota_tecnica`, `despacho`, `peticao`, `outro`, `nao_afirma` | o que foi citado |
| `processo` | um número de processo que **aparece no trecho**, ou vazio | a âncora confere que o número está no texto |

O que a resposta produz:
- `caso_relacionado` e `jurisprudencia` viram **propostas** em `case_ai_proposals`, sem status novo. Promovida por pessoa, uma resposta com processo vai para `related_cases`, que já existe no núcleo.
- `peca_deste_processo` vinda da IA marca uma peça citada que a coleta não tem (restrita ou não listada). É um sinal de lacuna da coleta.
- Custo estimado: 348 pacotes na base atual, ~US$ 0,35 com Haiku ([custos_e_tempos.md](custos_e_tempos.md)). Rodar é decisão do dono.
- Validação: entra nos protocolos 1/2/3, no `gold-template` e no `score-gold` como as outras perguntas de lacuna ([metodologia_ia_lacunas.md](metodologia_ia_lacunas.md)).

## Passo 5c. A unidade da pergunta é o fato, não a ocorrência

Hoje cada pergunta de lacuna é feita por ocorrência no texto. Medido na base (10/12/2026):

| Pergunta | Itens hoje | O que se quer saber | Unidade proposta | Pacotes |
|---|---|---|---|---|
| Dono do CNAE | 467 códigos sem dono | de quem é cada código | **uma tabela por página**: os 467 estão em só 35 páginas (até 28 códigos numa página) | 35 |
| Papel da consultoria | 230 menções (página × documento) | quem contratou a consultoria no caso | **um pacote por (processo, consultoria)**: as 230 são de só 4 pares, e 2 já têm autoria provada pelo título | 2 a 4 |
| Documento SEI citado | 1.512 menções | o que o documento é para o caso | um pacote por (processo, documento citado), com os melhores trechos | 348 |

**CNAE em tabela.** A página vai uma vez só. Cada código é uma linha numerada com dois espaços: `parte` (opções: as partes do processo, `outra_empresa`, `nao_afirma`) e `papel`. O esquema da resposta é a lista de linhas, uma por código, e a âncora confere que o código está na linha. Antes da IA vêm três filtros:
- (a) um código cujo dono já foi provado no mesmo processo não é perguntado de novo;
- (b) quando o bloco da tabela tem o nome de uma parte no cabeçalho, a regra decide sem modelo;
- (c) uma página com mais de 15 códigos é dividida em blocos da tabela, nunca em códigos soltos.

Teste de qualidade: perguntar código a código contra perguntar a tabela inteira, no mesmo gabarito (protocolo 4).

**Tabela de CNAE pela geometria, antes de qualquer modelo (protótipo de 10/12/2026, não commitado).** No Formulário de Notificação do AC 08700.003978/2026-95 (`protocol:0865040`), a tabela "Empresa | CNAE" tem três armadilhas para o texto corrido:
- **Nome no meio do grupo:** a célula da empresa é mesclada e o nome fica centralizado. "Fundação Telefônica" aparece na linha do segundo de seus três códigos.
- **Nome quebrado:** um nome longo ocupa 8 linhas, intercaladas com os códigos.
- **Tabela que atravessa páginas:** a página seguinte começa com códigos sem nome (página 15).

Um modelo lendo o texto do `pdftotext` tende a ligar cada código ao nome mais próximo e erra nas bordas dos grupos. Ladrilhos que cortam no meio de um grupo pioram isso.

O PDF tem a resposta exata: as **bordas das células** da coluna da empresa. Lidas com o `pypdfium2` (já é dependência), as bordas da página 19 (y = 71, 194, 253, 297, 742) separam exatamente os grupos:
- 4 códigos que continuam a empresa da página anterior;
- Fundação Telefônica, 3 códigos;
- Innoweb, 2 códigos;
- Telefônica International Wholesale, 20 códigos.

Só o centro do nome não basta: um nome alinhado com uma linha fica "centrado" tanto num grupo de 1 linha quanto num de 3, e um terço das linhas das páginas 14 a 22 ficou ambíguo por esse critério. A ordem é:
1. **Bordas.** Decidem sem modelo.
2. **Grupo que continua da página anterior:** herda a empresa.
3. **O que sobrar (tabela sem bordas, texto corrido):** vai para a IA com a tabela já reconstruída (empresa da célula e códigos da célula), nunca como texto solto.

**Menos menções, medido em 10/12/2026.** Há 668 linhas de menção. Agregando:

| Nível | Linhas |
|---|---|
| sem repetir por parte | 246 |
| por página | 222 |
| por documento | 20 |
| por relação | 5 |

Três causas:
- **Uma linha por parte candidata.** Uma menção sem dono provado vira uma linha para cada parte do documento: no Formulário de Notificação, 7 ocorrências viraram 184 linhas (28 partes). A correção: uma linha por ocorrência, com a lista de candidatas, como já se faz nas observações.
- **Rodapé repetido.** "LCA – Consultoria Econômica 11" aparece em 96 páginas do mesmo anexo. Uma linha que se repete na mesma posição (cabeçalho ou rodapé, ignorando o número da página) vira **um** fato do documento: papel timbrado, que é prova forte de autoria, decidida por regra.
- **Lugar no documento, por tipo de peça.** Cada par (tipo de entidade, tipo de peça) diz onde está a prova e o que uma menção fora dali significa:

  | Peça | Onde procurar | O que a menção ali significa |
  |---|---|---|
  | procuração, substabelecimento | cláusulas (já é regra) | representação |
  | Formulário de Notificação | seção de representantes e contatos | representação da notificante |
  | parecer ou estudo juntado (anexo) | capa, cabeçalho ou rodapé, assinatura | autoria do estudo |
  | petição | bloco de assinatura; "estudo/parecer da X" no corpo | quem representa a parte; a parte apresenta o estudo |
  | lista de presença | nome e a quem representa | reunião com o CADE |
  | nota técnica, parecer, voto e despacho do CADE | qualquer lugar | citada pelo CADE, nunca contratação |

  Menção fora desses lugares fica como menção, sem pergunta, quando a relação já foi provada por um lugar forte.

**Consultoria por relação.** Menção não é contratação: a maior parte das 230 está em anexos (160) e petições (58), que citam estudos. A pergunta passa a ser uma só por (processo, consultoria):
1. **Sem IA:** se o título já prova a autoria (parecer juntado pela parte), não há pergunta.
2. **Uma pergunta, os melhores trechos:** os trechos são ordenados por força da evidência:
   - página de assinatura ou de rosto do estudo;
   - "elaborado por", "parecer econômico", "contratada por";
   - documento do tipo parecer, estudo ou petição da parte.

   Vão até 6 trechos, de documentos diferentes. A pergunta: "a consultoria foi contratada por uma parte? qual? (`contratada_por_parte`, `citada_como_referencia`, `contratada_pelo_cade`, `nao_afirma`)".
3. **Escalada:** só se a resposta for `nao_afirma`, vai o lote seguinte de trechos. Uma resposta decidida encerra a relação.

A mesma regra vale para o documento citado: 684 pares, não 1.512 menções, e só os 348 fora da base.

**Contextos sem sobreposição (medido em 10/12/2026, sem modelo).** Hoje cada item leva a sua janela de trechos, e janelas vizinhas se repetem:

| | Um item por pacote (hoje) | Janelas que se tocam fundidas | Observação |
|---|---|---|---|
| CNAE | 467 pacotes, 354 mil caracteres | 11 blocos, 64 mil caracteres (−82%) | um bloco junta 291 códigos: uma tabela longa encadeia as janelas |
| Consultoria | 230 pacotes, 265 mil caracteres | 46 blocos, 124 mil caracteres (−53%) | a unidade certa é a relação (4 pares), não o bloco |

Fundir sem limite gera blocos grandes demais. Por isso o CNAE usa **ladrilhos**: o texto é cortado em pedaços disjuntos, com no máximo 15 itens cada. As bordas caem entre blocos da tabela ou entre parágrafos, e cada trecho vai uma vez só. A consultoria e o documento citado usam a **lista de trechos por relação**. Os dois formatos entram como protocolo 4 e são comparados com o protocolo 1 (um item por pacote) no mesmo gabarito, mudando só isto.

**Efeito esperado.** Em vez de 697 pacotes (CNAE + consultoria), seriam cerca de 40. Isso tira também o custo fixo de cada chamada, ~2.400 tokens de instruções. Os números entram em [custos_e_tempos.md](custos_e_tempos.md) quando forem medidos.

## Passo 6. O que ficou da rodada anterior

- **Estatísticas do planejador:** `PRAGMA optimize` ao fim do build e da coleta.
- **Comandos do builder:** num pacote `cli/` (`cli.py` e `dictionary_cli.py` hoje).
- **Funções repetidas:** `_now` (4 cópias) e `_emit` (2) vão para o `run-toolkit`.
- **Painel:** comando `dashboard export` sobre `export_dashboard_data`.
- **Candidatos a dono:** procurados só para os tipos que precisam de dono (CNAE, CNPJ, OAB). Hoje são 26.440 linhas, a maior parte para citações, e só uma view as lê.

## Usos ainda em aberto

- **`valor_monetario`** (353 observações, 205 valores distintos) **continua sendo extraído**, sem uso por enquanto. Usos possíveis, quando decidirmos:
  - valor da operação nos ACs (o painel tem o bloco "natureza da operação");
  - multas e contribuições nos acordos;
  - faturamento para os critérios de notificação.

  O contexto de cada valor já fica guardado, então a classificação pode vir depois, por uma pergunta de lacuna ("este valor é: valor_da_operacao, faturamento, multa, contribuicao, outro").
- **274 linhas "a preencher"** de diligências e publicações esperam Ofício, Questionário e Publicação no DOU, tipos que a coleta pula (`skip_document_types`). Nunca serão preenchidas. Falta decidir entre duas saídas:
  - preencher pelo título e pela data do andamento;
  - marcar como fora do escopo da coleta.
- **288 linhas de `resultado`** em certidões já lidas esperam a IA ou uma pessoa. Uma pergunta de lacuna de resultado, no formato da de rito, cobriria essas linhas.

## Ordem

Passo 1 → 2 → 3 → 4 → 5 → 6, porque cada passo usa o anterior:
- o build incremental (2) usa o registro de extração (1);
- a busca mais rápida (4) lê o texto normalizado de (1);
- a pergunta (5) se mede com a validação que já existe.
