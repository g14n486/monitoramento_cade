<!-- Gerado por `case-timeline-builder docs` a partir dos registros. Não edite à mão. -->

[Documentação](../README.md) › [case-timeline-builder](README.md) › Cronologia de fatos (eventos)

# Cronologia de fatos (eventos)

Cada evento é um fato **datado** com o documento ou andamento que o prova (`case_timeline_events`). A data é a do documento ou do andamento (P-29); o tipo cadastral só entra como último recurso, datado da coleta. Consultas: `case-timeline-builder chronology [processo] [--type] [--attribute] [--as-of AAAA-MM-DD]` e as views `v_case_timeline_chronology`, `v_case_timeline_rite_history`, `v_case_timeline_class_history`.

## Eventos lidos de títulos, andamentos e do tipo cadastral

| Gatilho | Evento | Atributo | Valor | Status | Amostras reais |
|---|---|---|---|---|---|
| `case_type.ato_concentracao_ordinario` | `tipo_cadastral_na_coleta` | `rito` | `ordinario` | observado | `Finalístico: Ato de Concentração Ordinário` |
| `case_type.ato_concentracao_sumario` | `tipo_cadastral_na_coleta` | `rito` | `sumario` | observado | `Finalístico: Ato de Concentração Sumário` |
| `case_type.procedimento_preparatorio` | `tipo_cadastral_na_coleta` | `classe` | `PP` | observado | `Finalístico: Procedimento Preparatório` |
| `case_type.inquerito_administrativo` | `tipo_cadastral_na_coleta` | `classe` | `IA` | observado | `Finalístico: Inquérito Administrativo` |
| `case_type.processo_administrativo` | `tipo_cadastral_na_coleta` | `classe` | `PA` | observado | `Finalístico: Processo Administrativo` |
| `case_type.apac` | `tipo_cadastral_na_coleta` | `classe` | `APAC` | hipotese | nenhuma (hipótese) |
| `case_type.consulta` | `tipo_cadastral_na_coleta` | `classe` | `CONSULTA` | hipotese | nenhuma (hipótese) |
| `case_type.requerimento_tcc` | `tipo_cadastral_na_coleta` | `classe` | `TCC` | observado | `Finalístico: Requerimento de TCC` |
| `document_title.formulario_notificacao` | `notificacao_protocolada` | `—` | `—` | observado | `Formulário de Notificação de AC` |
| `document_title.edital` | `edital_publicado` | `—` | `—` | observado | `Edital 487`, `Edital 402`, `Edital 149` |
| `document_title.despacho_instauracao` | `instauracao` | `classe` | grupo `classe` | observado | `Despacho SG Instauração PP 7`, `Despacho SG Instauração IA 8`, `Despacho SG Instauração PA 24` |
| `document_title.despacho_arquivamento` | `arquivamento` | `classe` | grupo `classe` | observado | `Despacho SG Arquivamento PP 8` |
| `document_title.despacho_encerramento` | `encerramento` | `resultado` | grupo `resultado` | observado | `Despacho SG Encerramento PA - Condenação 12` |
| `document_title.despacho_novas_alegacoes` | `novas_alegacoes_abertas` | `—` | `—` | observado | `Despacho SG Novas Alegações 9` |
| `document_title.certidao_julgamento` | `julgado_pelo_tribunal` | `—` | `—` | observado | `Certidão de Julgamento` |
| `document_title.certidao_distribuicao` | `distribuido_ao_relator` | `—` | `—` | observado | `Certidão de Distribuição de Processo` |
| `document_title.certidao_pauta` | `incluido_em_pauta` | `—` | `—` | observado | `Certidão de Inclusão de Processo em Pauta` |
| `document_title.certidao_transito_julgado` | `transito_em_julgado` | `—` | `—` | observado | `Certidão de Trânsito em Julgado` |
| `document_title.voto` | `voto_juntado` | `—` | `—` | observado | `Voto Ato de Concentração`, `Voto Embargos de Declaração` |
| `document_title.acordo_controle_concentracoes` | `acordo_firmado` | `acordo` | `ACC` | observado | `Acordo em Controle de Concentrações (ACC)` |
| `document_title.termo_compromisso_cessacao` | `acordo_firmado` | `acordo` | `TCC` | hipotese | nenhuma (hipótese) |
| `document_title.representacao` | `representacao_protocolada` | `—` | `—` | observado | `Representação` |
| `document_title.publicacao_dou` | `publicado_no_dou` | `—` | `—` | observado | `Publicação no DOU` |

