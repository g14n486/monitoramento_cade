[Documentação](README.md) › Processos do CADE e fontes documentais

# Processos do CADE: funcionamento, evolução e fontes documentais

Material descritivo de referência sobre os processos do CADE e as informações observáveis em seus autos. Os termos entre parênteses representam tipos ou títulos documentais indicativos, não uma taxonomia oficial exaustiva. A autuação, a lista de protocolos e a lista de andamentos oferecem informações cadastrais, inventário e registros temporais; o conteúdo das peças esclarece os fatos e atos processuais.

## 1. Natureza e classificação dos processos

| Natureza | Documentos prioritários | Confirmação |
|---|---|---|
| Ato de concentração (AC) | (Formulário de Notificação, Edital, Parecer, Despacho) | Operação submetida à análise concorrencial |
| Conduta unilateral | (Representação, Denúncia, Nota Técnica, Despacho de Instauração) | Prática investigada, como exclusividade, abuso de posição dominante ou fechamento de mercado |
| Cartel | (Representação, Nota Técnica, Despacho de Instauração) | Coordenação anticompetitiva investigada entre concorrentes |
| Outras condutas coordenadas | (Representação, Nota Técnica, Despacho de Instauração) | Troca de informações ou outras práticas coordenadas |
| APAC / gun jumping | (Despacho de Instauração, Nota Técnica, Representação, Contrato) | Apuração de consumação prévia ou outra hipótese relativa à operação |
| Consulta concorrencial | (Consulta, Petição, Decisão) | Pedido formal de manifestação |
| Outros procedimentos | (Autuação, Petição Inicial, Despacho) | Objeto específico; não forçar classificação |

São dimensões distintas: natureza econômica, classe processual (AC, PP, IA, PA, APAC etc.), subtipo, rito, complexidade e etapa. IA não significa conduta unilateral; APAC não significa necessariamente gun jumping. A natureza pode ser mista ou desconhecida. A classificação descreve o objeto investigado, não a culpabilidade.

## 2. Caminhos processuais e fontes documentais

A Superintendência-Geral (SG) conduz a instrução e pratica atos decisórios conforme sua competência; o Tribunal julga os casos que lhe são submetidos; o DEE produz análises econômicas. Recomendação técnica e decisão são atos distintos.

### 2.1 AC

```mermaid
flowchart TD
 A[Notificação] --> B[Sumário]
 A --> C[Ordinário]
 B -->|Conversão eventual| C
 C -->|Declaração eventual| D[Ordinário complexo]
 B --> E[Conclusão SG]
 C --> E
 D --> E
 E --> F[Aprovação SG]
 E --> G[Impugnação ao Tribunal]
 F -->|Recurso ou avocação quando cabível| G
 F --> H[Definitividade]
 G --> I[Julgamento]
 I --> H
```

| Evento | Documentos candidatos | O que confirmar |
|---|---|---|
| Notificação e rito inicial | (Formulário, Edital, Despacho, Parecer) | Separar rito solicitado do efetivamente adotado |
| Conversão | (Despacho, Nota Técnica, Parecer) | Determinação de conversão para ordinário; não mero pedido |
| Complexidade | (Despacho, Nota Técnica) | Declaração expressa; não é terceiro rito |
| Instrução | (Ofício, Questionário, Resposta, Petição, Parecer) | Diligências e coleta de provas |
| Conclusão SG | (Parecer, Despacho Decisório) | Aprovação ou impugnação |
| Tribunal | (Recurso, Avocação, Despacho, Distribuição) | Encaminhamento efetivo |
| Julgamento | (Acórdão, Ata de Julgamento, Voto, ACC) | Resultado adotado e restrições |
| Definitividade | (Certidão, Despacho) | Marco efetivo |

Um AC pode começar diretamente ordinário. Um parecer recente que diz ordinário não prova que começou ordinário. As primeiras peças documentam o rito inicial; os atos de conversão documentam mudanças. Terceiros, estudos e reuniões tendem a ganhar relevância em AC ordinário ou complexo, mas também podem existir no sumário.

### 2.2 Condutas (unilateral, cartel e outras coordenadas)

