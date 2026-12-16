[Documentação](../README.md) › case-consolidation

# case-consolidation

Última etapa do pipeline. Lê a base de processamento (`cade.sqlite3`: tabelas do `case-timeline-builder` e do `case-ai-packs`) **só por SQL** e escreve `consolidado.sqlite3`: a base que o painel e os modelos consultam. Plano e motivos: [../plano_base_consolidada.md](../plano_base_consolidada.md).

```bash
uv run case-consolidation build        # refaz a base consolidada inteira, com as tabelas tela_* do painel, de forma atômica
tools/atualizar_painel.sh              # builder e consolidado em sequência; nunca coleta
```

A base fica onde `[consolidacao] base` diz (hoje `../data/consolidado.sqlite3`, pasta comum a este projeto e ao painel, que a lê
ali mesmo). Antes de substituir o arquivo, a versão anterior é copiada para `retratos` (`../data/retratos/`, cerca de 1 MB cada), para comparar o resultado de um método antigo com o novo. Os estágios e o que fica velho quando: [../estagios_da_base.md](../estagios_da_base.md).


**Páginas desta etapa**

- [Base de dados para o painel](../dashboard_data_model.md): o que o painel precisa, de onde vem cada dado e as tabelas da tela (contrato 3)
- [Levantamento: cobertura, linha do tempo e estrutura](../levantamento_painel_e_base.md): o que o painel (então `monitoramento_cade_dashboard`, hoje `dashboard/`) pede e o que mudar na base (14/12/2026)

## Três níveis e duas tabelas de origem