## Eventos lidos do texto dos documentos

Só nos casos dos perfis, no rito vigente (o que os documentos anteriores decidiram) e nos tipos de documento listados; a hierarquia está em [verificacoes_por_tipo.md](verificacoes_por_tipo.md); o primeiro achado por regra e documento vira o evento. As regras e as amostras ficam em `events/sinais_de_texto.csv` e `events/amostras_de_sinais.csv`; uma amostra real que a regra não casa, ou uma negativa que casa, impede o carregamento.

| Regra | Evento | Atributo | Perfis | Rito vigente | Tipos de documento | Status | Por quê | Amostras |
|---|---|---|---|---|---|---|---|---|
| `rito_pedido.frase` | `rito_pedido` | `rito` | ac, desconhecido | sem_prova, sumario, ordinario | `formulario_notificacao`, `notificacao` | observado | As requerentes dizem em que rito a operação deve correr; é pedido, não decisão. | `as Partes, respeitosamente, requerem a aprovação sem restrições da Operação Proposta sob o rito sumário, nos termos do artigo 8º`, `as Requerentes respeitosamente entendem que a Operação é elegível ao rito ordinário, por não preencher os requisitos` |
| `rito_pedido.recibo` | `rito_pedido` | `rito` | ac, desconhecido | sem_prova, sumario, ordinario | `recibo_notificacao` | observado | O recibo da notificação traz a hipótese de procedimento sumário que a parte invocou. | `Hipotese Procedimento Sumário: 
  Baixa participação de mercado com sobreposição horizontal` |
