# Extrair informações das peças

[Índice](../../README.md) · [Etapa anterior](../document_reading/README.md)

Esta etapa pertence ao aplicativo `cade-enrich`, no membro `cade-enrichment` do [plano 2](../../ai_enrichment/README.md). Os exemplos de regras descrevem entradas já avaliadas pelo [plano 1](../../deterministic_pipeline/README.md). Só pendências interpretativas elegíveis chegam ao modelo.

Lê unidades .txt e respectivas localizações. Prompts versionados em .md UTF-8 e esquema em .schema.json. Salva pedido efetivo sanitizado, resposta do provedor e candidatos validados em objetos .json UTF-8 distintos, ligados à tentativa SQL. Se a resposta for texto inválido, conservar o corpo em .txt e registrar falha. Cada fato candidato e ligação de prova ficam em SQL. A revisão lê esses registros e pode abrir o original.

## Quais campos vale a pena enviar ao modelo

| Pergunta do analista | Como obter o valor proposto | Como entra na base |
| --- | --- | --- |
| Qual é o número do processo, quais peças existem e em que data foram observadas? | Transcrição dos campos do SEI e relógio da captura. | Identificadores, datas e cobertura ficam disponíveis na descoberta e na captura. |
| O AC foi cadastrado como sumário ou ordinário? Qual rito vigora hoje? | O primeiro valor vem do tipo do formulário. Para o segundo, detectar o ato aplicável. Regra documental inequívoca pode gerar candidato. Usar LLM para interpretar dispositivo, menção a outro caso ou pedido ainda sem decisão. | Preservar `tipo_sei` como observado. A conciliação determina `rito_vigente` usando o fato sustentado e a cronologia. |
| Quem decidiu, qual foi o resultado e houve remédio? | Selecionar atos e anexos pertinentes. LLM propõe autoridade, resultado controlado e condições com provas separadas. | Resultado e instância aparecem no resumo. Cada remédio, inclusive condição documentalmente comprovada em anexo, fica como fato próprio. |
| Quem é parte e a quem uma banca representa? | Regras capturam nomes e aliases. LLM pode propor papel, lado e cliente quando a relação estiver expressa em contexto. Conferir identidade, parte e documento na revisão aplicável. | Parte entra em `partes`. A atuação entra em `atuacoes`, com prova própria para o vínculo. A mera ocorrência do nome fica no banco de candidatos. |
| Qual a situação de um processo administrativo ou inquérito administrativo? | Na expansão por classe, LLM ou regra identifica instauração, parte investigada e desfecho documentado. Conciliação aplica a política de situação daquela classe. | Situação e desfecho remetem a fatos e peças. O manifesto sinaliza desde qual versão esses campos estão cobertos para a classe. |
| Qual a participação de uma consultoria nos processos com parecer? | Agregação determinística de processos distintos com autoria aceita, preservando coautorias e universo de cálculo. | O indicador pode depender de vínculos que passaram pelo modelo. Sua fórmula, numerador e denominador são reproduzíveis a partir de `atuacoes` e `processos`. |

Registrar em cada candidato a origem direta (`regra`, `llm` ou `curadoria`) e o identificador da extração quando houver. Para fato composto por conciliação, registrar `metodo_origem=conciliacao` e as versões de fatos de entrada na relação de dependências. Na evidência, registrar `metodo_leitura=nativo` ou `ocr`. Essas duas dimensões permitem distinguir um vínculo identificado por regra sobre texto OCR de um vínculo proposto por LLM sobre texto nativo. O aceite humano registra uma decisão própria e preserva a origem do candidato. [Regras de atuação e indicadores](../../../2026_Monitoramento_Mercado_Cade/00_guia/METODOLOGIA_E_GOVERNANCA.md) · [Revisão por fato](../../../00_documentacao/04_fichas/07_revisar_fatos_mercado.md)


## Preparação da entrada de mérito

1. Selecionar campo e classe e aplicar um catálogo de peças elegíveis por finalidade. Uma procuração é relevante para representação, e um despacho pode sustentar o rito. Registrar peças consideradas, escolhidas e despriorizadas e o motivo de cada decisão.
2. Ordenar por papel documental e cronologia. Congelar IDs, hashes e ordem das unidades que entram no pedido. Em peça longa, subdividir por seção e página com sobreposição identificável. Manter lista de unidades cobertas. Se o orçamento não permitir ler todas as unidades necessárias, registrar cobertura parcial e abstenção para o campo atingido.
3. Pedir ao modelo uma lista de candidatos com campo, valor tipado, estado e localizadores. Validar esquema, valores admitidos e existência de cada prova no conjunto enviado. Processo citado de passagem, contradição ou citação inexistente geram pendência. Guardar a resposta recebida antes de tentar reparo, vinculando qualquer tentativa subsequente.
4. Publicar candidatos para conciliação após os controles. Guardar `sem_evidencia`, `restrito`, `conflito` e `inaplicavel` separadamente do valor. Um campo monetário preserva valor decimal, moeda e unidade da prova. Zero exige evidência para o próprio zero. [Extração de mérito](../../../critica/02_modelo_e_analise/02_extracao_de_merito.md)


## Troca de modelo e cache

Exemplo de duas versões sobre os mesmos processos. Congelar a lista de candidatos à avaliação a partir do manifesto de entrega A. Criar no TOML um perfil B de mérito e dirigir o replay aos casos escolhidos. Usar a mesma seleção de texto e o mesmo esquema quando a pergunta for “qual modelo extrai melhor este campo?”. Se B também mudar o recorte de peças, identificar a comparação como mudança conjunta. A operação produz uma candidata independente e uma lista de dependências afetadas.

