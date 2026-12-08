# Produzir texto citável

[Índice](../../README.md) · [Etapa anterior](../document_capture/README.md)

No [plano 1](../../deterministic_pipeline/README.md), `cade-monitor process` lê texto nativo e registra unidades pendentes. No [plano 2](../../ai_enrichment/README.md), `cade-enrich` aplica OCR seletivo.

Lê bytes e catálogo da captura. Preserva texto nativo e OCR em objetos .txt UTF-8, com LF, normalização Unicode NFC e hash calculado após normalização. Uma unidade por página, bloco ou membro. O localizador, método, perfil, cobertura e referências aos textos ficam em SQL. Renderizações intermediárias de página usam .png no cache descartável. A extração resolve o texto pelo ID e hash.

## Contrato de leitura

Para implementar a leitura primeiro, basta materializar no banco uma versão de peça e um arquivo sob a raiz de dados. O contrato `peca_disponivel_v1` expõe `versao_peca_id`, `processo_id`, `sei`, `artefato_id`, `sha256`, `tamanho_bytes`, `caminho_relativo`, `formato` e `perimetro`. Ele contém apenas entradas confirmadas. O consumidor resolve o caminho sob a raiz autorizada, valida o original e entrega `texto_disponivel_v1` com ID da representação, ID da versão documental, perfil, hash, localizador e cobertura. Contrato incompatível bloqueia apenas o consumidor afetado.

No teste de integração, inserir uma peça confirmada no catálogo e executar `process` sem rede. Conferir texto, cobertura e localização da prova nos arquivos e no SQLite.


## Unidade de leitura por formato

| Original | Primeira leitura | Representação para provar um fato |
| --- | --- | --- |
| PDF | Extrair texto nativo por página física. Medir quantidade de caracteres úteis, caracteres de substituição e presença de imagem. | Página numerada a partir de 1 e intervalo no texto preservado da página. Guardar rótulo impresso separadamente quando conhecido. |
| HTML | Preservar os bytes do documento e extrair corpo útil em ordem, identificando cabeçalhos, parágrafos e tabelas. | ID do bloco, índice da célula quando aplicável e intervalo no texto do bloco. |
| DOCX | Percorrer parágrafos e tabelas na ordem documental. | Índice estável do parágrafo ou tabela na versão processada. A paginação depende do renderizador. |
| Imagem | Corrigir orientação segundo o perfil, executar OCR em português e guardar medidas de qualidade disponíveis. | ID da imagem e trecho. Incluir caixa de coordenadas quando o motor a fornecer. |
| ZIP | Enumerar membros, identificar formato real e extrair cada membro elegível sob limite de bytes expandidos, profundidade e quantidade. | Hash do ZIP, ordem e nome do membro, hash do membro e seu localizador interno. Nomes repetidos distinguem-se pela posição no arquivo. |

A pasta documenta PDFs, HTML, DOCX, ZIPs e imagens. O primeiro teste de ponta a ponta usa HTML e PDF misto. Adicionar fixtures de DOCX, ZIP e imagem quando o suporte de cada formato entrar no recorte. Um membro protegido ou acima do limite gera cobertura parcial com motivo, conservando os demais membros processados. Caminhos vindos de um ZIP são metadados e recebem validação antes de qualquer extração local. [Coleta por formato](../../../00_documentacao/02_acervo/02_coletar_documentos.md) · [Recuperação por OCR](../../../00_documentacao/02_acervo/04_recuperar_texto_ocr.md)

**Limiar inicial a calibrar.** Como hipótese de teste, tentar OCR em página com imagem e menos de 40 caracteres alfanuméricos nativos, ou com mais de 5% de caracteres de substituição no texto extraído. Tratar texto vazio como razão própria, evitando divisão por zero. Uma página realmente em branco, uma capa de três palavras e uma página com título nativo sobre imagem de um despacho precisam de casos separados. Guardar texto nativo e resultado OCR, motivo do disparo e escolha da representação. Se a leitura OCR perder parte de um título nativo ou introduzir divergência em número, registrar as duas leituras e a incerteza. Validar o limiar na amostra por páginas com conteúdo relevante perdido, custo por página e taxa de OCR desnecessário. Cabeçalho extenso sobre corpo digitalizado é um caso de falso negativo a medir.


## Evidência que pode ser conferida automaticamente

A evidência aponta ao texto canônico efetivamente visto pelo extrator. Usar índice em caracteres Unicode, início inclusivo e fim exclusivo. Fixar a normalização de quebras de linha e Unicode na versão da representação. Se houver texto auxiliar para busca sem acentos ou com espaços colapsados, conservar o mapa para as posições originais. Antes de aceitar a evidência, abrir a unidade pelo hash, verificar os limites e comparar o recorte com a citação. Uma afirmação que combine dois documentos leva duas provas com funções explícitas.

Exemplo sintético. A página 2 da peça de teste contém exatamente `Adoto o rito ordinário.`. A verificação de `text[8:22]` precisa devolver `rito ordinário`. Validar a literalidade cobre um erro de citação. Validar se a peça tem autoridade e se o trecho é uma determinação aplicável ao processo cobre o erro de interpretação. Uma petição que peça a adoção do rito pode conter o mesmo trecho literal.

```json
{"campo":"rito","valor":"ordinario","estado":"candidato","evidencias":[{"versao_peca_id":"peca-v2","representacao_id":"texto-7","localizador":{"pagina":2},"inicio":8,"fim":22,"citacao":"rito ordinário","funcao":"fundamento"}]}
```


**Próxima leitura** · [Extrair informações das peças](../information_extraction/README.md).
