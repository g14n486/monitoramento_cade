# Montar e revisar fichas

[Índice](plan/README.md) · [Etapa anterior](plan/stages/information_extraction/README.md)

A revisão manual lê candidatos SQL, textos e peças referenciadas. Congela o pacote em review-manifest.json com IDs e hashes. Salva ficha candidata e versões em .md UTF-8. Decisão humana por fato, autor, instante e motivo são linhas SQL imutáveis. A conciliação recebe a versão exata examinada.

## Ficha de acervo e revisão de mercado

A ficha de acervo congela cabeçalho com número, classe e corte, índice de peças, cronologia, fatos, relações e pendências. Cada linha da cronologia referencia evento e peça de origem. Ao complementar uma ficha, calcular diferenças por identidade estável. Desaparecimento de parte ou alteração de decisão exige motivo e prova. O Markdown é uma apresentação versionada desse conjunto e pode ser regenerado a partir dos registros e do modelo de ficha congelado. [Validação de fichas](../../../00_documentacao/04_fichas/03_validar_e_publicar_ficha_acervo.md)

Na ficha de mercado, ordenar candidatos pela necessidade de revisão. Priorizar fato vigente com suporte alterado, conflito em evento elegível para alerta, caso com peça decisória nova e caso ainda sem ficha. Desempatar por data da primeira pendência e número do processo. Guardar a razão de prioridade com cada candidato. [Priorização](../../../00_documentacao/04_fichas/05_priorizar_fichas_mercado.md)

Uma revisão por fato registra autor, data, versão examinada, evidências e decisão `aceito`, `rejeitado` ou `pendente`. Correção de valor cria nova versão com vínculo à anterior. Se dois revisores abrirem a versão 4 e um já concluir a revisão, o segundo recebe conflito e pode comparar a decisão existente. Quando muda a prova de um fato aceito, a próxima candidata reabre aquele fato. A entrega anterior continua identificada pelo manifesto que congelou a prova anterior. [Revisão por fato](../../../00_documentacao/04_fichas/07_revisar_fatos_mercado.md)


**Próxima leitura** · [Integrar registros revisados](data_integration.md).
