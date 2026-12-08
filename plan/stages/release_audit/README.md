# Auditar a candidata

[Índice](../../README.md) · [Etapa anterior](data_integration.md)

Como parte de `cade-monitor publish`, a auditoria lê `candidate-manifest.json` e verifica chaves, cobertura, citações, hash dos textos e versão das regras. Grava audit-report.json UTF-8 com resultado, bloqueios, avisos e hash da candidata. O recibo SQL vincula o relatório à mesma candidata. A publicação exige aprovação desse hash.

## Política proposta para lacunas e correções

| Situação | Produto que pode avançar | Produto que aguarda |
| --- | --- | --- |
| Fonte indisponível na segunda página | Acervo das peças confirmadas e relatório de cobertura com a lacuna explícita | Primeira versão completa das bases daquele recorte. Se já houver uma versão completa, o ponteiro continua nela. |
| OCR parcial de um anexo | Ficha candidata identifica páginas ilegíveis. Campos com prova independente podem seguir à auditoria. | Afirmação crítica apoiada só na página ilegível. |
| Fato crítico com citação divergente | Relatório de auditoria identifica campo, versão e divergência | Promoção da candidata que incluiu o fato como comprovado. Corrigir ou retirá-lo explicitamente e auditar nova candidata. |
| Detector de eventos falhou | Entrega do acervo e consultas à versão já auditada de eventos | Lote editorial de eventos desse recorte. |
| Retificação entre revisão e envio | Registro de revisão anterior e histórico do evento | Envio até reconferir a versão da peça, anexos e vigência. |
| Envio com resposta perdida | Consultas e entregas analíticas independentes | Nova tentativa de envio até reconciliar o recibo ou haver decisão humana documentada. |

Para o primeiro envio, definir no corte da instalação o marco de início da cobertura editorial. Para cada conversão ou declaração de complexidade elegível, vincular evento, versão auditada, link de peça e justificativa pública ou sua ausência. Fixar destinatários autorizados e hashes do lote revisado. Perto do envio, verificar se há revisão posterior que afete o evento, reservar por evento e público-alvo e persistir a chave apresentada ao transporte quando ele a aceitar. Um novo modelo que reescreve a mesma fundamentação mantém a identidade editorial. Para uma correção que deva ser comunicada após envio, propor edição explícita de retificação ligada ao recibo anterior. [Revisão editorial](../../../00_documentacao/05_alertas_e_acompanhamento/02_revisar_lote.md) · [Registro do envio](../../../00_documentacao/05_alertas_e_acompanhamento/03_enviar_e_registrar.md)


**Próxima leitura** · [Publicar a base final](../dataset_publication/README.md).
