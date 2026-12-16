[Documentação](README.md) › [case-consolidation](case-consolidation/README.md) › Levantamento: base consolidada e painel

# Levantamento: estrutura da base consolidada, cobertura e a linha do tempo do painel

> **Registro de 14/12/2026, superado em parte.** O passo `publish` proposto aqui foi feito e substituído em 15/12/2026 pelas tabelas `tela_*` na própria base consolidada. O estado atual está na [base de dados para o painel](dashboard_data_model.md).

Levantamento de 14/12/2026, medido na base viva (`var/data/cade.sqlite3` e `var/data/consolidado.sqlite3`, esquema 16) e no código do painel (`~/Projects/monitoramento_cade_dashboard`). Ele responde a três perguntas:

1. Como está a cobertura?
2. A base consegue alimentar a linha do tempo do dossiê, como o painel a desenha?
3. O que melhorar na estrutura da base?

## Respostas curtas

- **Cobertura.** São 10 processos escolhidos a dedo. Nenhuma busca por período rodou, então o universo é desconhecido. O painel foi feito para um acervo histórico de 8.474.
  - **Peças:** 80% foram baixadas. Faltam 366, quase todas em 3 processos.
  - **Leitura:** 723 peças foram lidas. Outras 1.060 ficaram fora do escopo de leitura do perfil, de propósito.
  - **Escritórios e consultorias:** quase vazios, porque os dicionários têm 1 escritório e 2 consultorias.
- **Linha do tempo.** Os andamentos reais e os marcos datados com prova cabem já, e com mais verdade do que o painel mostra hoje. As etapas também, desde que sejam "alcançada em tal data, por tal peça". O que não dá é o que o painel inventa:
  - percentual de progresso e etapa atual estimada;
  - resumo da conduta, argumentos iniciais e preocupações, que são texto fixo.
- **Estrutura.** A base consolidada não tem tabela de andamentos nem de eventos. A cronologia fica no builder e não chega ao consolidado, e é isso que mais falta para a linha do tempo. Há também um erro de situação: um PA aparece "encerrado" quando só a fase da SG terminou.

## 1. Cobertura

### Universo

- A coleta só fez consultas pontuais aos 10 processos (`search_checkpoints`: 10 linhas `lookup|<número>`). A busca por tipo e período (`discover`), que mede o universo, nunca rodou nesta base.
- Para o painel, isso quer dizer que rankings, séries anuais e participação de mercado não têm população. Com 10 processos escolhidos, qualquer "share" é artefato da escolha.

### Por processo

| Processo | Classe | Andamentos | Peças | Baixadas | Lidas | Eventos |
|---|---|---:|---:|---:|---:|---:|
| 08700.002393/2014-14 | (consulta interna, sem classe) | 10 | 1 | 1 | 0 | 0 |
| 08700.004455/2016-94 | PA | 521 | 139 | **65** | 35 | 25 |
| 08700.001008/2019-26 | AC sumário | 85 | 17 | 10 | 10 | 11 |
| 08700.005422/2019-12 | AC sumário | 78 | 22 | 22 | 14 | 11 |
| 08700.004588/2020-47 | IA | 778 | 319 | 315 | 83 | 6 |
| 08700.000726/2021-08 | AC ordinário | 1.524 | 523 | 521 | 246 | 43 |
| 08700.003048/2021-27 | PP | 228 | 74 | 74 | 24 | 4 |
| 08700.009531/2022-04 | PA | 1.059 | 398 | **146** | 118 | 15 |
| 08700.006166/2023-59 | TCC | 287 | 82 | **54** | 44 | 16 |
| 08700.003978/2026-95 | AC ordinário (em curso) | 402 | 235 | 235 | 149 | 11 |

