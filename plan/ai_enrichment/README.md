# Plano 2 — Enriquecimento seletivo com IA

`cade-enrich`, do membro `cade-enrichment`, lê o manifesto de uma versão determinística e suas pendências, operando sobre peças já salvas. Cada tentativa declara versão da peça, perfil de execução e limite de páginas ou tokens. O resumo devolve o identificador do enriquecimento para a publicação.

1. **Recuperar texto.** Aplicar OCR local apenas às unidades selecionadas. Guardar texto, página, versão do motor, hash dos modelos e motivo. Manter a leitura nativa e reaplicar as regras de `cade-core` sobre o texto recuperado. Para uso local, disponibilizar os modelos na instalação antes da análise.
2. **Interpretar ambiguidades.** Usar LLM somente quando houver texto relevante e a regra ainda deixar um campo ambíguo. Guardar entrada efetiva sanitizada, perfil, resposta e citação com localizador. Validar o trecho e encaminhar conflitos ou fatos críticos para revisão humana. [Extração por modelo](../stages/information_extraction/README.md)
3. **Publicar a revisão.** O `publish` de `cade-pipeline` audita e promove a candidata enriquecida com referência à versão determinística. A revisão humana registra aceite, rejeição ou pendência por fato. [Controles de publicação](../stages/release_audit/README.md)

A partir da raiz do workspace, informar o caminho retornado por `publish` e o identificador retornado por `cade-enrich`. Os exemplos usam valores ilustrativos.

```text
uv run --locked --package cade-enrichment cade-enrich --config config.toml --manifest var/data/releases/deterministic/v1/manifest.json
uv run --locked --package cade-pipeline cade-monitor publish --config config.toml --enrichment-id v1-ocr
```

Se o OCR de um despacho recuperar o dispositivo e a regra comprovar a conversão de rito, fechar a pendência sem chamada de modelo. Quando mudar o modelo, comparar resultados sobre o mesmo conjunto de entradas e guardar custo, acertos, abstenções e afirmações sem prova por campo. Reprocessamentos reaproveitam originais e leituras de perfis equivalentes.

**Aceite.** Rodar com o SEI indisponível. Usar um PDF misto e uma peça restrita. Confirmar OCR apenas na página selecionada e nenhuma chamada de modelo para o campo resolvido por regra ou para a peça restrita. Simular falha do provedor e retomar a pendência sem repetir confirmações anteriores. [Contrato de entrada](../deterministic_pipeline/README.md#contrato-de-passagem)
