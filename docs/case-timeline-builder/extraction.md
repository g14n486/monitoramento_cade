<!-- Gerado por `case-timeline-builder docs` a partir dos registros. Não edite à mão. -->

[Documentação](../README.md) › [case-timeline-builder](README.md) › Extração de valores e busca de participações

# Extração de valores e busca de participações

Os documentos baixados têm o texto lido (camada de texto do PDF, sem OCR e sem IA). Um valor extraído é **sempre guardado**, mesmo sem dono provado: fica com os candidatos (as partes citadas na mesma linha, parágrafo, documento ou, por último, as do processo).

## Extratores

| Extrator | Tipo de valor | Status | Por quê | Amostras |
|---|---|---|---|---|
| `cnpj` | `cnpj` | hypothesis | CNPJ com dígitos verificadores válidos; identifica a empresa sem depender do nome. | `CNPJ nº 11.222.333/0001-81`, `11222333000181` |
| `cnae_pontuado` | `cnae` | hypothesis | CNAE subclasse (7 dígitos) no formato 4711-3/02; só o formato exato é aceito para não confundir com outros números. | `CNAE principal: 4711-3/02` |
| `cnae_com_pontos` | `cnae` | hypothesis | Mesmo CNAE escrito como 47.11-3-02. | `CNAE 47.11-3-02` |
| `cnae_variante` | `cnae` | observed | Grafias que misturam as duas formas exatas (1066-0-00, 61.10-8/01) ou têm espaço depois do hífen (3513- 1/00); nunca casa uma forma exata, para o mesmo código não ser lido duas vezes. | `1066-0-00`, `61.10-8/01`, `3513- 1/00` |
| `setor_declarado` | `setor_declarado` | observed | O setor que o edital declara para a operação (um só CNAE, em qualquer das duas grafias; o edital pode listar mais de um setor sob o mesmo CNAE), ao contrário dos CNAEs de todas as empresas do grupo no formulário. | `Setor econômico envolvido: comércio atacadista de carnes bovinas e suínas e processados (CNAE 4634-6/01).`, `Setores econômicos envolvidos: comercialização de direitos de transmissão de eventos esportivos; e comercialização de direitos de publicidade, patrocínio e marketing de eventos esportivos (CNAE 93.19-1-01).`, `Setor econômico envolvido: varejo (CNAE 4711-3/02)` |
| `natureza_da_operacao` | `natureza_da_operacao` | observed | A natureza da operação que o edital declara (aquisição de controle, joint venture…), em minúsculas e sem pontuação final. | `Natureza da operação: aquisição de controle. Setor econômico envolvido: comércio`, `Natureza da operação: Joint venture;` |
| `oab_uf_antes` | `oab` | hypothesis | Inscrição na OAB (OAB/SP 123.456); liga uma pessoa a um escritório quando aparece junto do nome. | `OAB/SP 123.456`, `OAB-RJ nº 98765` |
| `oab_uf_depois` | `oab` | hypothesis | Mesma inscrição escrita como OAB 123.456/SP. | `OAB 123.456/SP` |
| `valor_em_reais` | `valor_monetario` | hypothesis | Valor em reais (faturamento, valor da operação, multa); a natureza do valor está no contexto guardado. | `faturamento de R$ 1.234.567,89`, `R$ 2 bilhões` |
| `processo_citado` | `processo_citado` | hypothesis | Número de outro processo SEI citado no texto. | `conforme o processo 08700.001354/2020-48` |
| `documento_sei_citado` | `documento_sei_citado` | hypothesis | Documento SEI citado pelo número (liga peças entre si). | `Doc. SEI nº 1745524` |

## Documentos lidos para identificar as partes (CNPJ, CNAE, valores…)

