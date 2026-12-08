# Publicar a base final

[Índice](../../README.md) · [Etapa anterior](../release_audit/README.md)

Publicar separadamente a base determinística e a versão enriquecida. O quadro de etapas abaixo descreve a linhagem completa das duas entregas. Na primeira, as linhas de leitura e extração abrangem apenas texto nativo e regras. O manifesto identifica o tipo de entrega e, na segunda, a versão determinística de origem.

Lê candidata e auditoria aprovadas. Materializa as oito tabelas em .parquet com compressão ZSTD, colunas tipadas, identificadores como strings e nulos nativos. manifest.json registra esquema, corte, versão, linhas, bytes e SHA-256 por arquivo. Fichas em `.md` e amostras em `.csv` UTF-8 podem ser geradas a partir dos dados publicados. Planilhas `.xlsx` entram quando solicitadas. A promoção atualiza o ponteiro SQL atomicamente. O editorial consome eventos dessa publicação.

## O que o analista recebe

Cada entrega contém um conjunto coerente de tabelas Parquet sob `<paths.data>/releases/<product>/<version>/`, com manifesto, corte das fontes e recibo de auditoria. O relatório de cobertura também pode ser entregue para uma rodada parcial, com identificação própria. No servidor, os mesmos contratos podem ser oferecidos como visões SQL. Em consultas que abrangem várias entregas, combinar `publicacao_id` com as chaves abaixo para que as linhas pertençam ao mesmo corte.

| Tabela publicada    | Uma linha por                                                                                      | Colunas de negócio e como usá-las                                                                                                                                                                                                                                                                                                                            |
| ------------------- | -------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `processos`         | Processo no corte, chave `processo_id`                                                             | `numero_processo`, `tipo_sei`, `classe`, `data_autuacao`, `url_processo`, `inventario_observado_em`, `cobertura_documental`, `situacao`, `rito_vigente`, `decisao_resultado`, `decisao_instancia`. Para as quatro conclusões analíticas, expor também o respectivo `<campo>_valor_atributo_versao_id`.                                                       |
| `pecas`             | Item identificado no inventário de referência do processo, chave `peca_id` no corte                | `processo_id`, `sei`, `titulo_fonte`, `data_documento`, `unidade_sei`, `url_documento`, `acesso_observado`, `observado_em`, `versao_peca_id`, `sha256_original`, `formato`, `cobertura_leitura`. Uma peça restrita pode ter linha de inventário com versão e hash nulos. As provas citam a versão exata, inclusive uma versão anterior à observada no corte. |
| `partes`            | Participação de uma parte em um papel no processo, chave `participacao_id`                         | `processo_id`, `parte_id`, `nome_na_fonte`, `nome_canonico`, `papel_processual`, `posicao_na_operacao`, `valor_atributo_versao_id`. Uma empresa pode ser requerente no processo e adquirente na operação. Exportar a participação mesmo quando ainda não se conhece seu representante.                                                                       |
| `eventos`           | Ato processual identificado, chave `evento_id`                                                     | `processo_id`, `tipo_evento`, `data_ato`, `data_publicacao_ato`, `observado_em`, `autoridade`, `vigencia`, `valor_atributo_versao_id`. Duas decisões em datas distintas continuam consultáveis na cronologia.                                                                                                                                                |
| `atuacoes`          | Atuação identificada, chave `atuacao_id`                                                           | `processo_id`, `ator_id`, `nome_ator`, `natureza_atuacao`, `participacao_id` quando houver prova de cliente, `inicio_vigencia`, `fim_vigencia`, `grau_evidencia`, `valor_atributo_versao_id`. Permite consultar representação, parecer e reunião e calcular participação de mercado.                                                                         |
| `valores_atributos` | Versão de afirmação ou de estado informacional incluída no corte, chave `valor_atributo_versao_id` | `processo_id`, `campo`, `sujeito_id` quando aplicável, valor tipado, `estado_informacao`, `metodo_origem`, `extracao_id` quando aplicável, `perfil_origem`, `regra_versao`, `revisao_id` quando houver, `estado_revisao`. Uma retificação gera nova versão rastreável.                                                                                       |
| `evidencias`        | Ligação entre versão de fato e prova, chave composta `(valor_atributo_versao_id, evidencia_id)`    | `versao_peca_id`, `sei`, `representacao_id`, `metodo_leitura`, `hash_texto`, `localizador`, `inicio`, `fim`, `citacao`, `funcao`. O localizador identifica página, bloco, célula ou membro de arquivo. Cada prova recupera a versão citada no catálogo durável.                                                                                              |
| `cobertura`         | Tipo de busca dentro de uma janela e rodada, chave `janela_id`                                     | `rodada_id`, `tipo_sei`, `inicio_janela`, `fim_janela`, `estado_busca`, `total_informado_fonte`, `processos_distintos_observados`, `pecas_pendentes`, `motivo_pendencia`. Uma janela vazia confirmada tem zero processos. Uma página sem resposta deixa o total desconhecido.                                                                                |

Números de processo e SEI são texto. Datas de atos preservam a precisão dada pela fonte. Instantes de observação têm fuso. No Parquet de fatos, propor colunas de valor mutuamente exclusivas (`valor_codigo`, `valor_texto`, `valor_decimal`, `valor_data`, `valor_booleano`) e unidade ou moeda quando aplicável. Um fato com valor conhecido preenche uma coluna de valor. Ausência de prova, acesso restrito, conflito e inaplicabilidade têm valor nulo e motivo explícito. Um campo fora da cobertura da classe é identificado no dicionário versionado do manifesto. Esse dicionário permite distinguir um campo ainda fora do piloto de uma análise concluída sem evidência.

