<!-- Gerado por `case-timeline-builder docs` a partir dos registros. Não edite à mão. -->

[Documentação](../README.md) › [case-timeline-builder](README.md) › Gatilhos

# Gatilhos

97 gatilhos: 74 **observados** (têm amostra real) e 23 **hipóteses** (só vêm da referência; cada linha que geram carrega `trigger_status = hypothesis`).
Impressão digital da lógica (gatilhos, regras de texto, leitura por perfil e variáveis): `c74b8c5a5b1f03bf246049f94c0619935d68c6cefbd460d0ee22bbbef6dae708`.

O padrão (regex) é escrito para o texto **normalizado** (minúsculas, sem acentos) e a linha guarda o trecho original que casou. Um gatilho de título nomeia o **tipo de documento**; os demais gravam valores direto dos metadados. Quando dois gatilhos casam o mesmo registro e decidem a mesma coisa, vale o que o outro lista em `supersedes`; o teste do registro rejeita sobreposição sem precedência declarada.

## Tipo cadastral do processo

| Gatilho | Status | Tipo de documento | Preenche | Precedência | Premissas |
|---|---|---|---|---|---|
| `case_type.ato_concentracao_ordinario` | observed | — | `classe_processual`, `natureza`, `rito` | — | P-02, P-03, P-04, P-29 |
| `case_type.ato_concentracao_sumario` | observed | — | `classe_processual`, `natureza`, `rito` | — | P-02, P-03, P-04, P-29 |
| `case_type.procedimento_preparatorio` | observed | — | `classe_processual` | `case_type.inquerito_administrativo` | P-02, P-03, P-04, P-29 |
| `case_type.inquerito_administrativo` | observed | — | `classe_processual` | — | P-02, P-03, P-04, P-29 |
| `case_type.processo_administrativo` | observed | — | `classe_processual` | — | P-02, P-03, P-04, P-29 |
| `case_type.apac` | hypothesis | — | `classe_processual`, `natureza` | — | P-02, P-03, P-04, P-29 |
| `case_type.consulta` | hypothesis | — | `classe_processual`, `natureza` | — | P-02, P-03, P-04, P-29 |
| `case_type.requerimento_tcc` | observed | — | `classe_processual` | — | P-02, P-03, P-04, P-29 |

### case_type.ato_concentracao_ordinario (v1, observed)
- Padrão: `ato de concentracao ordinario`
- Por quê: AC cadastrado como ordinário.
- Preenche `classe_processual`: classe=AC
- Preenche `natureza`: natureza=ato_de_concentracao
- Preenche `rito`: rito=ordinario
- amostra real: `Finalístico: Ato de Concentração Ordinário`

### case_type.ato_concentracao_sumario (v1, observed)
- Padrão: `ato de concentracao sumario`
- Por quê: AC cadastrado como sumário.
- Preenche `classe_processual`: classe=AC
- Preenche `natureza`: natureza=ato_de_concentracao
- Preenche `rito`: rito=sumario
- amostra real: `Finalístico: Ato de Concentração Sumário`

### case_type.procedimento_preparatorio (v1, observed)
- Padrão: `procedimento preparatorio`
- Por quê: PP: a classe não determina a natureza da conduta.
- Preenche `classe_processual`: classe=PP
- amostra real: `Finalístico: Procedimento Preparatório`
- exemplo sintético: `Finalístico: Procedimento Preparatório de Inquérito Administrativo`

### case_type.inquerito_administrativo (v1, observed)
- Padrão: `inquerito administrativo`
- Por quê: IA: a classe não determina a natureza da conduta.
- Preenche `classe_processual`: classe=IA
- amostra real: `Finalístico: Inquérito Administrativo`

### case_type.processo_administrativo (v1, observed)
- Padrão: `processo administrativo(?:\s*$\|\s+para imposicao)`
- Por quê: PA de infração à ordem econômica.
- Preenche `classe_processual`: classe=PA
- amostra real: `Finalístico: Processo Administrativo`
- exemplo sintético: `Finalístico: Processo Administrativo para Imposição de Sanções`
- não deve casar: `Finalístico: Processo Administrativo de Apuração de Ato de Concentração`

### case_type.apac (v1, hypothesis)
- Padrão: `apuracao de ato de concentracao`
- Por quê: APAC: não significa necessariamente gun jumping.
- Preenche `classe_processual`: classe=APAC
- Preenche `natureza`: natureza=apac
- exemplo sintético: `Finalístico: Processo Administrativo de Apuração de Ato de Concentração`

### case_type.consulta (v1, hypothesis)
- Padrão: `\bconsulta\b(?!\s+interna)`
- Por quê: Consulta concorrencial. A consulta interna é institucional (pergunta de uma unidade do CADE a outra), não de um administrado.
- Preenche `classe_processual`: classe=CONSULTA
- Preenche `natureza`: natureza=consulta_concorrencial
- exemplo sintético: `Finalístico: Consulta`
- não deve casar: `Institucional: Consulta Interna`

### case_type.requerimento_tcc (v1, observed)
- Padrão: `requerimento de tcc\b`
- Por quê: Requerimento de TCC: autuado à parte, ligado ao IA ou PA da conduta; não tem rito nem perfil próprio (lê-se tudo).
- Preenche `classe_processual`: classe=TCC
- amostra real: `Finalístico: Requerimento de TCC`

