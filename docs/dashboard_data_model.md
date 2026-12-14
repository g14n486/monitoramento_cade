[Documentação](README.md) › [case-consolidation](case-consolidation/README.md) › Base para o painel

# Base de dados para o painel

Referência: o painel `~/Projects/monitoramento_cade_dashboard` (Vue 3, sql.js, ECharts), que lê um arquivo SQLite no navegador. Os números das telas atuais dele são em parte simulados: usamos só a lista de dados de que ele precisa, nunca os valores. Levantamento campo a campo: [levantamento_painel_e_base.md](levantamento_painel_e_base.md).

## De onde o painel lê (desde 14/12/2026)

A fonte é a base consolidada (`consolidado.sqlite3`), por views `painel_*`. Todas são chaveadas por `processo`, o número formatado do processo principal do caso. Os campos têm os nomes do registro de caso do painel (`mapCaseRecordToRow`).

| View | Uma linha por | Campos |
|---|---|---|
| `painel_caso` | caso | `classe`, `rito`, `data_autuacao`, `ano`, `situacao` e `situacao_basis`, `status` ("Encerrado", "Em tramitação" ou "Sem prova de encerramento": sem ele o painel mostra todo caso como em tramitação), `data_encerramento`, `duracao_dias`, `data_decisao` e `resultado` (o desfecho vigente de `caso_resultado`), `declarado_complexo`, `dee`, `processo_url`, `n_documentos`, `ultimo_andamento_em` e `ultimo_andamento_unidade` |
| `painel_caso_lista` | nome numa lista do caso | `lista` = `partes`, `escritorios` (representação), `consultorias` (assessoria econômica) ou `setores` (só o setor **declarado no edital**; os CNAEs das partes ficam em `processo_cnae`) |
| `painel_documento` | peça | `sei`, `titulo`, `tipo`, `categoria` (do tipo da peça, por `categoria_por_tipo_de_documento.csv`; nunca por palavras do título), `data`, `unidade` (aprovadora, senão redatora), `papel_do_autor`, `situacao_do_texto`, `documento_url`, `processo_origem` |
| `painel_andamento` | andamento real do portal | `data` e hora, `unidade`, `categoria`, `descricao`, peça citada. Sem as remessas entre unidades (ficam em `processo_andamento`) |
| `painel_evento` | fato datado que vale | tipo, data, atributo e valor, peça, página, trecho, força da prova. Sem os invalidados e sem o tipo cadastral datado no dia da coleta |
| `painel_etapa` | etapa da classe do caso | `etapa`, `orgao`, `descricao`, `alcancada_em`, `base` (`direto` ou `indicio`), peça e unidade |

Regras:

- **Desconhecido é `NULL`, nunca `0` nem falso** (P-20). `tem_terceiro_interessado` (nenhum papel diz "terceiro interessado" ainda), `status_prazo` e `no_prazo` (prazo legal não calculado) e `resumo` (nenhum resumo é escrito dos documentos) vêm `NULL` em todo caso. `duracao_dias` só existe com encerramento provado; `declarado_complexo` é `1` ou `NULL`.
- **Sem progresso estimado** (P-24). Etapa sem prova fica sem data; o painel não deve calcular "etapa X de N", percentual nem "faltam Y dias".
- **Andamentos são os reais.** O painel não precisa fabricá-los a partir das datas das peças.
- **Agregados só com o N.** Não há universo conhecido (a descoberta por período não rodou), então participação percentual e ranking não têm denominador.

## O arquivo publicado (contrato 2)

`case-consolidation publish` lê as views acima e grava o que o painel baixa. O destino é `[dashboard] archive` no
`config.toml`, relativo ao próprio arquivo de configuração; sem a seção, vai para `<data>/publicado/archive.db`.
`tools/atualizar_painel.sh` encadeia três passos e **nunca coleta**:

1. `case-timeline-builder build`;
2. `case-consolidation build`;
3. `case-consolidation publish`.

| Parte | Conteúdo | Por quê |
|---|---|---|
| `meta` | `contrato` = 2, `data_extracao` (última página lida pelo coletor), `publicado_em` | o painel mostra de quando é o dado |
| `report` | seções JSON na forma que o painel já lê (`base`, `universo`, `situacao_classe`, `prazos_analise`, `atuacao_filtros`, `reunioes`...) e `metodologia_contagem` | gráficos sem recálculo no navegador |
| `cases` | uma linha por caso; classe, rito, situação, status, complexo, parecer, terceiro e DEE **em colunas**; `record` JSON | os filtros não leem JSON; `record` só é lido nas linhas da página mostrada |
| `case_tags` | (tipo, nome, processo) para setor, escritório e consultoria | filtro por nome é busca exata na chave primária, não `instr` no JSON |
| `dossies/<id>.bin` | documentos, andamentos, etapas e fatos do caso, JSON em zlib, num arquivo por caso ao lado do banco | baixado só quando o dossiê abre |

