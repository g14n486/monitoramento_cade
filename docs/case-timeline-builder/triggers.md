<!-- Gerado por `case-timeline-builder docs` a partir dos registros. Não edite à mão. -->

# Gatilhos

77 gatilhos: 46 **observados** (têm amostra real) e 31 **hipóteses** (só vêm da referência; cada linha que geram carrega `trigger_status = hypothesis`).
Impressão digital da lógica (gatilhos e variáveis): `39fa2ab05f92ceef2d8c028b2642964074cbb2f1ce33b246e11655868b5d2ed4`.

O padrão (regex) é escrito para o texto **normalizado** (minúsculas, sem acentos) e a linha guarda o trecho original que casou. Um gatilho de título nomeia o **tipo de documento**; os demais gravam valores direto dos metadados. Quando dois gatilhos casam o mesmo registro e decidem a mesma coisa, vale o que o outro lista em `supersedes`; o teste do registro rejeita sobreposição sem precedência declarada.

## Tipo cadastral do processo

| Gatilho | Status | Tipo de documento | Preenche | Precedência | Premissas |
|---|---|---|---|---|---|
| `case_type.ato_concentracao_ordinario` | observed | — | `classe_processual`, `natureza`, `rito` | — | P-02, P-03, P-04 |
| `case_type.ato_concentracao_sumario` | hypothesis | — | `classe_processual`, `natureza`, `rito` | — | P-02, P-03, P-04 |
| `case_type.procedimento_preparatorio` | hypothesis | — | `classe_processual` | `case_type.inquerito_administrativo` | P-02, P-03, P-04 |
| `case_type.inquerito_administrativo` | hypothesis | — | `classe_processual` | — | P-02, P-03, P-04 |
| `case_type.processo_administrativo` | hypothesis | — | `classe_processual` | — | P-02, P-03, P-04 |
| `case_type.apac` | hypothesis | — | `classe_processual`, `natureza` | — | P-02, P-03, P-04 |
| `case_type.consulta` | hypothesis | — | `classe_processual`, `natureza` | — | P-02, P-03, P-04 |

### case_type.ato_concentracao_ordinario (v1, observed)
- Padrão: `ato de concentracao ordinario`
- Por quê: AC cadastrado como ordinário.
- Preenche `classe_processual`: classe=AC
- Preenche `natureza`: natureza=ato_de_concentracao
- Preenche `rito`: rito=ordinario
- amostra real: `Finalístico: Ato de Concentração Ordinário`

### case_type.ato_concentracao_sumario (v1, hypothesis)
- Padrão: `ato de concentracao sumario`
- Por quê: AC cadastrado como sumário.
- Preenche `classe_processual`: classe=AC
- Preenche `natureza`: natureza=ato_de_concentracao
- Preenche `rito`: rito=sumario
- exemplo sintético: `Finalístico: Ato de Concentração Sumário`

### case_type.procedimento_preparatorio (v1, hypothesis)
- Padrão: `procedimento preparatorio`
- Por quê: PP: a classe não determina a natureza da conduta.
- Preenche `classe_processual`: classe=PP
- exemplo sintético: `Finalístico: Procedimento Preparatório de Inquérito Administrativo`

### case_type.inquerito_administrativo (v1, hypothesis)
- Padrão: `inquerito administrativo`
- Por quê: IA: a classe não determina a natureza da conduta.
- Preenche `classe_processual`: classe=IA
- exemplo sintético: `Finalístico: Inquérito Administrativo`

### case_type.processo_administrativo (v1, hypothesis)
- Padrão: `processo administrativo para imposicao`
- Por quê: PA de infração à ordem econômica.
- Preenche `classe_processual`: classe=PA
- exemplo sintético: `Finalístico: Processo Administrativo para Imposição de Sanções`

### case_type.apac (v1, hypothesis)
- Padrão: `apuracao de ato de concentracao`
- Por quê: APAC: não significa necessariamente gun jumping.
- Preenche `classe_processual`: classe=APAC
- Preenche `natureza`: natureza=apac
- exemplo sintético: `Finalístico: Processo Administrativo de Apuração de Ato de Concentração`

### case_type.consulta (v1, hypothesis)
- Padrão: `\bconsulta\b`
- Por quê: Consulta concorrencial.
- Preenche `classe_processual`: classe=CONSULTA
- Preenche `natureza`: natureza=consulta_concorrencial
- exemplo sintético: `Finalístico: Consulta`

## Documentos pelo título do protocolo