## Documentos pelo título do protocolo

| Gatilho | Status | Tipo de documento | Preenche | Precedência | Premissas |
|---|---|---|---|---|---|
| `document_title.formulario_notificacao` | observed | `formulario_notificacao` | — | — | P-01, P-29 |
| `document_title.notificacao` | observed | `notificacao` | — | — | P-01 |
| `document_title.recibo_notificacao` | observed | `recibo_notificacao` | — | — | P-01 |
| `document_title.edital` | observed | `edital` | — | — | P-01, P-29 |
| `document_title.despacho` | hypothesis | `despacho` | — | — | P-01 |
| `document_title.despacho_sg` | observed | `despacho_sg` | — | `document_title.despacho` | P-01 |
| `document_title.despacho_decisorio` | observed | `despacho_decisorio` | — | `document_title.despacho` | P-19 |
| `document_title.despacho_ordinatorio` | observed | `despacho_ordinatorio` | — | `document_title.despacho` | P-01 |
| `document_title.despacho_instauracao` | observed | `despacho_instauracao` | — | `document_title.despacho`, `document_title.despacho_sg` | P-01, P-03, P-29, P-30 |
| `document_title.despacho_arquivamento` | observed | `despacho_arquivamento` | — | `document_title.despacho`, `document_title.despacho_sg` | P-01, P-29 |
| `document_title.despacho_encerramento` | observed | `despacho_encerramento` | — | `document_title.despacho`, `document_title.despacho_sg` | P-01, P-19, P-29 |
| `document_title.despacho_novas_alegacoes` | observed | `despacho_novas_alegacoes` | — | `document_title.despacho`, `document_title.despacho_sg` | P-01, P-29 |
| `document_title.despacho_conversao` | hypothesis | `despacho_conversao` | — | `document_title.despacho`, `document_title.despacho_sg` | P-04 |
| `document_title.despacho_complexidade` | hypothesis | `despacho_complexidade` | — | `document_title.despacho`, `document_title.despacho_sg` | P-05 |
| `document_title.relatorio` | observed | `relatorio` | — | — | P-01 |
| `document_title.retificacao` | observed | `retificacao` | — | — | P-01 |
| `document_title.informacao` | observed | `informacao` | — | — | P-01 |
| `document_title.nota_tecnica` | observed | `nota_tecnica` | — | — | P-01 |
| `document_title.parecer` | observed | `parecer` | — | — | P-01 |
| `document_title.parecer_economico` | observed | `parecer_economico` | — | `document_title.parecer`, `document_title.anexo` | P-14 |
| `document_title.estudo` | hypothesis | `estudo` | — | — | P-14 |
| `document_title.certidao_julgamento` | observed | `certidao_julgamento` | — | `document_title.certidao` | P-18, P-29 |
| `document_title.certidao_distribuicao` | observed | `certidao_distribuicao` | — | `document_title.certidao` | P-18, P-29 |
| `document_title.certidao_pauta` | observed | `certidao_pauta` | — | `document_title.certidao` | P-18, P-29 |
| `document_title.certidao_transito_julgado` | observed | `certidao_transito_julgado` | — | `document_title.certidao` | P-18, P-29 |
| `document_title.certidao` | observed | `certidao` | — | — | P-18 |
| `document_title.acordao` | hypothesis | `acordao` | — | — | P-18, P-19 |
| `document_title.voto` | observed | `voto` | — | — | P-18, P-29 |
| `document_title.ata` | hypothesis | `ata` | — | — | P-01 |
| `document_title.acordo_controle_concentracoes` | observed | `acordo_controle_concentracoes` | — | — | P-19, P-29 |
| `document_title.termo_compromisso_cessacao` | hypothesis | `termo_compromisso_cessacao` | — | — | P-19, P-29 |
| `document_title.pedido_ingresso` | hypothesis | `pedido_ingresso` | — | — | P-16 |
| `document_title.representacao` | observed | `representacao` | — | — | P-01, P-29 |
| `document_title.denuncia` | hypothesis | `denuncia` | — | — | P-01 |
| `document_title.defesa` | hypothesis | `defesa` | — | — | P-01 |
| `document_title.recurso` | hypothesis | `recurso` | — | — | P-01 |
| `document_title.embargos` | hypothesis | `embargos` | — | — | P-01 |
| `document_title.memorial` | hypothesis | `memorial` | — | — | P-01 |
| `document_title.proposta` | observed | `proposta` | — | — | P-01 |
| `document_title.publicacao_dou` | observed | `publicacao_dou` | — | — | P-01, P-29 |
| `document_title.solicitacao_acesso_restrito` | observed | `solicitacao_acesso_restrito` | — | — | P-25 |
| `document_title.questionario` | observed | `questionario` | — | — | P-16, P-23 |
| `document_title.oficio` | observed | `oficio` | — | — | P-16 |
| `document_title.lista_presenca` | observed | `lista_presenca` | — | — | P-17 |
| `document_title.dilacao_prazo_deferida` | observed | `dilacao_prazo_deferida` | — | `document_title.email` | P-16 |
| `document_title.procuracao` | observed | `procuracao` | — | — | P-22 |
| `document_title.substabelecimento` | observed | `substabelecimento` | — | — | P-22 |
| `document_title.renuncia` | observed | `renuncia` | — | — | P-22 |
| `document_title.revogacao` | hypothesis | `revogacao` | — | — | P-22 |
| `document_title.peticao` | observed | `peticao` | — | — | P-15 |
| `document_title.anexo` | observed | `anexo` | — | — | P-01 |
| `document_title.email` | observed | `email` | — | — | P-01 |
| `document_title.recibo_protocolo` | observed | `recibo_protocolo` | — | — | P-15 |
| `document_title.recibo_peticionamento` | observed | `recibo_peticionamento` | — | `document_title.representacao` | P-15 |
| `document_title.comprovante` | observed | `comprovante` | — | — | P-01 |
| `document_title.guia_recolhimento` | observed | `guia_recolhimento` | — | — | P-01 |
| `document_title.aviso_recebimento` | observed | `aviso_recebimento` | — | — | P-01 |
| `document_title.planilha` | observed | `planilha` | — | — | P-01 |
| `document_title.correspondencia` | observed | `correspondencia` | — | — | P-01 |
| `document_title.processo_finalistico_vinculado` | observed | `processo_finalistico_vinculado` | — | — | P-01 |
| `document_title.lista_generica` | observed | `lista_generica` | — | — | P-01 |
| `document_title.documento_generico` | observed | `documento_generico` | — | — | P-01 |