```mermaid
flowchart TD
 A[Representação ou iniciativa de ofício] --> B[Triagem]
 B --> C[PP]
 B --> D[IA]
 B --> E[PA]
 C --> D
 D --> E
 C --> F[Possível arquivamento]
 D --> F
 E --> G[Defesa e instrução]
 G --> H[Conclusão SG]
 H --> I[Tribunal quando cabível]
 I --> J[Julgamento e definitividade]
```

PP, IA e PA não são sequência obrigatória. Podem existir autos distintos ou relacionados. Acordos e medidas preventivas podem ocorrer durante a tramitação.

| Evento | Documentos candidatos | Etapa / informação |
|---|---|---|
| Origem | (Representação, Denúncia, Nota Técnica) | Denunciante ou iniciativa de ofício; alegações |
| Triagem | (Despacho, Nota Técnica) | Admissibilidade e encaminhamento |
| Instauração PP | (Despacho SG Instauração PP, Nota Técnica) | Procedimento Preparatório |
| Instauração IA | (Despacho SG Instauração IA, Nota Técnica) | Inquérito Administrativo |
| Instauração PA | (Despacho SG Instauração PA, Nota Técnica) | Processo Administrativo e imputações |
| Notificação e defesa | (Notificação, Ofício, Certidão, Defesa, Petição) | Defesa das representadas |
| Instrução | (Ofício, Questionário, Resposta, Depoimento, Parecer, Lista de Presença) | Coleta de provas e reuniões |
| Medidas e acordos | (Petição, Despacho, Decisão, TCC) | Pedido versus medida concedida; compromisso e alcance |
| Conclusão SG | (Nota Técnica, Parecer, Despacho) | Conclusão da investigação ou recomendação |
| Tribunal | (Despacho, Distribuição, Voto, Acórdão, Ata) | Remessa, julgamento e resultado por parte |
| Encerramento | (Certidão, Despacho) | Definitividade ou encerramento fundamentado |

Para unilateral, são especialmente relevantes (Contrato, Política Comercial, Estudo, Parecer). Para cartel, (Termo de Depoimento, Relatório, Ata, Acordo de Leniência), quando acessíveis; podem figurar pessoas físicas e jurídicas. Para outras coordenadas, (Ata, Regulamento, Correspondência). Sigilo pode limitar a recuperação.

### 2.3 APAC e gun jumping

A operação e a hipótese investigada aparecem em (Representação, Nota Técnica, Contrato); a instauração em (Despacho, Nota Técnica); a defesa e instrução em (Defesa, Petição, Ofício, Parecer); a deliberação e resultado em (Voto, Acórdão, Decisão, Acordo, Certidão). O AC relacionado pode complementar a informação. Nem todo APAC trata de gun jumping.

## 3. Etapa atual

Os últimos atos substantivos são fontes prioritárias (Despacho, Nota Técnica, Parecer, Acórdão, Certidão), não necessariamente pelo último protocolo. A etapa atual decorre da última transição formal confirmada e das atividades posteriores. Exemplo: IA instaurado seguido de questionários DIAP, respostas e reuniões indica IA em instrução probatória, mas não comprova proximidade do fim. Última movimentação administrativa, última alteração substantiva e data de referência são conceitos distintos. Etapas futuras são condicionais e não representam percentual real de conclusão ou prazo restante.

## 4. Atores e mudanças ao longo do caso