Originais e representações completas ficam no acervo durável. Tentativas, parâmetros de modelo, respostas completas, revisões e recibos ficam no catálogo e nos artefatos da execução. Os IDs publicados permitem ao operador autorizado recuperar esse histórico. Fichas Markdown materializam fatos do corte. Amostras e planilhas carregam a versão que lhes deu origem. [Entregas documentadas na pasta](../../../00_documentacao/03_mercado/08_entregar_bases.md) · [Dicionário de campos de referência](../../../2026_Monitoramento_CADE/04_fichas/05_templates/dicionario-campos.md)


## Um exemplo do início ao fim

Exemplo fictício de um processo identificado como `P1`. O inventário traz a peça `D7`, cujo despacho digitalizado na página 2 determina a passagem ao rito ordinário. A extração gera o candidato `F9`, e a revisão confirma que o ato se refere ao próprio processo.

| Momento | O que se consegue afirmar sobre P1 |
| --- | --- |
| Após a descoberta | `numero_processo` e `tipo_sei=AC sumário` foram observados. O rito atual ainda depende do exame dos atos. |
| Após captura e leitura | A versão `D7-v1` aponta ao original. O texto `T4` tem página 2, método OCR e hash reproduzível. |
| Após extração | `F9` propõe o evento de conversão, aponta à página 2 de `T4` e registra `metodo_origem=llm` e o perfil utilizado. |
| Após revisão e conciliação | A revisão aceita `F9`. O evento `E2` referencia esse fato. A regra gera `F10` para o rito vigente e registra sua dependência de `F9` e a prova da peça. |
| Na versão publicada | A linha de P1 mostra `tipo_sei=AC sumário`, `rito_vigente=ordinario` e `rito_vigente_valor_atributo_versao_id=F10`. As tabelas de fatos e evidências permitem recuperar o trecho. O manifesto informa a versão da base consultada. |

**Teste de aceite.** Trocar apenas o perfil de mérito e repetir o exemplo. A nova extração reutiliza P1, D7-v1 e T4, cria um candidato identificável com o novo perfil e passa pelos mesmos controles. A comparação entre entregas indica se o rito, o evento ou sua evidência mudou. Uma nova resposta do modelo para o mesmo ato mantém a chave editorial do evento. [Reprocessamento por perfil](../information_extraction/README.md#troca-de-modelo-e-cache)

## Manifesto e promoção

O manifesto v1 identifica produto, perímetro, versão do esquema, candidata, versão anterior esperada, corte das entradas, cobertura por tipo, regras e arquivos. Cada arquivo possui caminho relativo, hash, bytes e contagem de registros. Contar linhas por arquivo separadamente de processos distintos no conjunto. O relatório de auditoria referencia o hash do manifesto candidato. O recibo de publicação referencia ambos, evitando dependência circular de hashes.

A publicação usa a trava da instalação. Preparar e conferir os arquivos antes da transação que atualiza o ponteiro SQLite. Se o ponteiro tiver mudado desde o preparo da candidata, reavaliar contra a versão vigente antes de publicar. No teste, interromper antes da promoção e verificar que a entrega vigente continua legível.

## Arquivos e granularidade

O dicionário da entrega detalha as colunas, chaves e a origem de cada grupo de campos. [Base final e uso de inteligência artificial](plan/stages/dataset_publication/README.md)

| Arquivo proposto em uma entrega              | Uma linha representa                                                 | Chave ou vínculo de reconciliação                                                                                              |
| -------------------------------------------- | -------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `processos.parquet`                          | Um processo dentro do corte                                          | Número normalizado, classe, situação, cobertura e versão publicada.                                                            |
| `pecas.parquet` | Uma peça identificada no inventário de referência do processo | ID da peça, processo, SEI, acesso e versão documental disponível. |
| `partes.parquet` | Uma participação de parte em um papel no processo | ID da participação, processo, parte, posição na operação e fato de suporte. |
| `eventos.parquet`                            | Um ato processual identificado                                       | ID do evento, processo, tipo, datas e vigência. A chave de negócio do evento permanece estável quando muda a redação da ficha. |
| `atuacoes.parquet`                           | Um vínculo de ator, parte quando comprovada, papel e vigência        | ID de atuação, ator, processo, natureza e estado da prova.                                                                     |
| `valores_atributos.parquet` e `evidencias.parquet`       | Uma versão de fato e, na segunda tabela, uma ligação de fato a prova | ID da versão, ID da peça, versão documental, localizador e hash do texto.                                                      |
| `cobertura.parquet`                          | Uma unidade de cobertura por tipo e janela                           | Esperados quando conhecidos, observados, pendências e motivo.                                                                  |
| `amostras.xlsx`, fichas Markdown e manifesto | Recorte para conferência, ficha por processo e índice da versão      | Registrar filtro da amostra, IDs das linhas e hashes dos arquivos.                                                             |

**Exemplo de indicador de atuação.** Em três processos comparáveis, P1 tem um parecer assinado por Alfa e Beta, P2 tem dois pareceres de Alfa e P3 tem somente reunião com Beta. O denominador de processos com parecer grau 1 é 2. Alfa tem dois processos e participação de 100%. Beta tem um processo e 50%. Registrar classe, período, critério de inclusão e denominador na entrega. Denominador zero retorna participação indisponível. Essa fixture detecta contagem por peça, rateio de coautoria e inclusão indevida de presença. [Metodologia do indicador](../../../2026_Monitoramento_Mercado_Cade/00_guia/METODOLOGIA_E_GOVERNANCA.md)


**Próxima leitura** · [Entregar o informe editorial](../editorial_delivery/README.md).