### document_title.formulario_notificacao (v1, observed)
- Padrão: `^formulario de notificacao`
- Por quê: Peça inicial do AC: partes, operação e mercados informados.
- amostra real: `Formulário de Notificação de AC`

### document_title.notificacao (v1, observed)
- Padrão: `^notificacao\b`
- Por quê: Petição de notificação.
- amostra real: `Notificação`
- não deve casar: `Recibo de Notificação de AC`

### document_title.recibo_notificacao (v1, observed)
- Padrão: `^recibo de notificacao`
- Por quê: Comprovante do protocolo da notificação.
- amostra real: `Recibo de Notificação de AC`

### document_title.edital (v1, observed)
- Padrão: `^edital\b`
- Por quê: Ato que dá publicidade à operação; o título não diz o rito (o texto do edital também não).
- amostra real: `Edital 487`
- amostra real: `Edital 402`
- amostra real: `Edital 149`

### document_title.despacho (v1, hypothesis)
- Padrão: `^despacho\b`
- Por quê: Despacho genérico; só o conteúdo informa o ato praticado.
- exemplo sintético: `Despacho 12`

### document_title.despacho_sg (v1, observed)
- Padrão: `^despacho sg\b`
- Por quê: Despacho da Superintendência-Geral.
- amostra real: `Despacho SG 840`

### document_title.despacho_decisorio (v1, observed)
- Padrão: `^despacho decisorio`
- Por quê: Pode conter a decisão da SG; o resultado não se lê no título.
- amostra real: `Despacho Decisório 412`

### document_title.despacho_ordinatorio (v1, observed)
- Padrão: `^despacho ordinatorio`
- Por quê: Ato de impulso do processo; não decide mérito.
- amostra real: `Despacho Ordinatório`

### document_title.despacho_instauracao (v1, observed)
- Padrão: `^despacho (?:sg )?instauracao (?P<classe>pp\|ia\|pa)\b`
- Por quê: Instaura PP, IA ou PA; o escopo está no conteúdo. A classe instaurada vem do título.
- amostra real: `Despacho SG Instauração PP 7`
- amostra real: `Despacho SG Instauração IA 8`
- amostra real: `Despacho SG Instauração PA 24`

### document_title.despacho_arquivamento (v1, observed)
- Padrão: `^despacho (?:sg )?arquivamento (?P<classe>pp\|ia\|pa)\b`
- Por quê: Arquiva PP, IA ou PA; os fundamentos estão no conteúdo.
- amostra real: `Despacho SG Arquivamento PP 8`

### document_title.despacho_encerramento (v1, observed)
- Padrão: `^despacho (?:sg )?encerramento (?P<classe>pa\|ia\|pp)\b(?: - (?P<resultado>[a-z]+))?`
- Por quê: Encerra a fase da SG; o resultado vem depois do hífen no título.
- amostra real: `Despacho SG Encerramento PA - Condenação 12`

### document_title.despacho_novas_alegacoes (v1, observed)
- Padrão: `^despacho (?:sg )?novas alegacoes`
- Por quê: Abre prazo para novas alegações.
- amostra real: `Despacho SG Novas Alegações 9`

### document_title.despacho_conversao (v1, hypothesis)
- Padrão: `^despacho (?:sg )?(?:de )?conversao`
- Por quê: Possível conversão de rito; só o conteúdo prova que houve determinação.
- exemplo sintético: `Despacho SG Conversão de Rito`

### document_title.despacho_complexidade (v1, hypothesis)
- Padrão: `^despacho (?:sg )?(?:de )?complexidade`
- Por quê: Possível declaração de complexidade.
- exemplo sintético: `Despacho de Complexidade`