| Tabela | Uma linha por | O que guarda |
|---|---|---|
| `caso` | caso | classe, rito e complexidade vigentes, `natureza_operacao`, `phase`, **`situacao`** e `situacao_basis`, abertura, encerramento e `dias_ate_encerramento` (só com encerramento provado), `ultimo_andamento_em` e a unidade, `grouping_rule`. É o agregado das fichas dos documentos |
| `caso_rito_historico` (view) | documento que afirma um rito | data, rito, base (`convertido`, `adotado`, `pedido`) e `rito_anterior` no mesmo caso |
| `caso_rito_trajetoria` (view) | caso | rito pedido, inicial e atual, conversões e `trajetoria`: `manteve`, `mudou` (conversão, ou dois ritos adotados diferentes) ou `sem_prova` |
| `caso_resultado` (view) | decisão de um caso | cada decisão lida do **dispositivo** (despacho da SG: "Decido pela aprovação, sem restrições" ou "pela impugnação"; certidão de julgamento: o campo "Decisão:"), com `decisor` (`superintendencia_geral`, `tribunal`, os mesmos nomes do papel do autor), `resultado` (lista fechada; um valor novo entra primeiro em `OUTCOMES` do builder), `merito` (0 para embargos de declaração, que não substituem o mérito) e `ordem_desc` (entre as de mérito, 1 = a mais recente: o desfecho vigente). Título nunca dá resultado; sessão com pedido de vista não decide nada |
| `processo` | processo SEI | `id_sei_process`, `id_case`, se é o principal do caso, `natureza_operacao`, `url` (página no portal) |
| `parte` | parte de um processo | `party_name` como escrito, `party_key` (a mesma empresa em grafias diferentes: "TIM S A" e "Tim S.A." viram `tim`), `origin`, `role`, `cnpj_root` quando o texto liga um CNPJ a ela |
| `processo_cnae` (e a view `caso_cnae`) | CNAE de um processo | só o setor **declarado no Edital** ou com **dono provado** (a empresa que o texto liga ao CNAE); `origem`, `subject_party` (um `party_name` de `parte`), em quantos documentos foi lido, `cnae_divisao`, `cnae_secao` e o nome da seção |
| `processo_relacao` | vínculo entre processos | `related_process`, `relation_type` com a palavra da fonte (`restricted_appendix`, `document_moved`, `linked` do portal; `citado`, `relacionado` do texto), `fonte`, documento e página da citação, `related_in_base` |
| `ficha_documento` | documento (todos os coletados) | `id_case`, `id_sei_process`, `id_sei_document`, `document_type` (título no SEI), `document_kind`, data, autor da peça (`author_role`, pela unidade que registrou), quem assinou (`signatures`, `drafting_unit`/`drafting_role` = primeira assinatura, `approving_unit`/`approving_role` = última), `resultado` e `decisor` quando a peça decide, `text_status`, `text_extractor`, `pages`, `file_sha256`, `rito`, `complexidade`, `mercado_relevante`, `url` |
| `ficha_documento_processo_citado` | documento e processo citado | menções e menções em nota de rodapé |
| `participacao` | entidade ou advogado, relação e parte, num documento | escritório ou consultoria (`entity_kind`; vazio quando só o advogado é conhecido), `person_name` e `person_oab`, `relation` (`representacao` = atua pela parte, `assessoria_economica` = parecer para a parte, `mencao` = só citada), `party_name`, `candidatas` (menção perto de várias partes que não prova nenhuma: `party_name` vazio e as partes aqui, `"Parte A \| Parte B"`), `applies_to_case`, página, trecho e `id_execucao` |
| `caso_participacao` | entidade ou advogado, relação e parte, num caso | em quantos documentos e de que data a que data (só participações que valem para o caso) |
| `evidencia` | valor provado | documento, campo, valor, página, trecho, `origem` (o tipo de evento, `observacao:cnae`…), `id_execucao`, `item_chave` e **`conferencia`** (`nao_conferida`, `sem_alerta`, `com_alerta`, `confirmada`, `contestada`, `incerta`) com `conferida_por` |
| `execucao` | forma de obter | `regra` (build, com `git_commit`, `code_modified`, `logic_hash`, `dictionaries_hash`), `llm` (modelo exato, esforço, versão do runner, `git_commit` e `code_modified` do código que fez a pergunta, versão do prompt) ou `indefinido` (resposta de antes de o modelo ser registrado, só com o rótulo) |
| `conferencia` | leitura de um item extraído | quem leu (`metodo`: `contexto`, `modelo`, `pessoa`), `resultado` (`apoia`, `alerta`, `confirma`, `contesta`, `incerto`), `conferido_por` (a verificação, o modelo exato ou o revisor), trecho, `atual` (0: veredito sobre versão anterior do documento, guardado para registro) |
| `item_conferencia` (view) | item | a leitura que decide: pessoa acima de modelo acima da automática; no mesmo método, a mais grave |
| `alerta_tipo` | código de alerta | severidade, etapa (coleta, texto, processamento, conferencia, ia), descrição e **o que conferir** |
| `alerta_auditoria` | possível problema | código, severidade, caso, processo, documento, página, `item_chave`, detalhe e URL: por onde um agente de auditoria começa |
| `processo_andamento` | andamento do portal | ordem, data e hora, unidade, `categoria` (a palavra da coleta, em inglês), descrição, `protocolo_citado` e o `id_sei_document` dele quando foi coletado |
| `caso_evento` | fato datado de um caso | tipo, data, `base_da_data` (`documento`, `autuacao`, `coleta`), atributo, valor anterior e novo, fonte, peça, página, trecho, `forca_da_prova`, `estado_da_regra`, `invalidado_por`. Inclui a `autuacao` do processo principal (cabeçalho do portal). Os invalidados ficam, com quem os invalidou |
| `etapa_modelo`, `etapa_prova` | etapa de uma classe; o que a prova | lidas de `etapas_por_classe.csv` (editável): ordem, rito (vazio = todos), órgão, descrição; eventos (com valor exigido, como `instauracao=PA`) e tipos de peça (com papel do autor exigido, se houver) |
| `caso_etapa` (view) | etapa de um caso | `alcancada_em`, `base` (`direto` quando um evento prova; `indicio` quando só há peça do tipo), peça e unidade. Etapa sem prova fica sem data: não é "pendente" nem "próxima" (P-24) |
| `categoria_documento` | tipo de peça | a categoria, lida de `categoria_por_tipo_de_documento.csv` (editável) |
| `painel_caso`, `painel_caso_lista`, `painel_documento`, `painel_andamento`, `painel_evento`, `painel_etapa` (views) | o que um painel mostra | chaveadas pelo número formatado do processo principal (`processo`) e com os nomes de campo do painel. Ver [Base de dados para o painel](../dashboard_data_model.md) |
| `proposta_ia` | resposta de um produtor a um pacote | resposta, trecho, página, situação e a `execucao` que a produziu. Dois modelos que respondem o mesmo pacote são duas linhas, para comparar |