### Como o arquivo é escrito

- Os dossiês são gravados primeiro, e um arquivo com os mesmos bytes não é regravado.
- O banco é escrito ao lado do destino, sem journal. Índice e `ANALYZE` vêm depois das linhas; em seguida `VACUUM` e modo `DELETE`, porque o sql.js não lê WAL. Por fim uma troca atômica (`os.replace`).
- Os dossiês de casos que saíram da publicação são removidos depois da troca.

### O que muda no texto publicado

O consolidado guarda tudo. No arquivo publicado, os andamentos perdem três coisas:

- o login de quem assinou ("Assinado Documento N (tipo) por login");
- o nome e o e-mail de quem recebeu acesso externo;
- qualquer outro e-mail, trocado por "[e-mail omitido]".

`reunioes.participantes` vai vazio. A escolha é reversível: está em `publication/text.py`.

### Indicadores

- Todos são contagens da base coletada, com o N; não há universo.
- `situacao_classe` usa `encerrado`, `em_tramitacao` e `sem_prova`.
- `prazos_analise` traz a duração só de casos com encerramento provado. Não há prazo legal nem taxa no prazo.
- O fator de alongamento só aparece com ao menos 5 casos de cada lado.

### Medições (base ampliada ×300: 3.000 casos, 1,5 milhão de andamentos)

| | Antes | Depois |
|---|---|---|
| Arquivo baixado na abertura | 84,5 MB (dossiês dentro do banco) | 17,6 MB; dossiês à parte, 67 MB, um por vez |
| Publicação | 20,4 s | 16,5 s (zlib nível 6; redação só em andamento com "@"); repetida sem mudança, nenhum dossiê regravado |
| Carga do painel (sql.js, node) | — | 115 ms; busca de casos 5–6 ms; contagem do recorte 20 ms; dossiê 51 ms |
| `painel_caso` | 629 ms | 11 ms (caso calculado numa passada, índices `ficha_documento (id_case, document_kind)` e `processo (id_case)`) |

## Painel

Em `monitoramento_cade_dashboard`, em teste de integração:

- os filtros usam as colunas e `case_tags`;
- os indicadores do recorte são contados (rota `case-totals`); saíram os fatores de escala;
- as etapas são as publicadas, sem "etapa X de N", percentual nem modelos por palavra-chave;
- os andamentos são os reais;
- conduta, mercado e pedidos da peça inicial aparecem como "Não lido";
- os pontos de atenção são só fatos registrados;
- duração e complexidade desconhecidas ficam "—".

`ARCHIVE_DB=public/data/archive.db npm test` roda todas as rotas sobre o arquivo publicado.

### Superado

As views `v_dash_*` do builder e `export_dashboard_data` foram a primeira tentativa, sobre a base de processamento. Saíram
em 14/12/2026: o builder apaga qualquer `v_dash_%` que encontre numa base antiga.

## Decisões de modelagem e desempenho (camada do builder)

- Uma tabela-resumo por processo evita recalcular, a cada consulta, o que o builder já decidiu; índices em `(rite, opened_on)` e `opened_on`.
- As agregações ficam em views, sem duplicar dado. Os planos (`EXPLAIN QUERY PLAN`) usam os índices de participações; numa cópia com ~7.400 processos e ~45 mil participações as views rodam em dezenas de milissegundos.
- A mediana usa `ROW_NUMBER()`/`COUNT() OVER`, sem extensões.
- Os prazos legais e os setores são tabelas de referência (`case_timeline_legal_deadlines`, `case_timeline_cnae_sections`) regravadas a cada `build` a partir de `dict/`; o prazo legal só entra com a norma que o fixa.

## Camadas analíticas (schema 11)