### document_title.relatorio (v1, observed)
- Padrão: `^relatorio\b`
- Por quê: Relatório (do Conselheiro, da SG ou de área técnica); a autoria e o conteúdo exigem leitura.
- amostra real: `Relatório Ato de Concentração`

### document_title.retificacao (v1, observed)
- Padrão: `^retificacao\b`
- Por quê: Retifica peça anterior.
- amostra real: `Retificação`

### document_title.informacao (v1, observed)
- Padrão: `^informacao\b`
- Por quê: Informação interna; exige leitura.
- amostra real: `Informação 1`

### document_title.nota_tecnica (v1, observed)
- Padrão: `^nota tecnica`
- Por quê: Síntese técnica; histórico frequentemente recapitulativo, não necessariamente decisão.
- amostra real: `Nota Técnica 9`

### document_title.parecer (v1, observed)
- Padrão: `^parecer\b`
- Por quê: Parecer; a autoria (SG, DEE, parte) só consta do conteúdo.
- amostra real: `Parecer`

### document_title.parecer_economico (v1, observed)
- Padrão: `\bparecer economico`
- Por quê: Evidência de atuação econômica, inclusive quando o parecer foi juntado como anexo; autoria e beneficiário exigem o conteúdo.
- amostra real: `Anexo 01 (Parecer Econômico)`
- exemplo sintético: `Parecer Econômico Exemplo`

### document_title.estudo (v1, hypothesis)
- Padrão: `^estudo\b`
- Por quê: Estudo apresentado nos autos; autoria e método exigem o conteúdo.
- exemplo sintético: `Estudo Econômico`

### document_title.certidao_julgamento (v1, observed)
- Padrão: `^certidao de julgamento`
- Por quê: Certifica o julgamento pelo Tribunal; o resultado exige o texto.
- amostra real: `Certidão de Julgamento`

### document_title.certidao_distribuicao (v1, observed)
- Padrão: `^certidao de distribuicao`
- Por quê: Distribuição do processo a Conselheiro-Relator: o caso chegou ao Tribunal.
- amostra real: `Certidão de Distribuição de Processo`

### document_title.certidao_pauta (v1, observed)
- Padrão: `^certidao de inclusao de processo em pauta`
- Por quê: Inclusão em pauta de sessão de julgamento.
- amostra real: `Certidão de Inclusão de Processo em Pauta`

### document_title.certidao_transito_julgado (v1, observed)
- Padrão: `^certidao de transito em julgado`
- Por quê: Decisão sem recurso pendente; encerra a fase decisória.
- amostra real: `Certidão de Trânsito em Julgado`

### document_title.certidao (v1, observed)
- Padrão: `^certidao\b`
- Por quê: Certidão; não substitui a decisão que certifica.
- amostra real: `Certidão`
- amostra real: `Certidão de Ciência de Notificação`

### document_title.acordao (v1, hypothesis)
- Padrão: `^acordao\b`
- Por quê: Decisão colegiada; o resultado exige o dispositivo.
- exemplo sintético: `Acórdão`

### document_title.voto (v1, observed)
- Padrão: `^voto\b`
- Por quê: Voto individual não equivale à decisão colegiada.
- amostra real: `Voto Ato de Concentração`
- amostra real: `Voto Embargos de Declaração`

### document_title.ata (v1, hypothesis)
- Padrão: `^ata\b`
- Por quê: Ata de reunião ou julgamento.
- exemplo sintético: `Ata de Julgamento`

### document_title.acordo_controle_concentracoes (v1, observed)
- Padrão: `^(?:acc\b\|acordo em controle)`
- Por quê: Acordo com remédios e obrigações; alcance só no conteúdo.
- amostra real: `Acordo em Controle de Concentrações (ACC)`

### document_title.termo_compromisso_cessacao (v1, hypothesis)
- Padrão: `^(?:tcc\b\|termo de compromisso)`
- Por quê: TCC não equivale a condenação.
- exemplo sintético: `TCC Exemplo`

### document_title.pedido_ingresso (v1, hypothesis)
- Padrão: `^(?:pedido\|peticao) de ingresso`
- Por quê: Pedido de terceiro; o deferimento é outro ato.
- exemplo sintético: `Pedido de Ingresso Exemplo`

### document_title.representacao (v1, observed)
- Padrão: `^representacao\b`
- Por quê: Origem de conduta: denunciante e alegações.
- amostra real: `Representação`
- não deve casar: `Recibo de Peticionamento Representação`

### document_title.denuncia (v1, hypothesis)
- Padrão: `^denuncia\b`
- Por quê: Origem de conduta.
- exemplo sintético: `Denúncia`

### document_title.defesa (v1, hypothesis)
- Padrão: `^defesa\b`
- Por quê: Posição da parte; não prova acolhimento.
- exemplo sintético: `Defesa Exemplo`

### document_title.recurso (v1, hypothesis)
- Padrão: `^recurso\b`
- Por quê: Posição da parte; não prova acolhimento.
- exemplo sintético: `Recurso Exemplo`

### document_title.embargos (v1, hypothesis)
- Padrão: `^embargos\b`
- Por quê: Pedido de esclarecimento ou reforma; não prova acolhimento.
- exemplo sintético: `Embargos de Declaração`

### document_title.memorial (v1, hypothesis)
- Padrão: `^memorial\b`
- Por quê: Posição da parte.
- exemplo sintético: `Memorial Exemplo`