| Elemento | Onde guardar | Consequência de alteração ou perda |
| --- | --- | --- |
| Entrada ordenada, prompt renderizado, revisão do esquema, revisão do modelo e parâmetros semânticos | Manifesto de inferência em `data/`, sanitizado conforme o perímetro, com registro no banco | A assinatura muda quando muda um destes componentes. Mudança exclusiva no destino dos logs mantém a assinatura. |
| Resposta efetivamente usada, ID da chamada, validação e evidências | Objeto durável e recibo da tentativa | Permitem reconstruir o resultado publicado mesmo se o provedor retirar a revisão do modelo. |
| Imagens de renderização e intermediários reutilizáveis | `<paths.cache>/<stage>/<fingerprint>/` | Cache vazio pode aumentar o tempo de processamento. Reconstruir a partir do original e verificar os hashes das entradas. |
| Resposta inválida ou chamada com resultado incerto | Tentativa com estado e custo conhecido ou desconhecido | Uma resposta inválida conserva o diagnóstico. Se houver ID de pedido recuperável, reconciliar com o provedor antes de gastar com nova chamada. |

**Relatório A/B por campo.** Para cada processo e campo, alinhar valor, estado, autoridade, evidências e decisão humana de A e B. Contar acertos entre valores avaliáveis, omissões onde o gabarito dispõe de prova, valores afirmados sem suporte e abstenções corretas. Exibir numeradores, denominadores e itens excluídos. Comparar custo por caso e tempo total com o mesmo conjunto. Se B acertar mais classificações de rito e introduzir um vínculo de representação sem prova, registrar as duas diferenças separadamente. O operador pode promover o perfil de rito e manter o de representação, desde que as assinaturas e a auditoria identifiquem os dois perfis.

Para o piloto, exigir citação recuperável em cada fato crítico publicado e encaminhar conflitos de autoridade à revisão. O número mínimo de casos e a tolerância a regressão por campo são decisões de homologação. Defini-los antes de medir A e B evita escolher o critério depois de ver o resultado.

## Como trocar modelo, prompt ou parâmetro

Cada etapa declara quais entradas e parâmetros afetam seu resultado. A assinatura é SHA-256 de uma representação JSON canônica com etapa, versão do algoritmo, versão do contrato, hashes das entradas efetivas e parâmetros semânticos. Incluir dependências de execução relevantes, como versão do OCR e hash do arquivo de idioma, revisão do modelo, prompt completo, esquema de saída, dicionários, regras de recorte, temperatura e seed quando suportada. Ordenar conjuntos por identidade estável e preservar a ordem dos textos apresentados ao modelo. Guardar os valores usados junto com a assinatura. Caminho de log e número de trabalhadores pertencem ao recibo operacional.

| Mudança | Primeira unidade afetada | O que reaproveitar |
| --- | --- | --- |
| Nova peça, retificação ou mudança de acesso | Observação/versão do processo atingido | Originais antigos, páginas e análises de versões que continuam válidas. Reavaliar publicação quando o acesso mudar. |
| Idioma, DPI ou versão do OCR | Páginas elegíveis para OCR | Bytes da peça e páginas com leitura nativa válida. |
| Modelo, prompt ou esquema de mérito | Extrações que usaram aquele perfil | Listagem, captura e texto. Reabrir revisão se mudar valor ou suporte documental. |
| Dicionário de consultorias ou regra de rito | Classificação ou detector que declarou essa referência | Textos e derivados independentes. Se o dicionário expande os candidatos possíveis, reexaminar também o universo anteriormente sem ocorrência. |
| Diretório de logs ou limite de concorrência | Execução seguinte | Resultados analíticos com assinatura idêntica. |

**Exemplo de replay.** Selecionar uma publicação e congelar seus IDs de entrada. Criar perfil B com a nova revisão do modelo e executar `cade-enrich` com o mesmo manifesto, filtro de processos e perfil B. Mostrar previamente o alcance pela tabela de dependências. O comando registra os derivados afetados e reaproveita saídas válidas. Cada consumidor recalcula quando muda uma entrada que ele declarou. O relatório A/B apresenta custo, latência, fatos acrescentados ou perdidos, conflitos, citações inválidas e divergências com uma amostra revisada. Promover por produto após auditoria. Reverter exige trocar o ponteiro para uma versão aprovada compatível e registrar o motivo. Ensaios usam finalidade experimental e ficam fora da fila de envio.

Guardar a requisição sanitizada que efetivamente foi apresentada ao modelo, resposta usada, ID do provedor, revisão informada, consumo, estado de validação e hashes em área de acesso apropriado. Se o provedor expõe apenas um alias, registrar isso, atribuir uma revisão operacional ao perfil e definir quando forçar nova avaliação. A reprodução exata da ficha usa a resposta preservada. Uma nova inferência pode divergir mesmo com os mesmos parâmetros. Para repetições deliberadas, registrar a réplica na identidade da execução e conservar ambas as respostas.

[Base local para os critérios de proveniência](../../../critica/01_origem/01_preservacao_e_proveniencia.md) · [Reprodução da análise e cache](../../../critica/02_modelo_e_analise/02_extracao_de_merito.md)

**Próxima leitura** · [Montar e revisar fichas](case_review.md).