Regras da ficha:

- **A ficha diz só o que aquele documento afirma.** `rito` só está preenchido no documento que converte (`rito_basis = convertido`), adota (`adotado`) ou pede (`pedido`) o rito, nessa ordem de força; nos demais fica vazio. O rito vigente do caso está em `caso.rito`.
- **Entidades são linhas, nunca colunas.** Pode haver centenas de consultorias e escritórios; "a LCA participou?" é uma consulta: `SELECT * FROM caso_participacao WHERE entity_name = 'LCA Consultores'`. Só `representacao` e `assessoria_economica` dizem **para quem** a entidade atua; `mencao` é só citação. Participações de um documento que se refere a **outro** processo ficam em `participacao` (`applies_to_case = 0`) e não entram em `caso_participacao`. Participações vindas de andamentos (sem documento) ainda não entram.
- **CNAE sem dono não é setor.** Na base real, 421 de 555 CNAEs lidos não têm dono provado; ficam no processamento. O que está aqui é o setor declarado no Edital ou o CNAE que o texto liga a uma empresa.
- **`phase` e `situacao` são coisas diferentes.** `phase` só existe para a linha de instauração (PP, IA, PA: aberta até um arquivamento ou encerramento). Um ato de concentração não tem instauração, então `phase` fica vazia mesmo quando o caso acabou (trânsito em julgado). `situacao` vale para todo caso: `encerrado` (só trânsito em julgado ou arquivamento), `em_tramitacao` (fase aberta, ou `encerramento`: a SG encerrou a instrução e o caso foi ao Tribunal) ou vazia com `sem_prova`: sem prova de nenhum dos dois, não se chuta "aberto". Nesse caso o painel mostra o último andamento (`ultimo_andamento_em`).
- **Mercado relevante** é só um sinal de que o tema é discutido no documento (as páginas ficam em `evidencia`). Qual mercado o CADE adotou ainda não é lido.
- **Histórico** sai ordenando as fichas por `document_date`; para o rito, as duas views acima. O tipo cadastral registrado na coleta nunca entra no histórico: a data dele é a da coleta.
- **Relação não é incorporação.** `processo_relacao` diz só que dois processos se ligam, na palavra da fonte. Na base real, nenhum dos 15 vínculos do portal nem das 354 citações aponta para um processo coletado (`related_in_base = 0`), então ainda não há árvore.
- **Conferido não é o mesmo que sem alerta.** `sem_alerta` quer dizer que a leitura automática do contexto não achou problema; só `confirmada` diz que um modelo ou uma pessoa leu e concordou. Um valor que nenhuma etapa confere fica `nao_conferida`.
- **Alertas** (`alerta_auditoria`, vocabulário em `alerta_tipo`): `documento_sem_arquivo`, `texto_nao_extraido` (documento de tipo lido; os fora do escopo de leitura não são alerta), `regra_hipotese`, `contexto_alerta`, `conferencia_contestada`, `conferencia_incerta`, `modelos_divergem`, `proposta_desatualizada`, `oab_incompleta`, `rito_adotado_diferente_do_pedido`. Um valor confirmado ou contestado deixa de ser alertado pela leitura automática: vale a leitura que decide. Na base real: 374, 23, 0, 18, 0, 0, 0, 235, 2, 0.
- **Para um agente de auditoria:** o consolidado é refeito a cada build, então nada escrito nele dura. Um alerta é identificado entre builds por `(codigo, id_sei_process, id_sei_document, item_chave, page)`. O veredito sobre um item vai pelo caminho durável: resposta a um pacote `conferencia`, `import-answers` e, se uma pessoa concordar, `promote`. Alertas sem item (`documento_sem_arquivo`, `oab_incompleta`) ainda não têm estado de "resolvido": voltam a cada build até a causa ser corrigida.
- **Tabelas editáveis** (`etapas_por_classe.csv`, `categoria_por_tipo_de_documento.csv`, no pacote): uma linha inválida é recusada com o número da linha. `tests/test_vocabulary_between_packages.py` confere que cada evento, tipo de peça e papel citado existe no builder, e que todo tipo de peça do builder tem categoria.
- **URLs** são as que o portal deu na coleta. Não foi verificado se abrem sem o desafio de acesso.