### document_title.proposta (v1, observed)
- Padrão: `^proposta\b`
- Por quê: Proposta apresentada nos autos; natureza e destinatário exigem o conteúdo.
- amostra real: `Proposta alteração Condomínio Exemplo`

### document_title.publicacao_dou (v1, observed)
- Padrão: `^publicacao no dou`
- Por quê: Publicação no Diário Oficial da União.
- amostra real: `Publicação no DOU`

### document_title.solicitacao_acesso_restrito (v1, observed)
- Padrão: `^solicitacao de acesso ao processo restrito`
- Por quê: Pedido de acesso a autos restritos; não prova habilitação.
- amostra real: `Solicitação de Acesso ao Processo Restrito`

### document_title.questionario (v1, observed)
- Padrão: `^questionario\b`
- Por quê: Peça intitulada questionário: pode ser o questionário enviado ou a resposta preenchida (no caso de referência foram juntadas como documentos externos, o que sugere respostas). Indica tema, não conclusão, e não conta rodadas (P-23).
- amostra real: `Questionário Exemplo S.A.`

### document_title.oficio (v1, observed)
- Padrão: `^oficio\b`
- Por quê: Ofício a agente consultado; não o torna terceiro habilitado.
- amostra real: `Ofício 5772`

### document_title.lista_presenca (v1, observed)
- Padrão: `^lista de presenca`
- Por quê: Participação observada em reunião; não prova mandato nem contratação.
- amostra real: `Lista de Presença de reunião realizada em`

### document_title.dilacao_prazo_deferida (v1, observed)
- Padrão: `^e-mail cade \(def\w*\.? dilacao prazo`
- Por quê: E-mail do órgão deferindo dilação de prazo de uma diligência.
- amostra real: `E-mail Cade (Def. Dilação Prazo Quest. Dig - Exemplo)`
- não deve casar: `E-mail (Exemplo FC`

### document_title.procuracao (v1, observed)
- Padrão: `^procuracao`
- Por quê: Outorga de poderes; poderes e outorgante exigem o texto.
- amostra real: `Procuração`
- amostra real: `Procuração (Exemplo)`

### document_title.substabelecimento (v1, observed)
- Padrão: `^substabelecimento`
- Por quê: Transferência de poderes; mudança de representação.
- amostra real: `Substabelecimento`
- amostra real: `Substabelecimento (Exemplo FC`

### document_title.renuncia (v1, observed)
- Padrão: `^renuncia`
- Por quê: Renúncia ao mandato; confirmar a quem se refere.
- amostra real: `Renúncia`

### document_title.revogacao (v1, hypothesis)
- Padrão: `^revogacao`
- Por quê: Revogação de mandato.
- exemplo sintético: `Revogação de Procuração`

### document_title.peticao (v1, observed)
- Padrão: `^peticao\b`
- Por quê: Petição de parte ou terceiro; a posição exige o conteúdo.
- amostra real: `Petição Exemplo`
- amostra real: `Petição Requerentes`

### document_title.anexo (v1, observed)
- Padrão: `^anexo\b`
- Por quê: Anexo de outra peça; título genérico não significa irrelevância, mas o valor está no conteúdo.
- amostra real: `Anexo Doc. 10`
- amostra real: `Anexo 08 (Consolidação das debêntures)`

### document_title.email (v1, observed)
- Padrão: `^e-mail\b`
- Por quê: Correspondência eletrônica juntada.
- amostra real: `E-mail`
- amostra real: `E-mail Cade`

### document_title.recibo_protocolo (v1, observed)
- Padrão: `^recibo eletronico de protocolo`
- Por quê: Comprovante do peticionamento; identifica o protocolante, não o autor.
- amostra real: `Recibo Eletrônico de Protocolo`

### document_title.recibo_peticionamento (v1, observed)
- Padrão: `^recibo de peticionamento`
- Por quê: Comprovante de peticionamento (ex.: de representação); identifica o protocolante, não o autor.
- amostra real: `Recibo de Peticionamento Representação`

### document_title.comprovante (v1, observed)
- Padrão: `^comprovante\b`
- Por quê: Comprovante genérico.
- amostra real: `Comprovante`
- amostra real: `Comprovante de recebimento`

### document_title.guia_recolhimento (v1, observed)
- Padrão: `^guia de recolhimento`
- Por quê: Guia de taxa processual (GRU); indica pagamento, não decisão.
- amostra real: `Guia de Recolhimento da União (GRU)`

### document_title.aviso_recebimento (v1, observed)
- Padrão: `^aviso de recebimento`
- Por quê: Aviso de recebimento (AR) de correspondência; prova a ciência, não o conteúdo.
- amostra real: `Aviso de Recebimento (AR)`

### document_title.planilha (v1, observed)
- Padrão: `^planilha\b`
- Por quê: Planilha juntada; exige leitura.
- amostra real: `Planilha`

### document_title.correspondencia (v1, observed)
- Padrão: `^correspondencia\b`
- Por quê: Correspondência juntada.
- amostra real: `Correspondência`

### document_title.processo_finalistico_vinculado (v1, observed)
- Padrão: `^finalistico:`
- Por quê: Processo vinculado listado entre os documentos (ex.: representação que deu origem ao caso); não é peça.
- amostra real: `Finalístico: Representação`