- **Peças não baixadas (366):** concentradas nos dois PAs e no TCC. O alerta `documento_sem_arquivo` já as lista. Baixar o que falta é coleta, com o orçamento de requisições do portal.
- **Peças não lidas (1.060 `nao_lido`):** é escolha. A leitura é dirigida por perfil (`extraction/leitura_por_perfil.csv`). Não é falha.
- **PA de 2016:** o primeiro ofício na base é de 2021, mas o processo é de 2016. A instrução inicial pode estar entre as 74 peças não baixadas. Confirmar antes de desenhar a linha do tempo dele.

### Campos que o painel mostra, por processo

| Processo | Partes | Sem papel | Escritórios | Consultorias | CNAE | Natureza | Complexo | DEE | Desfecho |
|---|---:|---:|---:|---:|---:|---|---|---:|---|
| PA 2016-94 | 24 | 15 | 0 | 0 | 0 | — | — | 0 | condenação |
| AC 2019-26 | 28 | 0 | 0 | 0 | 1 | aquisição de controle | — | 0 | aprovado sem restrições |
| AC 2019-12 | 37 | 0 | 0 | 0 | 15 | aquisição de controle | — | 0 | aprovado sem restrições |
| IA 2020-47 | 44 | 29 | 0 | 0 | 0 | — | — | 0 | — |
| AC 2021-08 | 8 | 4 | 0 | 0 | 118 | aquisição de controle | sim | 1 | aprovado com ACC |
| PP 2021-27 | 4 | 2 | 0 | 0 | 0 | — | — | 0 | — |
| PA 2022-04 | 8 | 3 | 0 | 0 | 0 | — | — | 0 | — |
| TCC 2023-59 | 17 | 13 | 0 | 0 | 0 | — | — | 0 | TCC homologado |
| AC 2026-95 | 49 | 47 | 1 | 2 | 1 | contrato associativo | sim | 0 | — (em curso) |

"Sem papel" soma o papel vazio, `a_classificar` e `denunciante_ou_representada`.

- **Escritórios e consultorias.** O reconhecimento depende do dicionário (`dict/escritorios_de_direito.csv`: 1 escritório; `dict/consultorias_economicas.csv`: 2 consultorias). Das 366 representações lidas dos instrumentos, 212 têm advogado e OAB, mas nenhum escritório reconhecido. Dois blocos inteiros do painel dependem disto: "Concorrência e ciclo de atuação" e "Escritórios e parcerias".
- **Papéis das partes.**
  - 57 outorgantes estão com papel vazio.
  - Nos casos de conduta, 43 continuam `denunciante_ou_representada`. O papel só se resolve quando há a legenda do despacho.
  - O painel separa representante de representada. Sem o papel, ele adivinha pela posição do nome na lista (`classifyPartyMatch`).
- **CNAE.** `caso_cnae` traz todos os CNAEs provados das partes: 118 no AC 2021-08. O painel quer o setor da operação, que só o edital declara (`declarado_no_edital`, 4 processos).
- **Terceiro interessado.** Não existe papel para ele. O filtro e o alerta do painel ficam sem fonte.
- **DEE.** Só 1 processo tem peça do DEE.
- **Desfecho.** Coberto nos 6 processos encerrados que têm decisão lida do dispositivo. O PP arquivado não tem `resultado`: o arquivamento entra como encerramento, não como desfecho.

## 2. A linha do tempo do dossiê

O dossiê (`src/analytics/case-timeline.js`) monta uma linha do tempo com sete elementos. Cada um tem uma resposta diferente:

