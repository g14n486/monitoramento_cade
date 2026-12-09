# dict/: dicionários editáveis

Listas que dizem às etapas do projeto **quem procurar** nos processos. Servem a qualquer etapa, não só à linha do tempo. Edite no Excel, no LibreOffice ou no Google Planilhas e salve como **CSV (UTF-8)**; não é preciso mexer no código. O caminho da pasta está em `config.toml` (`[paths] dict`).

Regras gerais: a primeira linha é o cabeçalho e **não pode mudar**; vários valores na mesma célula se separam por `|`; as colunas se separam por `;` (padrão do Excel em português) ou `,`.

| Arquivo | O que lista | Colunas |
|---|---|---|
| `escritorios_de_direito.csv` | escritórios de advocacia | `nome;apelidos;dominios;pessoas` |
| `consultorias_economicas.csv` | consultorias econômicas | `nome;apelidos;dominios;pessoas` |

- **`nome`:** o nome pelo qual a entidade será chamada nas consultas; um nome vale uma única linha, em um único arquivo.
- **`apelidos`:** outras grafias (`LCA`, `FFU`). Ajudam a achar a entidade no texto e a ligar uma consultoria à parte que ela atende.
- **`dominios`:** só o que vem depois do `@` (ex.: `lcaconsultores.com.br`). Em vários documentos aparece o e-mail de alguém da empresa; o domínio liga o e-mail à entidade. Isso vale como **indício**, não como prova.
- **`pessoas`:** nomes completos (nome e sobrenome) de quem você já sabe que trabalha ali. Quem aparece num documento conta como a entidade.

Empresas e CNAEs **não** são listados aqui: as partes vêm da base de dados (coletadas do SEI) e os CNAEs são lidos dos documentos.

Para conferir: `uv run case-timeline-builder dictionaries` (se algo estiver errado, a mensagem diz o arquivo e a linha). Para aplicar: `uv run case-timeline-builder build`. Depois, `participations --entity "LCA Consultores"` mostra os documentos em que a entidade aparece.

Fontes dos dados iniciais: nomes de sócios e advogados vêm de perfis públicos (Chambers, Legal 500, GRI); o domínio `magalhaesdias.com.br` foi confirmado nos documentos do processo 08700.003978/2026-95; o domínio da LCA **não foi confirmado** em documento algum, confira.