### document_title.lista_generica (v1, observed)
- Padrão: `^lista$`
- Por quê: Lista juntada sem tipo; exige leitura.
- amostra real: `Lista`

### document_title.documento_generico (v1, observed)
- Padrão: `^documento\b`
- Por quê: Título genérico; o valor está no conteúdo.
- amostra real: `Documento`

## Andamentos

| Gatilho | Status | Tipo de documento | Preenche | Precedência | Premissas |
|---|---|---|---|---|---|
| `movement.unit_concluded` | observed | — | `conclusao_e_reabertura_na_unidade` | — | P-06 |
| `movement.unit_reopened` | observed | — | `conclusao_e_reabertura_na_unidade` | — | P-09 |
| `movement.attached` | hypothesis | — | `situacao_de_tramitacao`, `processos_vinculados` | — | P-07, P-08 |
| `movement.detached` | hypothesis | — | `situacao_de_tramitacao`, `processos_vinculados` | — | P-07 |
| `movement.attachment_received` | observed | — | `processos_vinculados` | — | P-07, P-08 |
| `movement.attachment_removed` | observed | — | `processos_vinculados` | — | P-07 |
| `movement.archived` | hypothesis | — | `situacao_de_tramitacao` | — | P-18 |
| `movement.related` | hypothesis | — | `processos_vinculados` | — | P-21 |
| `movement.unrelated` | hypothesis | — | `processos_vinculados` | — | P-21 |
| `movement.split` | hypothesis | — | `processos_vinculados` | — | P-21 |
| `movement.restricted_appendix_created` | observed | — | `processos_vinculados`, `acesso_restrito` | — | P-21, P-13 |
| `movement.restricted_case_generated` | observed | — | `acesso_restrito` | — | P-13 |
| `movement.restricted_document_moved` | observed | — | `acesso_restrito` | — | P-13, P-21 |
| `movement.document_moved_out` | observed | — | `processos_vinculados` | — | P-21 |
| `movement.document_moved_in` | observed | — | `processos_vinculados` | — | P-21 |
| `movement.joined_to_appendix` | observed | — | `acesso_restrito` | — | P-13, P-21 |
| `movement.document_cancelled` | observed | — | `documentos_cancelados` | — | P-10 |
| `movement.access_granted` | observed | — | `acessos_externos` | — | P-25 |
| `movement.access_revoked` | hypothesis | — | `acessos_externos` | — | P-25 |
| `movement.external_user_petition` | observed | — | `protocolantes_externos` | — | P-15 |
| `movement.official_publication` | observed | — | `publicacoes_oficiais` | — | P-01 |
| `movement.restricted_document_registered` | observed | — | `acesso_restrito` | — | P-13 |
| `movement.document_registered` | observed | — | — | — | P-01 |
| `movement.unit_received` | observed | — | — | — | P-06 |
| `movement.unit_sent` | observed | — | — | — | P-06 |
| `movement.document_signed` | observed | — | — | — | P-15 |
| `movement.correspondence_sent` | observed | — | — | — | P-01 |

### movement.unit_concluded (v1, observed)
- Padrão: `^conclusao do processo na unidade`
- Por quê: Conclusão feita por uma unidade; não encerra o processo (outras unidades podem seguir).
- Preenche `conclusao_e_reabertura_na_unidade`: evento=concluido, unidade←unidade do andamento
- amostra real: `Conclusão do processo na unidade`
- não deve casar: `Processo recebido na unidade`

### movement.unit_reopened (v1, observed)
- Padrão: `^reabertura do processo na unidade`
- Por quê: Reabertura local numa unidade; confirmar atos posteriores antes de concluir retomada.
- Preenche `conclusao_e_reabertura_na_unidade`: evento=reaberto, unidade←unidade do andamento
- amostra real: `Reabertura do processo na unidade`
- não deve casar: `Conclusão do processo na unidade`

### movement.attached (v1, hypothesis)
- Padrão: `anexado ao processo (?P<destino>\d{5}\.\d{6}/\d{4}-\d{2})`
- Por quê: O andamento prova a anexação e o destino; motivo e vigência dependem de outros atos.
- Preenche `situacao_de_tramitacao`: situacao=anexado, destino←destino
- Preenche `processos_vinculados`: relacao=anexado_a, processo←destino
- exemplo sintético: `Anexado ao processo 08700.001354/2020-48`
- não deve casar: `Desanexado do processo 08700.001354/2020-48`

### movement.detached (v1, hypothesis)
- Padrão: `desanexad[oa] (?:do\|ao\|de) processo (?P<origem>\d{5}\.\d{6}/\d{4}-\d{2})`
- Por quê: Reverte uma anexação: reavaliar a autonomia do processo.
- Preenche `situacao_de_tramitacao`: situacao=desanexado, origem←origem
- Preenche `processos_vinculados`: relacao=desanexado_de, processo←origem
- exemplo sintético: `Desanexado do processo 08700.001354/2020-48`