| Informação | Fontes iniciais | Gatilhos posteriores | Confirmação |
|---|---|---|---|
| Requerentes, adquirente, vendedor, alvo | (Formulário de Notificação, Edital) | (Emenda, Aditamento, Petição, Despacho) | Nome, CNPJ, grupo e papel na operação |
| Representantes / denunciantes | (Representação, Denúncia) | (Petição, Manifestação, Aditamento) | Autor da denúncia; pode inexistir em caso de ofício |
| Representadas | (Representação, Nota Técnica, Despacho de Instauração) | (Despacho, Aditamento, Nota Técnica, Decisão) | Distinguir denunciadas de formalmente investigadas; inclusões e exclusões |
| Terceiros interessados | (Pedido de Ingresso, Petição, Habilitação) | (Despacho, Decisão, Recurso) | Pedido, deferimento, indeferimento ou revisão |
| Escritórios e advogados | (Procuração, Petição, Defesa) | (Substabelecimento, Procuração, Renúncia, Revogação) | Outorgante, OAB, poderes, escritório e vínculo na época |
| Consultorias econômicas | (Parecer, Estudo, Anexo, Apresentação) | (Petição de Juntada, Manifestação, Lista de Presença, Nota Técnica, Voto) | Autoria, beneficiário, contratante quando explícito |
| Economistas | (Parecer, Estudo, Relatório) | (Apresentação, Lista de Presença, Ata) | Autoria, afiliação e participação |
| Remetentes | (Recibo Eletrônico de Protocolo, Petição, Ofício) | Cada protocolo | Distinguir protocolante, autor, signatário e parte |
| Agentes consultados | (Ofício, Questionário) | (Resposta, Manifestação, Lista de Presença) | Não confundir com terceiros habilitados |
| Reuniões | (Lista de Presença, Ata, Memória de Reunião) | (Agenda, Apresentação) | Data, realização, participantes e organizações |
| CNPJ e grupo econômico | (Formulário, Procuração, Contrato, Organograma) | (Emenda, Parecer) | Identidade e composição na data; dados atuais podem exigir fonte externa |

### Consultorias: evidência de atuação e contratação

A capa, introdução e assinaturas do parecer identificam a autoria institucional e individual. A declaração expressa do contratante documenta a contratação declarada. A petição de juntada identifica a parte que apresentou o estudo, o que evidencia atuação em seu benefício, mas não necessariamente contratação direta. Referências da autoridade e listas de presença são fontes complementares. Acesso externo é indício, não prova de representação. A primeira e a última aparição documental não equivalem ao início e ao fim contratual. A ausência de evidência pública não prova ausência de atuação.

## 5. Mérito e resultado

| Informação | Documentos candidatos |
|---|---|
| Objeto original e pedidos | (Formulário, Representação, Denúncia, Petição Inicial) |
| Escopo efetivamente investigado | (Nota Técnica, Despacho de Instauração, Aditamento) |
| Setor e mercado relevante | (Formulário, Nota Técnica, Parecer SG, Voto) |
| Preocupações do CADE e diligências | (Nota Técnica, Parecer SG, Ofício, Questionário, Despacho) |
| Teses e evidências das partes | (Defesa, Manifestação, Parecer Econômico, Estudo) |
| Métodos econômicos | (Parecer Econômico, Estudo, Nota Técnica DEE) |
| Entendimento da autoridade | (Nota Técnica, Parecer SG, Voto) |
| Resultado individual e global | (Despacho Decisório, Acórdão, Ata de Julgamento, Decisão) |
| Multas, contribuições, remédios e obrigações | (Acórdão, Decisão, ACC, TCC) |

A peça inicial, as manifestações substantivas da autoridade e as peças intermediárias são fontes complementares. Alegação, hipótese investigada, recomendação e conclusão adotada são categorias distintas. Questionário indica tema de investigação, não conclusão. Resultados podem variar por parte; TCC não equivale a condenação e contribuição não equivale a multa.

## 6. Encerramento e continuidade entre processos

| Gatilho indicativo | Interpretação | Implicação documental |
|---|---|---|
| Anexado ao processo | Anexação | Extrair destino; verificar vigência e tramitação autônoma |
| Desanexado | Reversão | Reavaliar autonomia e situação |
| Relacionado ao processo | Vínculo | Registrar sem presumir encerramento |
| Desrelacionado | Remoção de vínculo | Atualizar relação |
| Desmembramento | Separação | Identificar autos resultantes |
| Apartado de acesso restrito | Vínculo documental | Registrar limites de acesso |
| Processo concluído na unidade | Conclusão local | Verificar demais unidades e eventos posteriores |
| Reabertura | Possível retomada | Confirmar atos posteriores |
| Arquivamento (Despacho, Decisão) | Possível encerramento | Ler fundamento e alcance |
| Trânsito em julgado (Certidão) | Definitividade | Confirmar decisão correspondente |

