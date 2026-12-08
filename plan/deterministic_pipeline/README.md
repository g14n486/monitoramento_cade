# Plano 1 — Coleta e extração determinística

A primeira entrega acompanha ACs ordinários e sumários. Produz um acervo consultável e uma base versionada com fatos sustentados por texto nativo. Funciona sem OCR, SDK de IA ou credenciais de inferência.

## Uma rodada

Executar os comandos propostos a partir da raiz do workspace. A coleta recebe as datas e uma chave de observação. Repetir a mesma chave e o mesmo recorte retoma a rodada após interrupção.

```text
uv run --locked --package cade-pipeline cade-monitor collect --config config.toml --from 2026-11-26 --to 2026-12-08 --observation-key 2026-12-08
uv run --locked --package cade-pipeline cade-monitor process --config config.toml --observation-key 2026-12-08
uv run --locked --package cade-pipeline cade-monitor publish --config config.toml --observation-key 2026-12-08
```

1. **Coletar.** Consultar a cobertura no catálogo, listar os dois tipos na Pesquisa Pública do SEI e inventariar processos novos ou pendentes. Confirmar originais públicos por peça e gravar restrições e falhas por observação. [Fonte e acesso](case_discovery.md) · [Captura](../stages/document_capture/README.md)
2. **Processar.** Extrair texto nativo de PDF e HTML, com página ou posição por bloco. Aplicar regras versionadas a metadados, partes, rito, decisão, complexidade e representação. Exigir autoridade, referência ao próprio processo e prova no dispositivo quando a regra depender de decisão. Um alias sem vínculo documental fica candidato. Resolver vigência pela cronologia dos atos e encaminhar conflitos à revisão. [Leitura](../stages/document_reading/README.md) · [Conciliação](data_integration.md)
3. **Publicar.** Gerar relatórios de cobertura, conferir chaves e testar as citações contra o texto preservado. Promover a versão validada com Parquets e manifesto. Quando a coleta estiver incompleta, emitir o relatório da rodada e preservar o ponteiro da última entrega completa, se houver. [Auditoria](../stages/release_audit/README.md) · [Tabelas publicadas](../stages/dataset_publication/README.md)

## Contrato de passagem

O manifesto referencia `pendencias_extracao.parquet` pelo SHA-256. Cada pendência traz processo, versão da peça, página ou bloco, campo, motivo, hashes de entrada e versões de regra. Encaminhar página digitalizada a OCR, ambiguidade com texto ao enriquecimento seletivo, erro de rede à próxima coleta e conflito de autoridade à revisão. Registrar acesso restrito, inaplicabilidade e ausência de prova como estados distintos.

## Aceite

Com fixtures locais, cobrir página repetida, zero confirmado, falha na segunda página, PDF misto, peça restrita e retificação sob o mesmo SEI. Interromper a coleta após uma peça confirmada. Ao repetir a mesma chamada, verificar que a peça foi reaproveitada e que a lacuna de paginação continua visível até receber resposta válida. Com a rede desligada, processar, auditar e conferir se uma citação reabre a página do original. Excluir o cache e repetir para verificar que os resultados podem ser reconstruídos. Em transporte simulado, conferir que `304` reaproveita o original, `429` grava a pausa entre execuções e uma página de bloqueio com HTTP `200` suspende a fonte sem marcar a busca como vazia. [Plano de enriquecimento](../ai_enrichment/README.md)