### movement.attachment_received (v1, observed)
- Padrão: `^processo (?P<anexo>\d{5}\.\d{6}/\d{4}-\d{2}) anexado`
- Por quê: Outro processo foi anexado a este; motivo e vigência dependem de outros atos.
- Preenche `processos_vinculados`: relacao=anexo_recebido, processo←anexo
- amostra real: `Processo 08700.000271/2022-01 anexado`
- não deve casar: `Processo 08700.000271/2022-01 desanexado. erro técnico`

### movement.attachment_removed (v1, observed)
- Padrão: `^processo (?P<anexo>\d{5}\.\d{6}/\d{4}-\d{2}) desanexado`
- Por quê: Reverte uma anexação; o motivo costuma vir depois do ponto.
- Preenche `processos_vinculados`: relacao=anexo_retirado, processo←anexo
- amostra real: `Processo 08700.000271/2022-01 desanexado. erro técnico`
- amostra real: `Processo 08700.000271/2022-01 desanexado. processo restrito`

### movement.archived (v1, hypothesis)
- Padrão: `processo (?:foi )?arquivado\|arquivamento do processo\|arquivad[oa] o processo\|concluid[oa] e arquivad[oa]`
- Por quê: Possível encerramento; o fundamento e o alcance só constam do despacho.
- Preenche `situacao_de_tramitacao`: situacao=arquivado
- exemplo sintético: `Processo arquivado`
- não deve casar: `Conclusão do processo na unidade`
- não deve casar: `Reabertura do processo na unidade`

### movement.related (v1, hypothesis)
- Padrão: `\brelacionado ao processo (?P<processo>\d{5}\.\d{6}/\d{4}-\d{2})`
- Por quê: Vínculo entre autos; não presume encerramento nem compartilha atores.
- Preenche `processos_vinculados`: relacao=relacionado, processo←processo
- exemplo sintético: `Relacionado ao processo 08700.001354/2020-48`
- não deve casar: `Desrelacionado do processo 08700.001354/2020-48`

### movement.unrelated (v1, hypothesis)
- Padrão: `desrelacionado (?:do\|ao\|de) processo (?P<processo>\d{5}\.\d{6}/\d{4}-\d{2})`
- Por quê: Remove um vínculo registrado antes.
- Preenche `processos_vinculados`: relacao=desrelacionado, processo←processo
- exemplo sintético: `Desrelacionado do processo 08700.001354/2020-48`

### movement.split (v1, hypothesis)
- Padrão: `\bdesmembr`
- Por quê: Separação: os autos resultantes precisam ser identificados.
- Preenche `processos_vinculados`: relacao=desmembramento
- exemplo sintético: `Desmembramento do processo`

### movement.restricted_appendix_created (v1, observed)
- Padrão: `^(?:gerado )?apartado.*?(?:sob\|de)\s+(?:o\s+)?n\.?[º°o]\.?\s*(?P<destino>\d{5}\.\d{6}/\d{4}-\d{2})`
- Por quê: Vínculo documental com um apartado de acesso restrito; registra os limites de acesso.
- Preenche `processos_vinculados`: relacao=apartado_restrito, processo←destino
- Preenche `acesso_restrito`: sinal=apartado_restrito, processo←destino
- amostra real: `Gerado apartado de acesso à Empresa Exemplo Ltda. de nº 08700.005426/2019-45`
- amostra real: `Apartado de acesso às requerentes de nº 08700.005428/2019-81`
- amostra real: `Gerado apartado de acesso restrito ao Cade e às Requerentes sob nº 08700.004007/2026-62`
- amostra real: `Gerado apartado de acesso restrito à Empresa Exemplo S.A sob o n.º 08700.008683/2026-13.`

### movement.restricted_case_generated (v1, observed)
- Padrão: `^processo restrito gerado`
- Por quê: O próprio processo foi gerado como de acesso restrito.
- Preenche `acesso_restrito`: sinal=processo_restrito
- amostra real: `Processo restrito gerado, AC de Acesso Restrito - RICADE (Art. 110, §2º, RICADE)`

### movement.restricted_document_moved (v1, observed)
- Padrão: `movido (?:para o\|do) processo (?P<processo>\d{5}\.\d{6}/\d{4}-\d{2}).*restrit`
- Por quê: Peça restrita deslocada entre processos: some da lista pública deste processo.
- Preenche `acesso_restrito`: sinal=documento_restrito_movido, processo←processo
- amostra real: `Documento 1745526 (Formulário de Notificação de AC) movido para o processo 08700.004007/2026-62. docs restritos`
- não deve casar: `Documento 1746057 (Solicitação de Acesso ao Processo Restrito) movido do processo 08700.004024/2026-08. Doc ref. aos Requerentes`

### movement.document_moved_out (v1, observed)
- Padrão: `movido para o processo (?P<destino>\d{5}\.\d{6}/\d{4}-\d{2})`
- Por quê: Peça deslocada para outro processo; a cobertura documental deste processo diminui.
- Preenche `processos_vinculados`: relacao=documento_movido_para, processo←destino
- amostra real: `Documento 1745526 (Formulário de Notificação de AC) movido para o processo 08700.004007/2026-62. docs restritos`