| Perfil | Tipos de documento |
|---|---|
| `ac` | `formulario_notificacao`, `notificacao`, `peticao`, `anexo`, `proposta`, `parecer`, `nota_tecnica`, `memorial`, `edital`, `despacho_sg`, `despacho_decisorio`, `despacho_conversao`, `despacho_complexidade` |
| `pp` | `formulario_notificacao`, `notificacao`, `peticao`, `anexo`, `proposta`, `parecer`, `nota_tecnica`, `memorial`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `ia` | `formulario_notificacao`, `notificacao`, `peticao`, `anexo`, `proposta`, `parecer`, `nota_tecnica`, `memorial`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `pa` | `formulario_notificacao`, `notificacao`, `peticao`, `anexo`, `proposta`, `parecer`, `nota_tecnica`, `memorial`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `apac` | `formulario_notificacao`, `notificacao`, `peticao`, `anexo`, `proposta`, `parecer`, `nota_tecnica`, `memorial`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao`, `despacho_sg` |
| `consulta` | `formulario_notificacao`, `notificacao`, `peticao`, `anexo`, `proposta`, `parecer`, `nota_tecnica`, `memorial` |
| `desconhecido` | `formulario_notificacao`, `notificacao`, `peticao`, `anexo`, `proposta`, `parecer`, `nota_tecnica`, `memorial` |

## Documentos lidos para achar consultorias e escritórios

Títulos e andamentos são sempre pesquisados. O texto só é lido nos tipos abaixo, que mudam com o perfil do caso e com o tipo da entidade no dicionário.

| Perfil | Tipo da entidade | Tipos de documento |
|---|---|---|
| `ac` | `consultoria_economica` | `parecer_economico`, `estudo`, `lista_presenca`, `ata`, `peticao`, `anexo`, `formulario_notificacao`, `proposta`, `parecer`, `nota_tecnica` |
| `ac` | `escritorio_de_direito` | `procuracao`, `substabelecimento`, `renuncia`, `revogacao`, `recibo_protocolo`, `peticao`, `formulario_notificacao`, `notificacao`, `lista_presenca`, `memorial` |
| `pp` | `consultoria_economica` | `parecer_economico`, `estudo`, `lista_presenca`, `ata`, `peticao`, `anexo`, `formulario_notificacao`, `proposta`, `parecer`, `nota_tecnica`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `pp` | `escritorio_de_direito` | `procuracao`, `substabelecimento`, `renuncia`, `revogacao`, `recibo_protocolo`, `peticao`, `formulario_notificacao`, `notificacao`, `lista_presenca`, `memorial`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `ia` | `consultoria_economica` | `parecer_economico`, `estudo`, `lista_presenca`, `ata`, `peticao`, `anexo`, `formulario_notificacao`, `proposta`, `parecer`, `nota_tecnica`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `ia` | `escritorio_de_direito` | `procuracao`, `substabelecimento`, `renuncia`, `revogacao`, `recibo_protocolo`, `peticao`, `formulario_notificacao`, `notificacao`, `lista_presenca`, `memorial`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `pa` | `consultoria_economica` | `parecer_economico`, `estudo`, `lista_presenca`, `ata`, `peticao`, `anexo`, `formulario_notificacao`, `proposta`, `parecer`, `nota_tecnica`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `pa` | `escritorio_de_direito` | `procuracao`, `substabelecimento`, `renuncia`, `revogacao`, `recibo_protocolo`, `peticao`, `formulario_notificacao`, `notificacao`, `lista_presenca`, `memorial`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `apac` | `consultoria_economica` | `parecer_economico`, `estudo`, `lista_presenca`, `ata`, `peticao`, `anexo`, `formulario_notificacao`, `proposta`, `parecer`, `nota_tecnica`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `apac` | `escritorio_de_direito` | `procuracao`, `substabelecimento`, `renuncia`, `revogacao`, `recibo_protocolo`, `peticao`, `formulario_notificacao`, `notificacao`, `lista_presenca`, `memorial`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `consulta` | `consultoria_economica` | `parecer_economico`, `estudo`, `lista_presenca`, `ata`, `peticao`, `anexo`, `formulario_notificacao`, `proposta`, `parecer`, `nota_tecnica`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `consulta` | `escritorio_de_direito` | `procuracao`, `substabelecimento`, `renuncia`, `revogacao`, `recibo_protocolo`, `peticao`, `formulario_notificacao`, `notificacao`, `lista_presenca`, `memorial`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `desconhecido` | `consultoria_economica` | `parecer_economico`, `estudo`, `lista_presenca`, `ata`, `peticao`, `anexo`, `formulario_notificacao`, `proposta`, `parecer`, `nota_tecnica`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
| `desconhecido` | `escritorio_de_direito` | `procuracao`, `substabelecimento`, `renuncia`, `revogacao`, `recibo_protocolo`, `peticao`, `formulario_notificacao`, `notificacao`, `lista_presenca`, `memorial`, `defesa`, `recurso`, `embargos`, `representacao`, `denuncia`, `despacho_instauracao` |