| Elemento do painel | Como o painel faz hoje | O que a base tem | Situação |
|---|---|---|---|
| **Andamentos** (data, unidade, descrição) | usa `record.andamentos` se existir; senão, finge andamentos com as datas das peças | `case_movements`: 4.972 andamentos reais, com data e hora, unidade e categoria | **cabe**, mas falta levar ao consolidado |
| **Marcos datados** (autuação, edital, decisão, trânsito) | só autuação e `data_decisao` | `case_timeline_events`: notificação, edital, rito adotado, complexidade, decisão da SG, distribuição, pauta, julgamento, sessão sem decisão, trânsito, arquivamento, instauração, conversão de classe. Cada um vem com peça, página e trecho | **cabe**, mas falta levar ao consolidado |
| **Etapas** (título, unidade, data, peças) | modelo fixo por tipo, preenchido por palavras-chave no título; data é a primeira peça que casa | eventos (acima) e tipo da peça (`ficha_documento.document_kind`), com unidade redatora e aprovadora | **cabe**, como "etapa alcançada em data X pela peça Y" |
| **Etapa atual e % de progresso** | `currentIdx = total - 2` se em tramitação; percentual calculado | nada, de propósito: P-24 diz que etapa futura é condicional | **não deve** ser calculada |
| **Peças-chave** | relevância "Alta" por palavra no título | `document_kind`, `author_role`, signatários, desfecho, rito | **cabe**, e melhor |
| **Resumo da conduta, argumentos iniciais, pedidos** | frase fixa com partes e setor ("Operação envolvendo … no setor de …") | nada lido | **não cabe** sem leitura, que seria tarefa da etapa de IA, com proposta conferida |
| **Pontos de atenção da SG** | texto fixo por sinal (complexo, DEE, terceiro, parecer, reunião) | os sinais existem: complexidade, DEE, consultoria, lista de presença. O texto não | **cabe como sinal**, não como texto |

### As etapas podem ser datadas por prova

Datas mínimas por tipo de peça, consultadas em `ficha_documento`:

| Processo | Peça inicial | Edital | 1º ofício / questionário | 1ª nota técnica / parecer | Procuradoria | 1º voto | 1ª reunião |
|---|---|---|---|---|---|---|---|
| AC 2019-26 | 2019-02-18 | 2019-02-22 | — | 2019-03-07 | — | — | — |
| AC 2021-08 | 2021-02-08 | 2021-03-30 | 2021-04-13 (36) | 2021-04-28 | 2022-01-27 | 2022-02-15 | — |
| AC 2026-95 | 2026-04-30 | 2026-07-02 | 2026-08-12 (57) | 2026-07-30 | — | — | 2026-08-06 |
| PA 2016-94 | — | — | 2021-05-28 (27) | 2016-07-27 | 2020-09-04 | 2021-08-23 | — |
| PA 2022-04 | 2022-12-05 | — | 2022-12-06 (59) | 2023-01-12 | — | — | 2023-03-09 |
| TCC 2023-59 | 2025-12-05 (?) | — | 2023-12-04 | 2023-10-10 | 2024-02-06 | 2023-10-20 | 2024-02-06 |

- O mapeamento etapa → prova precisa ser por classe. No TCC, a "peça inicial" pelo tipo `peticao` é uma petição de 2025, posterior ao encerramento. O requerimento de TCC tem outro tipo.
- Por isso a ligação "etapa ← eventos e tipos de peça" deve ser uma tabela editável e testada, como as regras de texto, e não palavras-chave no JavaScript.

## 3. Estrutura da base: o que melhorar

Em ordem de impacto no painel.

### Erros

1. **Fim da fase da SG vira "processo encerrado".**
   - O "Despacho SG Encerramento PA – Condenação" (PA 2022-04, 30/06/2025) encerra a instrução e manda o caso ao Tribunal. Uma semana depois o processo é distribuído ao relator, e o último andamento é de 29/10/2026.
   - O builder grava `closed_on` com base `encerramento`, e o consolidado deduz `situacao = encerrado` de qualquer `closed_on`.
   - Correção proposta: o encerramento da fase da SG fecha a fase, não o processo. Só trânsito em julgado e arquivamento fecham o processo.
2. **AC em curso sem situação.** O AC 2026-95 tem andamento em 09/12/2026, mas `situacao` está vazia, porque os ACs não têm fase "aberta". Correção proposta: trazer a data do último andamento e deixar o painel dizer "sem prova de encerramento; último andamento em …". Isso é diferente de afirmar "em tramitação".

### Lacunas de estrutura

