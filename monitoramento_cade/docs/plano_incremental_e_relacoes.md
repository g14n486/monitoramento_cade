[Documentação](README.md) › Plano: base incremental e relações entre documentos

# Plano: base incremental e relações entre documentos

Escrito em 10/12/2026. O andamento de cada fase está no [plano de implementação](#plano-de-implementação-revisado-depois-da-validação-de-padrões), ao fim (fases 0 a 3 feitas, entre elas o build incremental). Os tempos e custos que justificam a ordem estão em [custos_e_tempos.md](custos_e_tempos.md). Cada passo começa por um teste que falha. Termina com `tools/check.sh` verde e com o dump das tabelas derivadas igual antes e depois, quando o passo não deve mudar resultado. Nenhum passo precisa da rede nem de modelo.

## Princípio: coletar tudo, amostrar na leitura

A coleta baixa todas as peças públicas. Quando se procura um tipo de informação, a leitura (regra ou IA) se limita aos tipos de peça e à amostra que fazem sentido para aquela pergunta. Assim uma pergunta nova não exige coletar de novo.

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

  Por isso nenhum processo deixa de ser consultado de vez; o intervalo cresce com o tempo desde o último andamento. **Decidido em 10/12/2026:** por enquanto, um intervalo único de 30 dias (`collection.case_page_refresh_days`, já implementado; dados em [sei_portal.md](sei_portal.md#quando-consultar-de-novo-a-página-de-um-processo)). As faixas abaixo ficam como alternativa:

  | Último andamento | Intervalo |
  |---|---|
  | menos de 30 dias | 24 h |
  | menos de 1 ano | 7 dias |
  | mais de 1 ano | 30 dias |

  **Refinamento por prazos da Lei nº 12.529/2011 (16/12/2026):** em vez de espaçar apenas pela data do último andamento, a fila de consulta e a ordem de download de PDFs podem ser priorizadas pelos marcos legais de transição — em especial a janela de 15 dias para recurso/avocação após aprovação de AC pela SG (art. 65), os 30 dias de manifestação pós-impugnação (art. 58), os tetos de 240/300/330 dias em AC (art. 88, §§ 2º e 9º), os 30 dias do PP (art. 66, § 3º), os 10 dias úteis pós-encerramento do IA (art. 67) e a janela pós-instrução do PA (arts. 73–77). O detalhamento completo e os limites legais (como o veto ao art. 64 e a proibição de presumir arquivamento por decurso de prazo) estão em [plano_fichas_leitura_por_documento.md](plano_fichas_leitura_por_documento.md#574-priorização-da-coleta-no-sei-pelos-prazos-legais).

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
- **Painel:** `case-consolidation publish` (feito em 14/12/2026; substituído em 15/12/2026 pelas tabelas `tela_*` na própria base).
- **Candidatos a dono:** procurados só para os tipos que precisam de dono (CNAE, CNPJ, OAB). Hoje são 26.440 linhas, a maior parte para citações, e só uma view as lê.

## Usos ainda em aberto

- **`valor_monetario`** (353 observações, 205 valores distintos) **continua sendo extraído**, sem uso por enquanto. Usos possíveis, quando decidirmos:
  - valor da operação nos ACs (o painel tem o bloco "natureza da operação");
  - multas e contribuições nos acordos;
  - faturamento para os critérios de notificação.

  O contexto de cada valor já fica guardado, então a classificação pode vir depois, por uma pergunta de lacuna ("este valor é: valor_da_operacao, faturamento, multa, contribuicao, outro").
- **274 linhas "a preencher"** de Ofício, Questionário e Publicação no DOU. Todos públicos; 163 já baixados e nunca lidos, 111 pulados pela coleta. **Decidido em 10/12/2026:** coletar tudo (`skip_document_types = []`). Falta:
  - uma regra para o modelo do ofício do SEI (destinatário, assunto, prazo);
  - uma variável "participantes do teste de mercado", porque os questionários abertos são respostas de terceiros, não perguntas do CADE (confirmar em todos);
  - localizar o trecho do CADE dentro da página do DOU, que traz atos de outros órgãos.
- **288 linhas de `resultado`** em certidões já lidas esperam a IA ou uma pessoa. Uma pergunta de lacuna de resultado, no formato da de rito, cobriria essas linhas.

## Plano de implementação (revisado depois da validação de padrões)

A [validação de padrões](validacao_de_padroes.md) mudou três coisas neste plano:
- **Tabelas:** a regra é o rótulo estrutural mais próximo (célula mesclada **ou** título acima da tabela), localizado pela seção do formulário. As bordas são um dos sinais, não a regra. A seção "Tabela de CNAE pela geometria", acima, vale como exemplo de um dos layouts.
- **Formatos de CNAE:** aceitar as variantes, conferidas na tabela oficial do IBGE.
- **Dicionário:** é a fonte principal de sobreajuste. Entidades novas vêm de sinais estruturais, como sugestões para aprovação.

Cada fase termina com `tools/check.sh` verde. Quando a fase não deve mudar resultado, termina também com o dump igual. Quando deve mudar, os números entram na validação.

| Fase | O quê | Por que nesta ordem | Pronto quando |
|---|---|---|---|
| 0 ✅ | **Comando de validação de padrões** (feito em 10/12/2026: `case-timeline-builder patterns`; H3 foi refutada na forma por bordas, e a forma revista entra com a fase 5, sobre as posições da fase 1): separação fixa desenvolvimento/teste por processo, gravada em `validacao/`; verificações sem rótulo (dígito verificador, código oficial, um nome por grupo, sinais que concordam) rodadas sobre a base inteira | tudo o que vem depois é medido por ele | os quatro testes desta rodada reproduzidos por comando |
| 1 ✅ | **Texto guardado com posições** (`var/data/textos/`: o texto do `pdftotext` continua sendo o texto do build; ao lado dele, os trechos de texto do `pypdfium2` com a caixa de cada um, por página; comando `extract`). **Prova padronizada:** arquivo, página e trecho, resolvidos para a caixa na página pela busca do próprio `pypdfium2`; comando `mostrar` (JSON com a caixa; o destaque em imagem fica para depois, pois pede uma dependência nova). Sem a tabela `document_extractions`: o nome do arquivo (sha256 e extrator) já indexa o depósito, e uma tabela nova obrigaria a migrar a base real | regras, tabelas e IA passam a apontar para o lugar exato | (critério revisto em 10/12/2026, antes do código: o original, "não perde nada em relação ao `pdftotext`", não pode passar, pois são dois extratores que quebram o texto de jeitos diferentes) (a) o build dá o mesmo resultado (dump idêntico, md5 `afd91e96…`); (b) nenhum texto já extraído é extraído de novo ao mudar de lugar (teste); (c) das participações e observações com trecho em PDF com camada de texto, ≥ 90% resolvem para uma caixa; as falhas são contadas por motivo (sem camada de texto, não achado). **Resultado (10/12/2026, na cópia):** (a) dump idêntico; (b) zero chamadas ao `pdftotext` ao adotar os 735 textos do cache antigo e ao rodar `extract` de novo; (c) 4.050 de 4.083 trechos (99,2%) resolvem; os 33 que não resolvem são nomes partidos entre linhas ou células de tabela |
| 2 ✅ | **Build incremental** e `dict impact` sem análise dupla | barato e independente | mudar uma peça, uma regra ou o dicionário refaz só o processo afetado. **Feito em 10/12/2026:** testado (peça, dicionário, código, árvore suja, `--full`, data de validade); na cópia, 9,9 s → 0,4 s sem mudança e dump idêntico; `dict impact` com os mesmos números e 18,6 s → 10,7 s |
| 3 ✅ | **Validadores:** dígito verificador do CNPJ e do processo; tabela oficial da CNAE, guardada no repositório com data e fonte; variantes de formato do CNAE | maior ganho de precisão pelo menor custo | as variantes do processo 6 aceitas e o código inexistente marcado. **Feito em 10/12/2026:** o CNPJ já conferia o dígito; o NUP passa a conferir (nota `formato.digito_verificador`); três grafias de CNAE vistas no desenvolvimento entram no extrator `cnae_variante` (+18 leituras no desenvolvimento, +1 no teste); a divisão inexistente é marcada. A tabela oficial de subclasses entrou em 10/12/2026 (`dict/cnae_subclasses.csv`, API do IBGE; nota `formato.cnae_inexistente`) |
| 4 ◐ | **Estrutura da página:** cabeçalho e rodapé (H1), timbrado como autoria, bloco de assinatura por tipo de peça (H4), uma linha por ocorrência com lista de candidatas (H2) | reduz as menções e cria fontes de entidade sem dicionário | menções do desenvolvimento caem de 668 para a ordem de 20 documentos; sugestões de entidade a partir de timbrado e assinatura. **Feito em 10/12/2026 (H2):** uma linha por ocorrência, com as candidatas em `case_timeline_participation_candidates` e em `participacao.candidatas` no consolidado; menções do desenvolvimento 668 → 254 linhas (248 ocorrências), nada mais muda no dump. **Falta:** cabeçalho, rodapé, timbrado e assinatura, que são regras aprendidas: nesta fase só **rotulam** ou **juntam** (um fato por documento, com as páginas), nunca descartam; descartar espera a amostra da fase 7 |
| 5 | **Tabelas:** localizar pela seção do formulário; dono pelo rótulo estrutural mais próximo; o que não fechar vai para a IA já como tabela | precisa das posições (1) e dos validadores (3) | a verificação sem rótulo passa nos dois layouts conhecidos **e** num conjunto novo de ACs |
| 6 ◐ | **Coleta sem repetição:** janelas antigas, consulta espaçada pela atividade, arquivo idêntico gravado uma vez | independente; pede decisão sobre os intervalos | nenhuma janela antiga buscada de novo numa segunda execução. **Feito em 10/12/2026:** janelas assentadas (`collection.search_window_settled_days = 30`), testado com o portal falso; a página do processo já usa o intervalo único de 30 dias. **Não feito, de propósito:** gravar uma vez o arquivo idêntico. Na base, 705 arquivos para 697 conteúdos distintos: 8 repetidos não pagam mudar o leiaute dos dados reais |
| 7 | **Amostra de teste maior:** coletar um conjunto estratificado (tipos de processo × anos), dentro do limite do portal | as fases 4 e 5 só se fecham com dados que não vimos | lista da amostra gravada **antes** de rodar as regras nela |
| 8 | **IA por fato:** relação da consultoria, relação do documento citado, tabelas que sobraram; protocolo 4 contra o 1 no mesmo gabarito | recebe a evidência já reduzida e localizada | protocolo 4 medido; custo real comparado com [custos_e_tempos.md](custos_e_tempos.md) |
| 9 ◐ | **Busca mais rápida e pendências** (passos 4 e 6 acima) | otimização sem mudança de resultado | dump igual. **Feito em 10/12/2026:** `PRAGMA optimize` ao fim do build (estatísticas do planejador: 64 entradas na cópia); relógio e saída JSON únicos em `run_toolkit` (`clock.utc_now_iso`, `json_output.emit_json`), no lugar de 6 cópias de `_now` e 2 de `_emit`; dump igual (`724357bf…`). **Falta:** pacote `cli/`, `dashboard export`, regex mais rápida e candidatas só para CNAE, CNPJ e OAB (esta muda o resultado) |

Decisões ainda abertas:
- os intervalos da fase 6;
- as 274 linhas de Ofício, Questionário e DOU;
- o tamanho da amostra da fase 7, que depende do tempo de coleta (~900 peças por dia).