| Tabela | O que guarda | Limite honesto |
|---|---|---|
| `case_timeline_state_intervals` | classe, rito, complexidade e fase como intervalos `[valid_from, valid_to)`, gerados do próprio `state_as_of` (nunca uma segunda implementação da precedência); permite "quantos casos estavam no rito X em D" em SQL, com índice | testado contra `state_as_of` em cada data de evento e no dia anterior, também na base real |
| `case_timeline_party_companies` | a empresa da parte pela **raiz do CNPJ** (8 primeiros dígitos; matriz e filiais coincidem), só quando um CNPJ foi atribuído à parte e todos concordam | na base atual 28 de 153 partes têm raiz (18%; eram 5, 3%, antes de ler os instrumentos antes dos CNPJs). As demais são pessoas físicas (sem CNPJ), clubes cujo nome no texto difere do cadastrado e CNPJs em tabelas achatadas pelo PDF, onde nome e número se misturam e atribuir seria adivinhar. **Grupo econômico não é inferível por regra** e continua lacuna |
| `case_timeline_case_citations` | processos citados nos documentos de um caso, `relacionado` (o portal os lista) ou `citado`; sem autocitação | **um número citado não é precedente**: dizer que algo é precedente, e para quê, exige leitura |
| `case_timeline_topic_passages` | onde (documento, página) e quantas vezes um tópico analítico é discutido (`dict/termos_de_analise.csv`, hoje `mercado_relevante`); a evolução por mês e tipo de peça sai dela | localiza a discussão; **não lê autor nem posição**. Na base: 229 páginas em 78 documentos |
| `case_timeline_documents.author_role` | de onde vem a peça, pela unidade que a registrou no SEI: `externo` (protocolo: parte ou terceiro), `superintendencia_geral`, `tribunal`, `dee`, `procuradoria`, `apoio_administrativo`, `outro_orgao`, `desconhecido` | **não separa parte de terceiro** dentro do protocolo (761 documentos), o que pede ligar a peça a uma parte; unidade nova cai em `desconhecido`, nunca é adivinhada |
| `case_timeline_document_signatures` e a view `v_case_timeline_document_authorship` (esquema 15) | quem assinou cada peça, lido dos andamentos "Assinado Documento N (tipo) por login": unidade e papel de cada assinatura, na ordem; a primeira dá a unidade **redatora**, a última a **aprovadora**. Vai para `ficha_documento` (`signatures`, `drafting_unit`, `drafting_role`, `approving_unit`, `approving_role`) | 265 de 830 assinaturas vêm de unidade diferente da que registrou a peça (Despacho Ordinatório registrado pela DIAP e assinado pela CGAA11; Nota Técnica da CGAA assinada depois pela SG). Peça protocolada pela parte não tem assinatura no SEI |
| `case_timeline_citation_mentions` | **cada** vez que um documento escreve o número de outro processo: página, posição, se está em **nota de rodapé** (e qual), a classe do processo citado pelo rótulo do texto ("Ato de Concentração nº", "Processo Administrativo nº"…, ou herdada da enumeração), o trecho literal e, para nota, a frase que a chama | o rótulo não existe em 1 de cada 2 menções (`desconhecido`); notas só quando o texto extraído as traz (11 de 17 notas técnicas com chamadas) |
| `v_case_timeline_precedent_signals` | por par (processo citante, processo citado): menções, menções em nota (e em nota de nota técnica), documentos e tipos, menções em documentos de decisão, classe dos dois e se coincidem, se o portal os relaciona, se o citado está na base, quantos casos o citam, primeira data | **indício, não conclusão**: quem diz se é precedente é a leitura (`v_case_ai_citation_assessments`) |

`CHECK`s fechados (`cited_class`, `author_role`, `rite`, `case_class`, `closing_basis`) vêm das constantes de `event_vocabulary` e de `CLASS_TO_PROFILE`; um teste garante que o DDL e o vocabulário não se afastam.

Correção: as views de requerentes somavam linhas duplicadas pelo join com participações (um processo aparecia com 12 casos ordinários). As views saíram; o consolidado conta processos distintos.

### Debate do mercado relevante e jurisprudência

- **Feito**: as âncoras acima (onde, quando, em que tipo de peça). Já respondem "a discussão se concentra em quais peças e quando".
- **Não feito, de propósito**: a tese (dimensão de produto e geográfica, quem a defende, mudança de posição). É leitura: o caminho é uma variável nova no `case-timeline-ai-filler` com campos de texto livre (a conferência continuaria exigindo o trecho literal, e nada seria promovido sem pessoa). Os trechos reais são argumentos de autores diferentes (parte, terceiro, SG, voto): não cabem em lista fechada, e isso pede estender a validação de respostas. Falta também saber o autor de cada peça; hoje só há o tipo do documento.
- **Jurisprudência, por indícios**: `v_case_timeline_precedent_signals` reúne o que uma regra prova sobre cada citação (frequência, nota de rodapé de nota técnica, tipo do documento, classes, relação). O `case-timeline-ai-filler` monta um dossiê por citação e o modelo (via `case-timeline-ai-runner`) classifica a função (precedente de mérito ou procedimental, processo conexo, referência factual), a matéria e o uso; o resultado fica em `v_case_ai_citation_assessments`, como proposta conferida em código. As decisões do Tribunal como acervo próprio (outra coleta, com rede) continuam fora.
- **Adiados**: `build` incremental por `sha256`/`logic_hash` (só compensa com milhares de processos) e base de leitura separada (o arquivo publicado é o contrato).

