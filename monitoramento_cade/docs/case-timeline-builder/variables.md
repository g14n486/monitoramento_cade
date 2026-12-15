<!-- Gerado por `case-timeline-builder docs` a partir dos registros. Não edite à mão. -->

[Documentação](../README.md) › [case-timeline-builder](README.md) › Variáveis e perfis

# Variáveis e perfis

Cada variável é preenchida a partir de documentos específicos. Onde há **tipos de documento-fonte**, cada peça daquele tipo vira uma linha *a preencher* (`a_preencher`) apontando a peça; onde não há, os gatilhos já gravam o valor a partir dos metadados (`preenchido`). Uma variável só gera linhas para os perfis em que se aplica (P-20).

## Perfis

| Perfil | Descrição |
|---|---|
| `ac` | Ato de concentração (rito sumário ou ordinário, complexidade, terceiros, desfecho por decisão da SG ou do Tribunal). |
| `pp` | Procedimento preparatório: triagem na SG para verificar indícios antes de arquivar ou instaurar inquérito. |
| `ia` | Inquérito administrativo: investigação de conduta na SG; pode ter medida preventiva e acabar em TCC ou em processo administrativo. |
| `pa` | Processo administrativo: fase sancionadora de conduta (inclui cartel); instrução na SG e julgamento no Tribunal. |
| `apac` | Apuração de ato de concentração: a classe não significa necessariamente gun jumping. |
| `consulta` | Consulta concorrencial. |
| `desconhecido` | Tipo cadastral sem gatilho conhecido: nada é descartado, só as variáveis comuns se aplicam. |

## Variáveis

| Variável | O que representa | Valor esperado | Perfis | Documentos-fonte (a preencher) | Premissas |
|---|---|---|---|---|---|
| `classe_processual` | Classe do processo no SEI. | classe: AC, PP, IA, PA, APAC ou CONSULTA | ac, pp, ia, pa, apac, consulta, desconhecido | — | P-02, P-03 |
| `natureza` | Natureza do processo (a classe não a determina). | natureza: ato_de_concentracao, apac, consulta_concorrencial, ... | ac, pp, ia, pa, apac, consulta, desconhecido | — | P-02, P-03 |
| `rito` | Rito do AC e as peças que o definem ou o alteram ao longo do tempo (sumário que virou ordinário). | rito: sumario ou ordinario | ac | `edital`, `despacho_sg`, `despacho_decisorio`, `despacho_conversao` | P-02, P-04 |
| `complexidade` | Declaração de complexidade do AC. | complexo: sim ou nao | ac | `despacho_sg`, `despacho_decisorio`, `despacho_complexidade` | P-05 |
| `representadas` | Quem são as representadas (e inclusões e exclusões ao longo do processo). | representadas: lista de nomes, e se são denunciadas ou formalmente investigadas | pp, ia, pa, apac, desconhecido | `representacao`, `despacho_instauracao`, `despacho_sg`, `nota_tecnica` | P-03 |
| `advogados_e_escritorios` | Procurações, substabelecimentos, renúncias e revogações: quem representa quem. | outorgante, outorgado, escritorio, poderes | ac, pp, ia, pa, apac, consulta, desconhecido | `procuracao`, `substabelecimento`, `renuncia`, `revogacao` | P-22 |
| `consultorias_economicas` | Atuação econômica nos autos (pareceres e estudos). | consultoria, economistas, beneficiaria | ac, pp, ia, pa, apac, consulta, desconhecido | `parecer_economico`, `estudo` | P-14 |
| `terceiros_interessados` | Pedidos de ingresso de terceiros e o que foi decidido. | terceiro, decisao | ac, pp, ia, pa, apac, consulta, desconhecido | `pedido_ingresso` | P-16 |
| `diligencias` | Ofícios, questionários e dilações de prazo (rodadas ainda não agrupadas, P-23). | destinatario, tema, prazo | ac, pp, ia, pa, apac, consulta, desconhecido | `oficio`, `questionario`, `dilacao_prazo_deferida` | P-16, P-23 |
| `reunioes` | Reuniões documentadas por lista de presença ou ata. | participantes, data | ac, pp, ia, pa, apac, consulta, desconhecido | `lista_presenca`, `ata` | P-17 |
| `resultado` | Decisão que encerra ou define o processo e seu resultado, global ou por parte. | resultado, decisor, partes | ac, pp, ia, pa, apac, consulta, desconhecido | `despacho_decisorio`, `acordao`, `voto`, `acordo_controle_concentracoes`, `termo_compromisso_cessacao`, `certidao` | P-18, P-19 |
| `partes_interessadas` | Interessados do processo, o papel que o tipo de caso sugere e os CNAEs lidos nos documentos. | nome, papel, papel_base, cnaes, cnaes_origem, cnpj, cnaes_candidatos | ac, pp, ia, pa, apac, consulta, desconhecido | — | P-03, P-27 |
| `situacao_de_tramitacao` | Anexação, desanexação e arquivamento vistos nos andamentos. | situacao: anexado, desanexado, arquivado | ac, pp, ia, pa, apac, consulta, desconhecido | — | P-07, P-08 |
| `processos_vinculados` | Processos ligados a este (anexos, apartados, documentos movidos). | relacao, processo | ac, pp, ia, pa, apac, consulta, desconhecido | — | P-21 |
| `acesso_restrito` | Sinais de peças ou processos restritos que a lista pública não mostra. | sinal, processo ou documento | ac, pp, ia, pa, apac, consulta, desconhecido | — | P-13 |
| `conclusao_e_reabertura_na_unidade` | Conclusões e reaberturas feitas por cada unidade. | evento: concluido ou reaberto, unidade | ac, pp, ia, pa, apac, consulta, desconhecido | — | P-06, P-09 |
| `acessos_externos` | Acessos externos concedidos ou cancelados (nome e domínio do e-mail). | evento, nome, dominio | ac, pp, ia, pa, apac, consulta, desconhecido | — | P-25 |
| `protocolantes_externos` | Usuários externos que peticionaram. | nome | ac, pp, ia, pa, apac, consulta, desconhecido | — | P-15 |
| `documentos_cancelados` | Documentos cancelados, vistos nos andamentos (o portal os retira da lista). | documento | ac, pp, ia, pa, apac, consulta, desconhecido | — | P-10 |
| `publicacoes_oficiais` | Peças publicadas em veículo oficial. | documento, titulo | ac, pp, ia, pa, apac, consulta, desconhecido | `publicacao_dou` | P-01 |
