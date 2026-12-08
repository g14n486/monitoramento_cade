# Integrar registros revisados

[Índice](plan/README.md) · [Etapa anterior](case_review.md)

`cade-monitor process` lê revisões, candidatos, eventos e dicionários versionados. Grava em SQL fatos selecionados, relações, exclusões motivadas, conflitos e dependências. candidate-manifest.json fixa o corte, IDs de entrada, regras e contagens. A auditoria usa esse manifesto fechado.

## Da peça ao valor vigente

| Campo ou relação          | Candidato aceito para revisão                                                                                                                                                                     | Caso de teste que muda o resultado                                                                                                                                    |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Rito e complexidade em AC | Ato aplicável ao processo com autoridade, data, número SEI e dispositivo localizado. Guardar conversão e declaração de complexidade como tipos distintos.                                         | Um parecer menciona uma conversão ocorrida em outro caso. A peça entra no acervo, mas o teste espera zero eventos de conversão neste processo.                        |
| Situação e decisão        | Guardar cada ato com data documental, data de publicação quando disponível e instante de observação. Calcular situação por classe e ato vigente.                                                  | Uma certidão administrativa posterior à decisão preserva o resultado. Reabertura documentada muda a situação e mantém o histórico da decisão.                         |
| Resultado e remédio em AC | Distinguir aprovação com restrições e homologação de um acordo quando o acordo é o próprio objeto do processo. Relacionar resultado e remédio a cada peça que os fundamenta.                      | O dispositivo traz o resultado e um anexo fixa a condição. O resultado pode ter prova suficiente mesmo quando a condição detalhada fica pendente.                     |
| Representação e lado      | Vínculo com cliente, papel, lado e período identificáveis. Priorizar blocos expressos do formulário e procuração do outorgante. Guardar texto bruto, identidade resolvida e decisão de curadoria. | A banca de uma empresa que respondeu a um ofício aparece na peça. A referência fica disponível para auditoria. A base comercial de representação exclui esse vínculo. |
| Consultoria e parecer     | Autoria documentada em peça protocolada sustenta atuação econômica. Manter autoria, presença em reunião e representação como relações independentes.                                              | A mesma consultoria consta de uma lista de presença e assina um parecer. Há duas relações com provas distintas e um processo elegível para o indicador de pareceres.  |

O catálogo de campos da pasta traz vocabulários para situação, resultado, instância e natureza da operação. Versionar o subconjunto implementado e preservar tanto código estável quanto rótulo de exibição. Para PA e IA, propor no segundo incremento os campos situação, ato de instauração, parte investigada e desfecho documentado. Publicar por classe a lista de campos cobertos. [Dicionário local de campos](../../../2026_Monitoramento_CADE/04_fichas/05_templates/dicionario-campos.md) · [Regras de mercado](../../../2026_Monitoramento_Mercado_Cade/00_guia/METODOLOGIA_E_GOVERNANCA.md)


**Próxima leitura** · [Auditar a candidata](plan/stages/release_audit/README.md).