Exemplo fornecido: andamento “Anexado ao processo 08700.001354/2020-48”. A ocorrência e o destino são diretamente comprovados pelo andamento; a vigência depende de eventuais reversões posteriores. A cessação confirmada da tramitação autônoma caracteriza encerramento por anexação, não arquivamento por mérito. Motivo desconhecido se despacho inacessível. Os autos de destino podem esclarecer continuidade e resultado. Os processos mantêm identidades distintas; atores e resultados não são automaticamente compartilhados.

## 7. Cronologia documental

A cronologia é a sequência de eventos comprovados, ordenados pela data efetiva, independentemente da ordem de leitura. Cada evento pode ser descrito por data efetiva, data do documento, data de juntada, tipo, descrição, entidade afetada, estado anterior e posterior, número SEI ou andamento e trecho comprobatório. Várias peças podem fundamentar o mesmo evento. Pedidos, recomendações, determinações e relatos retrospectivos têm efeitos distintos. Retificações, cancelamentos e reversões podem alterar a interpretação do histórico.

Exemplo: (Representação) → protocolo inicial; (Despacho) → triagem; (Despacho SG Instauração PP) → PP; (Despacho SG Instauração IA) → IA; (Questionário, Resposta, Lista de Presença) → instrução; (Parecer Econômico) → atuação econômica identificada.

A leitura reversa favorece a identificação do estado atual; as primeiras peças esclarecem o estado inicial; a varredura histórica dos títulos e andamentos permite localizar transições e atores anteriores. A linha do tempo resumida distingue eventos materiais do inventário integral de andamentos.

## 8. Ficha universal — snapshot

A mesma estrutura de ficha comporta qualquer natureza, aberta ou encerrada. Campos inaplicáveis não são desconhecidos.

| Bloco | Conteúdo |
|---|---|
| Identificação | Número SEI, título, autuação, unidade, contagens, última movimentação, data de referência |
| Classificação | Natureza, subtipo, classe inicial e atual, rito solicitado/inicial/atual, complexidade, etapa atual |
| Atores | Partes, papéis, terceiros solicitantes/habilitados, agentes consultados, grupos e CNPJs |
| Assessores | Escritórios, advogados, consultorias, economistas, parte atendida, vínculo vigente quando comprovado e atuação histórica |
| Peça inicial | Documento, data, autores, protocolante, alegações e pedidos |
| Mérito | Objeto, setor, mercado relevante, teses, evidências, métodos, preocupações e posição da autoridade |
| Resultado | Pendente, parcial ou definitivo; por parte; multas, remédios, acordos, obrigações |
| Ciclo de vida | Situação, autonomia, forma e motivo de encerramento, decisão de mérito, processos vinculados e continuidade |
| Acompanhamento | Duração corrida, prazos aplicáveis quando verificáveis, pendências, documentos relevantes, cobertura e lacunas |

Processos abertos admitem fichas evolutivas datadas; processos encerrados admitem fichas consolidadas, sem pressupor decisão de mérito. Julgamento, definitividade e arquivamento são marcos distintos. Cruzamentos com outros processos ativos exigem consulta ao restante do acervo, não apenas aos autos atuais. Duração corrida e prazo legal são conceitos distintos.

## 9. Importância documental: quais peças concentram informação

A importância depende da pergunta: uma procuração é decisiva para poderes jurídicos, mas pouco informativa sobre mérito. A escala abaixo é qualitativa, não uma frequência observada.