| Gatilho | Status | Tipo de documento | Preenche | Precedência | Premissas |
|---|---|---|---|---|---|
| `document_title.formulario_notificacao` | observed | `formulario_notificacao` | — | — | P-01 |
| `document_title.notificacao` | observed | `notificacao` | — | — | P-01 |
| `document_title.recibo_notificacao` | observed | `recibo_notificacao` | — | — | P-01 |
| `document_title.edital` | observed | `edital` | — | — | P-01 |
| `document_title.despacho` | hypothesis | `despacho` | — | — | P-01 |
| `document_title.despacho_sg` | observed | `despacho_sg` | — | `document_title.despacho` | P-01 |
| `document_title.despacho_decisorio` | observed | `despacho_decisorio` | — | `document_title.despacho` | P-19 |
| `document_title.despacho_ordinatorio` | observed | `despacho_ordinatorio` | — | `document_title.despacho` | P-01 |
| `document_title.despacho_instauracao` | hypothesis | `despacho_instauracao` | — | `document_title.despacho`, `document_title.despacho_sg` | P-01, P-03 |
| `document_title.despacho_conversao` | hypothesis | `despacho_conversao` | — | `document_title.despacho`, `document_title.despacho_sg` | P-04 |
| `document_title.despacho_complexidade` | hypothesis | `despacho_complexidade` | — | `document_title.despacho`, `document_title.despacho_sg` | P-05 |
| `document_title.nota_tecnica` | observed | `nota_tecnica` | — | — | P-01 |
| `document_title.parecer` | observed | `parecer` | — | — | P-01 |
| `document_title.parecer_economico` | observed | `parecer_economico` | — | `document_title.parecer`, `document_title.anexo` | P-14 |
| `document_title.estudo` | hypothesis | `estudo` | — | — | P-14 |
| `document_title.certidao` | observed | `certidao` | — | — | P-18 |
| `document_title.acordao` | hypothesis | `acordao` | — | — | P-18, P-19 |
| `document_title.voto` | hypothesis | `voto` | — | — | P-18 |
| `document_title.ata` | hypothesis | `ata` | — | — | P-01 |
| `document_title.acordo_controle_concentracoes` | hypothesis | `acordo_controle_concentracoes` | — | — | P-19 |
| `document_title.termo_compromisso_cessacao` | hypothesis | `termo_compromisso_cessacao` | — | — | P-19 |
| `document_title.pedido_ingresso` | hypothesis | `pedido_ingresso` | — | — | P-16 |
| `document_title.representacao` | hypothesis | `representacao` | — | — | P-01 |
| `document_title.denuncia` | hypothesis | `denuncia` | — | — | P-01 |
| `document_title.defesa` | hypothesis | `defesa` | — | — | P-01 |
| `document_title.recurso` | hypothesis | `recurso` | — | — | P-01 |
| `document_title.embargos` | hypothesis | `embargos` | — | — | P-01 |
| `document_title.memorial` | hypothesis | `memorial` | — | — | P-01 |
| `document_title.proposta` | observed | `proposta` | — | — | P-01 |
| `document_title.publicacao_dou` | observed | `publicacao_dou` | — | — | P-01 |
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
| `document_title.comprovante` | observed | `comprovante` | — | — | P-01 |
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
- Por quê: Ato que dá publicidade à operação; indica o rito adotado.
- amostra real: `Edital 487`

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

### document_title.despacho_instauracao (v1, hypothesis)
- Padrão: `^despacho (?:sg )?instauracao (?P<classe>pp\|ia\|pa)\b`
- Por quê: Instaura PP, IA ou PA; o escopo está no conteúdo.
- exemplo sintético: `Despacho SG Instauração IA`

### document_title.despacho_conversao (v1, hypothesis)
- Padrão: `^despacho (?:sg )?(?:de )?conversao`
- Por quê: Possível conversão de rito; só o conteúdo prova que houve determinação.
- exemplo sintético: `Despacho SG Conversão de Rito`

### document_title.despacho_complexidade (v1, hypothesis)
- Padrão: `^despacho (?:sg )?(?:de )?complexidade`
- Por quê: Possível declaração de complexidade.
- exemplo sintético: `Despacho de Complexidade`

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

### document_title.certidao (v1, observed)
- Padrão: `^certidao\b`
- Por quê: Certidão; não substitui a decisão que certifica.
- amostra real: `Certidão`

### document_title.acordao (v1, hypothesis)
- Padrão: `^acordao\b`
- Por quê: Decisão colegiada; o resultado exige o dispositivo.
- exemplo sintético: `Acórdão`

### document_title.voto (v1, hypothesis)
- Padrão: `^voto\b`
- Por quê: Voto individual não equivale à decisão colegiada.
- exemplo sintético: `Voto Conselheiro`

### document_title.ata (v1, hypothesis)
- Padrão: `^ata\b`
- Por quê: Ata de reunião ou julgamento.
- exemplo sintético: `Ata de Julgamento`

### document_title.acordo_controle_concentracoes (v1, hypothesis)
- Padrão: `^(?:acc\b\|acordo em controle)`
- Por quê: Acordo com remédios e obrigações; alcance só no conteúdo.
- exemplo sintético: `ACC Exemplo`

### document_title.termo_compromisso_cessacao (v1, hypothesis)
- Padrão: `^(?:tcc\b\|termo de compromisso)`
- Por quê: TCC não equivale a condenação.
- exemplo sintético: `TCC Exemplo`

### document_title.pedido_ingresso (v1, hypothesis)
- Padrão: `^(?:pedido\|peticao) de ingresso`
- Por quê: Pedido de terceiro; o deferimento é outro ato.
- exemplo sintético: `Pedido de Ingresso Exemplo`

### document_title.representacao (v1, hypothesis)
- Padrão: `^representacao\b`
- Por quê: Origem de conduta: denunciante e alegações.
- exemplo sintético: `Representação`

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

### document_title.comprovante (v1, observed)
- Padrão: `^comprovante\b`
- Por quê: Comprovante genérico.
- amostra real: `Comprovante`
- amostra real: `Comprovante de recebimento`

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
- Padrão: `^gerado apartado.*?sob\s+(?:o\s+)?n\.?[º°o]\.?\s*(?P<destino>\d{5}\.\d{6}/\d{4}-\d{2})`
- Por quê: Vínculo documental com um apartado de acesso restrito; registra os limites de acesso.
- Preenche `processos_vinculados`: relacao=apartado_restrito, processo←destino
- Preenche `acesso_restrito`: sinal=apartado_restrito, processo←destino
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