3. **Andamentos no consolidado.** Hoje eles só existem na base de coleta. Proposta: tabela `processo_andamento` (`id_sei_process`, ordem, data e hora, unidade, categoria, descrição, documento citado). Inclui a data do último andamento por processo.
4. **Cronologia no consolidado.** Os eventos do builder não chegam ao consolidado. Só o rito (`caso_rito_historico`) e o desfecho (`caso_resultado`) viraram tabelas próprias. Proposta: `caso_evento` (tipo, data, atributo, valor, peça, página, trecho, força da prova, estado da regra, invalidado por), já com a procedência que a `evidencia` tem.
5. **Etapas por classe.** Proposta:
   - um CSV editável e validado ligando cada etapa, por classe, aos eventos e tipos de peça que a provam;
   - uma view `caso_etapa`: etapa, data em que foi alcançada, peça que prova, unidade;
   - etapas não alcançadas ficam sem data, sem percentual e sem "etapa atual" estimada (P-24).
6. **Escritórios e consultorias.** O dicionário é o gargalo, não a leitura: 212 advogados com OAB e sem escritório. O caminho já está desenhado no [dicionário dinâmico](plano_dicionario_dinamico.md) (a IA sugere, uma pessoa aceita). Também é possível agrupar advogados por OAB e domínio de e-mail para propor escritórios.
7. **Papel das partes.**
   - Outorgantes sem papel devem receber `a_classificar` com justificativa, como os interessados.
   - Para conduta, a legenda dos despachos resolve o papel só em parte. O painel deve mostrar "papel não provado" em vez de adivinhar pela posição.
8. **Setor da operação separado dos CNAEs das partes.** O `caso_cnae` mistura tudo o que foi provado das partes. O painel precisa de "setor da operação" (edital) separado de "CNAEs das partes".
9. **Terceiro interessado.** Não existe papel. Ele pode vir do pedido de ingresso, tipo já registrado como hipótese e nunca visto, ou da legenda.

### Forma e contrato

10. **Contrato de publicação para o painel.** O painel lê `report`/`cases`/`documents` com JSON. Proposta: um passo `publish` que gera esse arquivo a partir do consolidado, com teste de contrato. Os campos sem fonte vão como "desconhecido", nunca como zero.
11. **Identificador do caso.** `caso.id_case` é o número sem pontuação; `processo.id_sei_process` é o número formatado. O painel usa o formatado (`processo`). O passo de publicação deve escolher um e manter.
12. **`documents` do painel.** Pode sair de `ficha_documento` com categoria vinda de `document_kind`, e não das palavras do título, além do link, das unidades redatora e aprovadora e do desfecho.

### O que o painel deveria deixar de fazer

Estas são decisões do painel, não da base, mas a base não deveria alimentá-las:
- percentual de progresso e "etapa atual" estimada;
- andamentos fabricados a partir das datas das peças, quando há andamentos reais;
- resumos, argumentos e preocupações em texto fixo, que parecem leitura e não são.

## 4. Próximos passos propostos

**Estado em 14/12/2026.** Os passos 1 a 3 estão feitos, assim como os itens 5, 7, 8 e 12 da seção 3: situação corrigida (`LOGIC_VERSION 7`), outorgantes `a_classificar`, `processo_andamento`, `caso_evento`, etapas por classe (`caso_etapa`), categoria pelo tipo da peça e as views `painel_*`. Ver [Base de dados para o painel](dashboard_data_model.md). O passo 4 (publicação) continua aberto.

Pela ordem:

1. Corrigir a situação: o fim da fase da SG não encerra o processo, e o AC em curso ganha a data do último andamento. Teste primeiro.
2. Levar andamentos e eventos ao consolidado (`processo_andamento`, `caso_evento`).
3. Etapas por classe (CSV validado e view `caso_etapa`).
4. Passo de publicação para o painel, com teste de contrato.
5. Cobertura:
   - rodar a descoberta por período, para conhecer o universo;
   - baixar as 366 peças que faltam;
   - fazer o dicionário crescer.

   É coleta com orçamento do portal, então depende da sua decisão.
6. No painel: trocar as partes inventadas pelos dados ou por "não lido".