| Documento ou fonte | Importância principal | Informação concentrada / limitação |
|---|---|---|
| Autuação, Lista de Protocolos, Lista de Andamentos | Essencial para cobertura e cronologia | Número, tipo cadastrado, data, unidade, títulos, contagens, movimentações, vínculos, cancelamentos; não substitui conteúdo |
| (Formulário de Notificação, Representação, Denúncia) | Essencial para origem | Partes iniciais, objeto, pedidos, operação, mercados alegados, CNPJ e grupos quando informados |
| (Edital, Despacho de Instauração, Despacho de Conversão) | Essencial para classificação e transições | Rito adotado, fase, investigados, conversão e complexidade conforme conteúdo |
| (Nota Técnica, Parecer SG) | Muito alta para síntese | Histórico frequentemente recapitulativo, atores, escopo, diligências, mercado, teses e conclusão técnica; não necessariamente decisão |
| (Despacho Decisório, Acórdão, Ata de Julgamento, Certidão) | Essencial para desfecho | Dispositivo, resultado por parte, definitividade e situação; certidão não substitui decisão |
| (Voto, Relatório, Parecer ProCADE, Manifestação MPF, Nota Técnica DEE) | Alta para fundamentação | Teses, análise jurídica/econômica e divergências; voto individual não equivale à decisão colegiada |
| (Procuração, Substabelecimento, Renúncia, Revogação) | Essencial para representação jurídica | Poderes, outorgante, OAB, alterações; escritório pode exigir confirmação em petição |
| (Pedido de Ingresso, Petição, Decisão de Habilitação) | Essencial para terceiros | Pedido e condição formal, que são distintos |
| (Parecer Econômico, Estudo, Petição de Juntada) | Essencial para atuação econômica | Autoria, beneficiário, contratante declarado, teses e métodos |
| (Defesa, Manifestação, Memorial, Recurso, Embargos) | Alta para posições das partes | Argumentos, pedidos, contestação e mudanças; não comprovam acolhimento |
| (Ofício, Questionário, Resposta) | Alta para instrução | Agentes consultados, dados solicitados, evidências e temas; resposta não implica habilitação |
| (Lista de Presença, Ata, Apresentação) | Alta para participação observada | Reuniões, pessoas, organizações; não prova mandato ou contratação |
| (ACC, TCC, Acordo, Termo de Compromisso) | Essencial para obrigações | Compromissários, remédios, contribuições, duração e condições |
| (Contrato, Organograma, Planilha, Anexo, Documento) | Variável, potencialmente alta | Evidência primária, vínculos societários, dados e estudos; título genérico não significa irrelevância |
| Registros de acesso externo e e-mails | Indiciária | Acesso aos autos e possível afiliação; não comprovam cliente nem representação |

### Importância por natureza

| Natureza | Peças especialmente informativas |
|---|---|
| AC sumário | (Formulário, Edital, Parecer SG, Despacho Decisório) |
| AC ordinário / declarado complexo | As anteriores mais (Despacho de Complexidade, Questionário, Parecer Econômico, Petição de Ingresso, ACC, Voto) quando existentes |
| Conduta unilateral | (Representação, Instauração, Contrato, Política Comercial, Defesa, Estudo, Nota Técnica) |
| Cartel | (Instauração, Defesa, Depoimento, Relatório, Acordo de Leniência, TCC, Voto) quando acessíveis |
| Outras coordenadas | (Ata, Regulamento, Correspondência, Defesa, Nota Técnica) |
| APAC | (Instauração, Contrato, Formulário do AC relacionado, Defesa, Nota Técnica, Acórdão) |

## 10. Cobertura temporal e gatilhos de atualização

A leitura reversa dos atos substantivos oferece uma fotografia rápida; a leitura das peças iniciais recupera a origem; a triagem integral dos protocolos e andamentos recupera eventos intermediários. A ordem de leitura não é a ordem dos eventos. Uma peça antiga encontrada posteriormente não substitui automaticamente um estado mais recente. Uma peça recente pode relatar um evento antigo sem comprová-lo na mesma data.

| Gatilho | Dimensões potencialmente afetadas |
|---|---|
| (Despacho, Instauração, Nota Técnica) | Classe, rito, complexidade, escopo, etapa, prazo |
| (Petição, Emenda, Habilitação, Decisão) | Partes, terceiros, pedidos e posições |
| (Procuração, Substabelecimento, Renúncia, Revogação) | Representação jurídica |
| (Parecer, Estudo, Anexo, Apresentação, Lista de Presença) | Consultorias, economistas, atuação e mérito |
| (Ofício, Questionário, Resposta) | Diligências, agentes consultados, temas investigados |
| (Acórdão, Voto, ACC, TCC, Embargos, Certidão) | Resultado, fundamentação, obrigações, definitividade |
| Andamentos de anexação, desanexação, reabertura | Autonomia, vínculos e continuidade |
| Cancelamento, retificação, mudança de acesso | Revisão das evidências anteriores e dos eventos afetados |