## Leituras por documento e a ficha do processo

Quando a base de processamento tem leituras (`case_ai_readings`, do case-ai-packs), o `build` copia todas para `leitura` e marca como `vigente` a do método que `[leitura]` escolhe. Também enche `afirmacao`, `ato`, `parte_citada`, `representacao` (uma linha por entidade, casada com o dicionário por chave) e `leitura_processo_citado`, e carrega `regra_agregacao.csv` e `invariantes.csv`. Depois, monta pelas views a ficha do processo: `ficha_processo`, `ficha_lista`, `ficha_vinculo` e `ficha_observacao`. `dict/correcoes.csv` entra como afirmação humana, que vence qualquer leitura. `case-consolidation fichas` escreve um `ficha.md` por processo a partir da base (`[consolidacao] fichas`, padrão `<data>/fichas`). Sem leituras, essas tabelas ficam vazias e nada mais muda. Tabelas e views: [leitura_por_documento.md](../leitura_por_documento.md#o-consolidado).

## Provisório

- `grouping_rule = anexacao_provisoria` (decidido em 14/12/2026, a princípio): só a **anexação** junta processos. O processo anexado entra no caso do processo que o recebeu, e o recebedor é o principal; numa cadeia, o principal é o primeiro recebedor.
  - Apartados, documentos movidos e citações não juntam.
  - Só se juntam processos que estão na base.
  - A regra é pura e mora em `case_grouping.py`. `um_processo_por_caso_provisorio` continua disponível.
  - Efeito na base de 14/12/2026: nenhum. O único processo anexado (08700.006672/2020-03, no IA 08700.004588/2020-47) não foi coletado, e o outro par (08700.000271/2022-01) terminou desanexado.
- A ficha existe para os 1.571 documentos, inclusive os sem texto lido (`text_status`).

## RAG (cuidados já incorporados)

`id_sei_document` e a página são as chaves estáveis; `text_status`, `pages` e `file_sha256` dizem quais documentos um índice de busca não enxergaria, e `text_extractor` diz qual programa leu cada texto. Vetores não são gerados aqui: não há modelo de embedding escolhido, e enviar texto a um serviço é decisão do projeto. Quando houver, a tabela de vetores fica à parte, chaveada por documento, página, hash do texto, `text_extractor` e modelo de embedding.

## Contrato

Antes de ler, `contract.py` confere que `case_timeline_meta` está na versão 16 e `case_ai_meta` (se existir) na 5 ou na 6 (a 6 traz as leituras por documento; na 5 as tabelas de leitura ficam vazias); senão para com a instrução de qual comando rodar (`case-timeline-builder build` ou `case-ai-packs plan` migram a base). As versões e os tipos de evento copiados aqui são comparados com os do builder e do case-ai-packs por teste (`tests/test_consolidation.py`), porque a consolidação não importa o código deles.

Lê pelo nome: `cases`, `case_protocols`, `case_movements`, `related_cases`, `case_timeline_*`, `case_ai_proposals` e `case_ai_readings` com suas listas (opcionais). Nenhum código do builder ou do case-ai-packs é importado (conferido por `tests/test_package_boundaries.py`).