### movement.document_moved_in (v1, observed)
- Padrão: `movido do processo (?P<origem>\d{5}\.\d{6}/\d{4}-\d{2})`
- Por quê: Peça vinda de outro processo; mantém a identidade dos autos de origem.
- Preenche `processos_vinculados`: relacao=documento_movido_de, processo←origem
- amostra real: `Documento 1746057 (Solicitação de Acesso ao Processo Restrito) movido do processo 08700.004024/2026-08. Doc ref. aos Requerentes`

### movement.joined_to_appendix (v1, observed)
- Padrão: `^juntado .* em apartado`
- Por quê: Peças juntadas num apartado de acesso restrito: não estão disponíveis neste processo.
- Preenche `acesso_restrito`: sinal=juntada_em_apartado
- amostra real: `Juntado E-mail e Anexo SEI 1745719 e 1745722 em apartado de acesso restrito aos Requerentes`

### movement.document_cancelled (v1, observed)
- Padrão: `cancelad[oa] documento (?P<document_id>\d+)`
- Por quê: Invalida o documento e as linhas derivadas dele; a própria linha de cancelamento nunca é invalidada.
- Preenche `documentos_cancelados`: documento←document_id
- amostra real: `Cancelado documento 1796923 (Lista de Presença). Conforme solicitado no e-mail 1845705`

### movement.access_granted (v1, observed)
- Padrão: `disponibilizado acesso externo para (?P<nome>.+?)\s*\((?P<usuario>[^()\s@]+)@(?P<dominio>[^()\s]+)\)`
- Por quê: Acesso concedido aos autos: indício de afiliação, nunca prova de cliente ou representação.
- Preenche `acessos_externos`: evento=concedido, nome←nome, dominio←dominio
- amostra real: `Disponibilizado acesso externo para Pessoa Exemplo (pessoa.exemplo@exemplo.adv.br) até 11/01/2040 (5000 dias). Com visualização integral do processo`
- não deve casar: `Cancelada disponibilização de acesso externo para Pessoa Exemplo (pessoa.exemplo@exemplo.adv.br)`

### movement.access_revoked (v1, hypothesis)
- Padrão: `cancelad[ao] (?:a )?disponibilizacao(?: de acesso externo)? para (?P<nome>.+?)\s*\((?P<usuario>[^()\s@]+)@(?P<dominio>[^()\s]+)\)`
- Por quê: Encerra um acesso concedido antes.
- Preenche `acessos_externos`: evento=cancelado, nome←nome, dominio←dominio
- exemplo sintético: `Cancelada disponibilização de acesso externo para Pessoa Exemplo (pessoa.exemplo@exemplo.adv.br)`

### movement.external_user_petition (v1, observed)
- Padrão: `^o usuario externo (?P<nome>.+?) efetivou peticionamento intercorrente`
- Por quê: Identifica quem protocolou; o protocolante não é necessariamente o autor, o signatário nem a parte.
- Preenche `protocolantes_externos`: nome←nome
- amostra real: `O Usuário Externo Pessoa Exemplo efetivou Peticionamento Intercorrente, tendo gerado o recibo 1820924 (Recibo Eletrônico de Protocolo)`

### movement.official_publication (v1, observed)
- Padrão: `^publicacao do documento (?P<document_id>\d+) \((?P<titulo>[^)]*)\) no veiculo`
- Por quê: Publicação oficial de uma peça (edital, despacho); o título identifica o ato publicado.
- Preenche `publicacoes_oficiais`: documento←document_id, titulo←titulo
- amostra real: `Publicação do documento 1777456 (Edital 487) no veículo Boletim de Serviço Eletrônico de 02/07/2026 17:13:31`

### movement.restricted_document_registered (v1, observed)
- Padrão: `^registro de documento externo restrito (?P<document_id>\d+)`
- Por quê: Peça restrita juntada: não aparece na lista pública de protocolos.
- Preenche `acesso_restrito`: sinal=registro_restrito, documento←document_id
- amostra real: `Registro de documento externo restrito 1745526 (Anexo Exemplo), Informações restritas`
- não deve casar: `Registro de documento externo público 1859894 (Petição Exemplo)`

### movement.document_registered (v1, observed)
- Padrão: `^registro de documento externo`
- Por quê: Juntada de peça; o título é lido pelo protocolo (evita contar duas vezes).
- amostra real: `Registro de documento externo público 1859894 (Petição Exemplo)`

### movement.unit_received (v1, observed)
- Padrão: `^processo recebido na unidade`
- Por quê: Rotina de tramitação entre unidades.
- amostra real: `Processo recebido na unidade`
- não deve casar: `Processo remetido pela unidade CGAA2`

### movement.unit_sent (v1, observed)
- Padrão: `^processo remetido pela unidade`
- Por quê: Rotina de tramitação entre unidades.
- amostra real: `Processo remetido pela unidade CGAA2`
- não deve casar: `Processo recebido na unidade`

### movement.document_signed (v1, observed)
- Padrão: `^assinado documento`
- Por quê: Assinatura de peça interna; identifica o signatário, que não é o protocolante.
- amostra real: `Assinado Documento 1862333 (Edital 938) por usuario.exemplo`

### movement.correspondence_sent (v1, observed)
- Padrão: `^envio de correspondencia eletronica`
- Por quê: E-mail enviado pelo órgão; o conteúdo só consta da peça.
- amostra real: `Envio de correspondência eletrônica 1756028 (E-mail)`