| `rito_adotado.ementa` | `rito_adotado` | `rito` | ac, desconhecido | sem_prova, sumario, ordinario | `parecer`, `despacho_sg`, `despacho_decisorio`, `nota_tecnica`, `voto`, `relatorio` | observado | A ementa do parecer, do relatório ou do voto diz o rito em que o caso foi analisado. | `EMENTA: Ato de Concentração. Rito Ordinário. Lei nº 12.529/2011. Oi S.A., Claro S.A.`, `Ementa: Ato de Concentração. Lei nº 12.529/2011. Procedimento Sumário. Requerentes: Seara Alimentos` |
| `rito_adotado.frase` | `rito_adotado` | `rito` | ac, desconhecido | sem_prova, sumario, ordinario | `parecer`, `despacho_sg`, `despacho_decisorio`, `nota_tecnica`, `voto`, `relatorio` | observado | A SG ou o Tribunal diz em que rito o caso é aprovado, analisado ou julgado. | `esta SG entende que a presente Operação pode ser aprovada sob o rito sumário` |
| `complexidade.declaracao` | `complexidade_declarada` | `complexidade` | ac, desconhecido | sem_prova, sumario, ordinario | `despacho_sg`, `despacho_decisorio` | observado | Despacho da SG que declara o caso complexo; o próprio despacho, não a citação dele em outra peça. | `declarar o Ato de Concentração nº 08700.000726/2021-08 complexo, e determinar a realização das diligências` |
| `rito_conversao.explicita` | `rito_convertido` | `rito` | ac, desconhecido | sem_prova, sumario | `despacho_sg`, `despacho_decisorio`, `despacho_conversao`, `parecer` | hipotese | Conversão declarada de sumário para ordinário (hipótese: nenhum caso coletado a traz ainda). | `determino a conversão do rito sumário para o ordinário`, `converter o presente Ato de Concentração do rito sumário em rito ordinário` |
| `transito_em_julgado.certidao` | `transito_em_julgado` | `` | ac, pp, ia, pa, apac, consulta, desconhecido | sem_prova, sumario, ordinario | `certidao` | observado | Certidão de título genérico que certifica o trânsito em julgado do próprio processo (a de título específico é lida pelo título). | `nesta data transcorreu em branco o prazo cabível para interposição de recurso ou avocação, transitando em julgado o Ato de Concentração nº` |
| `resultado.sg_aprovacao_sem_restricoes` | `decisao_superintendencia_geral` | `` | ac, desconhecido | sem_prova, sumario, ordinario | `despacho_sg`, `despacho_decisorio` | observado | Dispositivo do despacho da SG que aprova o AC sem restrições (fórmula "Decido pela aprovação, sem restrições. Publique-se."). | `Advogados: Marcos Paulo Veríssimo e outros. Decido pela aprovação, sem restrições. Publique-se.` |
| `resultado.sg_impugnacao` | `decisao_superintendencia_geral` | `` | ac, desconhecido | sem_prova, sumario, ordinario | `despacho_sg`, `despacho_decisorio` | observado | A SG não aprova: impugna o AC perante o Tribunal, que decide depois. | `Nos termos dos arts. 13, XII, e art. 57, II, da Lei nº 12.529, de 2011, decido pela impugnação do presente Ato de Concentração com recomendação de aprovação mediante a celebração de Acordo em Controle de Concentrações. Publique-se.` |
| `resultado.plenario_aprovacao_acc` | `decisao_tribunal` | `` | ac, pp, ia, pa, apac, consulta, desconhecido | sem_prova, sumario, ordinario | `certidao_julgamento` | observado | Campo "Decisão:" da certidão de julgamento: aprovação condicionada a Acordo em Controle de Concentrações. | `Decisão: O Plenário, unanimidade, conheceu da operação e por maioria aprovou-a condicionada à celebração e ao cumprimento de Acordo em Controle de Concentrações, nos termos do voto da Conselheira Lenisa Prado` |
| `resultado.plenario_condenacao` | `decisao_tribunal` | `` | ac, pp, ia, pa, apac, consulta, desconhecido | sem_prova, sumario, ordinario | `certidao_julgamento` | observado | Campo "Decisão:" da certidão de julgamento: condenação (de ao menos um representado; o resultado por parte exige ler o resto do campo). | `Decisão: O Plenário, por unanimidade, determinou a condenação de Comercial Armarinho Oliveira Ltda. ME` |
| `resultado.plenario_tcc_homologado` | `decisao_tribunal` | `` | ac, pp, ia, pa, apac, consulta, desconhecido | sem_prova, sumario, ordinario | `certidao_julgamento` | observado | Campo "Decisão:" da certidão de julgamento: homologação do Termo de Compromisso de Cessação. | `Decisão: O Plenário, por unanimidade, homologou a proposta de compromisso de cessação de conduta, nos termos do Despacho da Presidência nº 91/2023.` |
| `resultado.plenario_embargos` | `decisao_tribunal` | `` | ac, pp, ia, pa, apac, consulta, desconhecido | sem_prova, sumario, ordinario | `certidao_julgamento` | observado | Campo "Decisão:" da certidão de julgamento: embargos de declaração conhecidos e julgados (provimento ou não fica no trecho). | `Decisão: O Plenário, por unanimidade, conheceu dos embargos de declaração e, deu-lhes parcial provimento, nos termos do voto do Presidente do Cade.`, `Decisão: O Plenário, por unanimidade, conheceu dos embargos de declaração opostos pela Algar e pela TELCOMP e, no mérito, por maioria, deu-lhes parcial provimento` |
| `resultado.plenario_sem_decisao` | `sessao_sem_decisao` | `` | ac, pp, ia, pa, apac, consulta, desconhecido | sem_prova, sumario, ordinario | `certidao_julgamento` | observado | A certidão registra a sessão sem decisão (pedido de vista ou adiamento): o título sozinho não prova julgamento. | `para ciência e para adoção de eventuais providências cabíveis, o julgamento do processo foi suspenso em razão de pedido de vista do Conselheiro Sérgio Costa Ravagnani.`, `Relator: Conselheiro Luiz Augusto Azevedo de Almeida Hoffmann Voto-Vista: Conselheiro Sérgio Costa Ravagnani O julgamento do processo foi adiado pelo Conselheiro Sérgio Costa Ravagnani.` |

## Mudanças derivadas

- `classe_convertida` (P-30): duas instaurações datadas com classes diferentes (PP, IA, PA); a mudança aponta o documento da instauração posterior e diz de qual classe veio.
- `rito_convertido` (P-31): dois `rito_adotado` com valores diferentes, ou uma conversão explícita lida do texto. Nenhum caso coletado tem conversão ainda: a regra explícita é hipótese.
- `--as-of`: vale o fato mais forte e não posterior à data. Rito: adoção ou conversão, depois pedido da parte, depois tipo cadastral; classe: instauração ou conversão, depois tipo cadastral.