O tipo ou título documental é um gatilho de investigação; o conteúdo confirma o fato. Expressões como “rito ordinário”, “conversão de rito”, “declaro complexo”, “instauração”, “prorrogação”, “avocação” e “trânsito em julgado” são indicativas e dependem do contexto, autoria e efeito do ato. Um andamento explícito de anexação comprova o evento e o destino, mas não seu motivo ou resultado de mérito.

## 11. Detalhamento das informações do relatório

| Informação | Origem e interpretação |
|---|---|
| Etapa atual e unidade | Última transição formal mais atividades recentes; unidade nos andamentos e cabeçalhos |
| Protocolos e andamentos | Contagens separadas das respectivas listas; explicitar inclusão de cancelados |
| Duração | Data de autuação até data de referência ou marco final definido; prazo legal depende de regra aplicável, suspensões e prorrogações |
| Progresso e próximas etapas | Indicadores de roteiro condicional, não percentual real de conclusão nem previsão temporal |
| Peça inicial | Título, SEI, autores, protocolante, data, alegações e pedidos; reiterações posteriores são distintas |
| Preocupações do CADE | Hipóteses expressas em notas técnicas e pareceres; diligências e questionários revelam temas investigados, não conclusões |
| Rodadas DIAP | Agrupamento de ofícios, questionários, respostas e andamentos da mesma diligência; evitar contar cada destinatário como rodada |
| Mérito econômico | Mercado produto/geográfico, posição dominante, práticas, teoria do dano, teste de objeto/efeito quando pertinente, barreiras, rivalidade, eficiências, evidências, metodologia, teses e jurisprudência |
| Documentos relevantes | SEI, título original, categoria, data, unidade e razão de relevância; seleção vinculada às evidências da ficha |
| Outros processos ativos | Cruzamento com demais autos por identidade da parte, papel naquele outro caso, situação, setor e assessores; não transferir papéis entre processos |
| Setor e CNAE | Setor do mercado analisado pode diferir da atividade cadastral da empresa; CNAE, situação cadastral e grupo atual podem exigir fontes externas |
| Resultado e continuidade | Resultado individual e global, multas, contribuições, remédios, obrigações, definitividade, autonomia e autos de destino |

Estados informacionais distintos: confirmado, indício, não identificado, acesso restrito, não aplicável e pendente. A ausência de documento público não prova inexistência. A atuação econômica observada não comprova vigência contratual. O encerramento dos autos não comprova encerramento da investigação.

## 12. Relação entre ficha, cronologia e importância documental

```mermaid
flowchart LR
 A[Autuação e inventário] --> B[Peças iniciais: origem]
 A --> C[Atos recentes: estado atual]
 A --> D[Histórico: transições e atores]
 B --> E[Informações comprovadas]
 C --> E
 D --> E
 E --> F[Ficha universal datada]
 E --> G[Cronologia de eventos]
 E --> H[Vínculos entre autos]
 F --> I[Relatório]
 G --> I
 H --> I
```

Exemplo ilustrativo: edital confirma rito sumário; despacho posterior determina conversão; outro despacho declara complexidade; parecer econômico e petição de juntada identificam consultoria e beneficiário; decisão habilita terceiro; acórdão define resultado; certidão confirma definitividade. A ficha final conserva rito inicial sumário, rito atual ordinário e complexidade declarada; a cronologia conserva as datas e fontes de cada mudança. Se houver anexação, o vínculo com o destino integra a cronologia e a ficha, sem atribuir automaticamente resultado de mérito.

A ficha de processo aberto é uma fotografia datada, com questões pendentes e resultados parciais quando existentes. A ficha de processo encerrado é consolidada conforme as evidências disponíveis, inclusive quando o encerramento é meramente processual. Ambas compartilham as mesmas dimensões informacionais.

## Limitações

Os fluxos e termos documentais são indicativos, derivados da discussão, sem validação empírica em autos reais ou revisão normativa atualizada. Documentos restritos podem limitar a observabilidade.
