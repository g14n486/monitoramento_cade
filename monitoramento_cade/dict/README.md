# dict/: dicionários editáveis

Listas que dizem às etapas do projeto **quem procurar** nos processos. Servem a qualquer etapa, não só à linha do tempo. Edite no Excel, no LibreOffice ou no Google Planilhas e salve como **CSV (UTF-8)**; não é preciso mexer no código. O caminho da pasta está em `config.toml` (`[paths] dict`).

Regras gerais: a primeira linha é o cabeçalho e **não pode mudar**; vários valores na mesma célula se separam por `|`; as colunas se separam por `;` (padrão do Excel em português) ou `,`.

| Arquivo | O que lista | Colunas |
|---|---|---|
| `escritorios_de_direito.csv` | escritórios de advocacia | `nome;apelidos;dominios;pessoas` |
| `consultorias_economicas.csv` | consultorias econômicas | `nome;apelidos;dominios;pessoas` |
| `termos_de_rito.csv` | palavras que sugerem rito, complexidade, conversão e prazo | `assunto;termos;tipos_de_documento` |
| `setores_cnae.csv` | seções da CNAE 2.0 e as divisões (dois primeiros dígitos do CNAE) de cada uma; liga o CNAE do Edital ao setor | `secao;nome;divisao_de;divisao_ate` |
| `cnae_subclasses.csv` | tabela **oficial** das subclasses da CNAE (código, descrição, divisão e seção); um CNAE lido que não está nela recebe a nota `formato.cnae_inexistente`. Não se edita à mão: vem do IBGE | `subclasse;descricao;divisao;secao` |
| `prazos_legais.csv` | prazos fixados em lei, em dias, **com a base legal**; sem base legal a linha é recusada | `chave;dias;base_legal` |
| `termos_de_analise.csv` | tópicos analíticos a acompanhar ao longo do processo (hoje `mercado_relevante`); só localizam passagens, nunca decidem regra nem alimentam pacotes de IA | `assunto;termos;tipos_de_documento` |
| `termos_de_fases.csv` | palavras que sugerem instauração, arquivamento, TCC, condenação etc. | `assunto;termos;tipos_de_documento` |
| `correcoes.csv` (opcional, ainda não existe) | correções de uma pessoa a um campo da ficha do processo; vencem qualquer leitura do modelo e sobrevivem a qualquer releitura ([leitura por documento](../docs/leitura_por_documento.md#correções-humanas-dictcorrecoescsv)) | `processo;campo;valor;autor;data;motivo` |

- **`nome`:** o nome pelo qual a entidade será chamada nas consultas; um nome vale uma única linha, em um único arquivo.
- **`apelidos`:** outras grafias (`LCA`, `FFU`). Ajudam a achar a entidade no texto e a ligar uma consultoria à parte que ela atende.
- **`dominios`:** só o que vem depois do `@` (ex.: `lcaconsultores.com.br`). Em vários documentos aparece o e-mail de alguém da empresa; o domínio liga o e-mail à entidade. Isso vale como **indício**, não como prova.
- **`pessoas`:** nomes completos (nome e sobrenome) de quem você já sabe que trabalha ali. Quem aparece num documento conta como a entidade.

Empresas e CNAEs **não** são listados aqui: as partes vêm da base de dados (coletadas do SEI) e os CNAEs são lidos dos documentos.

Para conferir: `uv run case-timeline-builder dictionaries` (se algo estiver errado, a mensagem diz o arquivo e a linha). Para aplicar: `uv run case-timeline-builder build`. Depois, `participations --entity "LCA Consultores"` mostra os documentos em que a entidade aparece.

Fontes dos dados iniciais: nomes de sócios e advogados vêm de perfis públicos (Chambers, Legal 500, GRI); o domínio `magalhaesdias.com.br` foi confirmado nos documentos do processo 08700.003978/2026-95; o domínio da LCA **não foi confirmado** em documento algum, confira.

## Sugestões e versões

**`sugestoes.csv`** guarda as sugestões de apelido, domínio ou entidade nova que a IA achou nos documentos. Quem escreve nele são os comandos. Você só preenche `decisao` (`aceitar` ou `rejeitar`) e, se quiser, `motivo`. Cada linha traz a prova (`processo`, `documento`, `pagina`, `trecho`) e o impacto medido (`impacto_participacoes`, `impacto_processos`, `exemplos`). Nenhuma linha é apagada: uma sugestão rejeitada não volta.

```bash
uv run case-timeline-builder dict impact      # preenche o impacto das sugestões pendentes
uv run case-timeline-builder dict apply       # leva as aceitas ao CSV certo, só na linha da entidade; tudo ou nada
uv run case-timeline-builder dict status      # o que mudou desde a última versão
uv run case-timeline-builder dict version --autor <nome> --mensagem "o que mudou e por quê"
git add dict && git commit                    # o git guarda o histórico durável
```

Se um arquivo se perder: `dict restore` (da base) ou, se a base se perder, `dict rebuild-history` (do git). Veja [o desenho](../docs/plano_dicionario_dinamico.md).

## Dicionários de termos (para auditar, não para decidir)

`termos_de_rito.csv` e `termos_de_fases.csv` dizem **onde olhar**: cada linha é um `assunto` (ex.: `rito_ordinario`), os `termos` que o sugerem (separados por `|`, sem diferenciar maiúsculas nem acentos) e, opcionalmente, os `tipos_de_documento` em que procurar (vazio = todos). Uma palavra encontrada **não prova nada**: serve para você conferir o contexto.

```bash
uv run case-timeline-builder mentions 08700.000726/2021-08 --summary                      # quantas menções, por assunto e tipo de documento
uv run case-timeline-builder mentions 08700.000726/2021-08 --topic rito_ordinario --kind despacho_sg --uncovered
```

Cada menção traz o documento SEI, o tipo, a data, a página, o trecho antes e depois e `covered_by`: a regra de texto que já lê aquele trecho (vazio = nenhuma regra lê, então é candidata a regra nova ou é ruído). Os tipos de documento válidos são os de `docs/case-timeline-builder/triggers.md`.

Fontes: `cnae_subclasses.csv` foi baixado em 10/12/2026 da API de serviços de dados do IBGE (`https://servicodados.ibge.gov.br/api/v2/cnae/subclasses`, mantida pela Concla), com autorização do responsável. São 1.332 subclasses nas mesmas 87 divisões de `setores_cnae.csv`. A API não informa a versão da CNAE; para atualizar, baixar de novo e conferir a diferença. `setores_cnae.csv` foi gerado da tabela de estrutura da CNAE 2.0 (2ª edição, IBGE/Concla, atualizada em 09/06/2015); as faixas foram conferidas contra o documento (21 seções, 87 divisões). `prazos_legais.csv` traz só prazos cuja norma foi conferida: o prazo de 30 dias do rito sumário **não** consta porque a norma vigente (Resolução Cade nº 33/2022) não foi confirmada.
