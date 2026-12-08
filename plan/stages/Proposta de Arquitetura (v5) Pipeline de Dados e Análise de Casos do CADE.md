
> **Princípio desta versão:** cada informação existe em **um único lugar**. O que pode ser calculado a partir de outro dado não é gravado. O modelo permite cruzar casos por consultoria, escritório, pessoa (advogado ou economista), empresa (CNPJ) e setor.
> 
> **Legenda:** 🆕 novo em relação ao documento original · ✏️ alterado.
## 1. Visão Geral e Premissas

- **Arquivos pesados no disco**, organizados só por processo (sem subpastas por tipo).
- **Banco SQL unificado** (relacional + `VECTOR` nativo: Azure SQL/SQL Server, `pgvector` ou `sqlite-vec`).
- **Extração de mérito sem RAG:** variáveis estruturadas vêm das peças relevantes completas; o RAG complementa perguntas abertas.
- **Dado público separado do interno:** `atuacao_interna` nunca é sobrescrita pelo coletor.
- **Uma entidade, um registro:** empresas, escritórios, consultorias, associações e órgãos em `organizacoes`; advogados e economistas em `pessoas`. Todo vínculo com casos passa pelas tabelas de relação, nunca por texto solto.
- **Identidade por CNPJ primeiro, nome depois.**

### Legenda de origem

|Código|Significado|
|---|---|
|**COLETA**|Parsing determinístico da página do SEI|
|**REGRA**|Regex ou regra sobre texto já coletado|
|**IA**|LLM com _Structured Outputs_ (JSON Schema rígido), com `evidencia_textual` e `confianca`|
|**ENRIQ.**|Fonte externa (base pública de CNPJ da Receita Federal)|
|**DERIVADO**|Calculado por SQL|
|**CONFIG** / **MANUAL**|Tabela de configuração / curadoria humana|

_"X (fallback IA)"_ = regra primeiro, IA só quando a regra não resolve. Campos extraídos por IA usam os estados `NULL` (não encontrado), `ACESSO_RESTRITO` e `NAO_APLICAVEL`.

---

## 2. Organização no Disco

text

```text
data/
├── raw/
│   └── 08700.002228_2024_34/
│       ├── 1370648.pdf
│       └── ...
└── pipeline.db
```

---

## 3. Relações para Cruzamento 🆕

possuipossuienvolveenvolveclassificado_emanalisado_emdividido_eme_lista_de_presencatematua_comoempregatematuaparticipaexecutada porprocessosdocumentosandamentosprocesso_atoresprocesso_pessoasprocesso_setoresresultadosdocumento_chunksreunioesreuniao_participantesorganizacoespessoasorganizacao_aliases

**Como funciona:** `processo_atores` guarda, numa só tabela, as **partes** do caso (com papel e lado) e os **representantes** de cada parte (escritório ou consultoria, apontando para a parte representada). `processo_pessoas` liga advogados e economistas ao caso e, quando conhecido, ao representante pelo qual atuam. Com isso, "consultoria + escritório + empresa + setor" vira um `EXISTS` por filtro (seção 8).

---

## 4. Modelo de Dados e Dicionário de Variáveis

**Convenções de formato**

| Tipo                    | Formato padrão                                                                                                                                         |
| ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `numero_processo`       | `VARCHAR(20)`, regex `^\d{5}\.\d{6}/\d{4}-\d{2}$` (ex.: `08700.002228/2024-34`)                                                                        |
| `id_documento_sei`      | `VARCHAR(10)`, só dígitos; texto, nunca inteiro                                                                                                        |
| Data / data-hora        | `DATE` ISO 8601 / `TIMESTAMP` sem fuso (horário de Brasília, como no SEI)                                                                              |
| `cnpj`                  | `CHAR(14)`, sem pontuação, maiúsculas, aceita CNPJ alfanumérico (novas inscrições a partir de jul/2026); validar dígitos verificadores; nunca numérico |
| `cnae`                  | `CHAR(7)`, só dígitos                                                                                                                                  |
| `oab_uf` / `oab_numero` | `CHAR(2)` maiúsculo / `VARCHAR(10)` só dígitos                                                                                                         |
| `email`                 | `VARCHAR(254)`, minúsculas                                                                                                                             |
| Nome                    | `VARCHAR(255)`, Unicode NFC                                                                                                                            |
| Valor monetário         | `DECIMAL(18,2)`, em reais                                                                                                                              |
| Confiança               | `DECIMAL(3,2)`, 0,00 a 1,00                                                                                                                            |
| JSON                    | `JSON` com validação (`ISJSON`)                                                                                                                        |

### Bloco A: Controle e Metadados do SEI

#### A1. `processos` ✏️

|Campo|Tipo / Formato|Domínio / Regra|Origem|
|---|---|---|---|
|`numero_processo` **PK**|`VARCHAR(20)`|—|COLETA|
|`tipo`|`VARCHAR(2)`|`AC`, `PP`, `IA`, `PA` (**fase atual**; o histórico está em `andamentos.tipo_evento`)|COLETA|
|`rito` ✏️|`VARCHAR(15)`|`Sumário`, `Ordinário`, `NAO_APLICAVEL`|COLETA (fallback IA)|
|`data_registro`|`DATE`|Autuação. Imutável|COLETA|
|`data_decisao` 🆕|`DATE`, nullable|`NULL` em tramitação|REGRA (evento de decisão)|
|`status_caso`|`VARCHAR(15)`|`em_tramitacao`, `encerrado`|REGRA|
|`ultima_checagem`|`TIMESTAMP`|Controle do incremental|COLETA|

#### A2. `documentos` ✏️

|Campo|Tipo / Formato|Domínio / Regra|Origem|
|---|---|---|---|
|`id_documento_sei` **PK**|`VARCHAR(10)`|—|COLETA|
|`numero_processo` **FK**|`VARCHAR(20)`|—|COLETA|
|`origem`|`VARCHAR(12)`|`sei_publico`, `interno`|COLETA / MANUAL|
|`titulo_sei`|`VARCHAR(500)`|—|COLETA|
|`data_documento`|`DATE`|—|COLETA|
|`unidade`|`VARCHAR(20)`|`PROT`, `SG`, `SGA1`, `SGA2`, `CGAA1`, `CGAA11`, `DIAP`, `DEE`, `PROCADE`, `MPF`, `Tribunal`…|COLETA|
|`categoria` ✏️|`VARCHAR(25)`|`peca_inicial`, `peticao`, `procuracao`, `nota_tecnica`, `nota_tecnica_dee`, `despacho_sg`, `decisao_sg`, `parecer_sg`, `parecer_economico`, `parecer_partes`, `voto`, `lista_presenca`, `questionario`, `oficio`, `administrativo`|IA (título + 1ª página)|
|`finalidade` ✏️|`VARCHAR(10)`|`merito` (Etapa 3), `entidades` (Etapa 4), `ambos`, `nenhuma` (substitui `relevante`)|IA (triagem)|
|`id_organizacao_autora` 🆕 **FK**|`INT`, nullable|Quem produziu a peça (consultoria do parecer, parte peticionante)|IA (título + 1ª página)|
|`cancelado`|`BOOLEAN`|`1` se constar "Cancelado documento" nos andamentos|REGRA|
|`caminho_pdf`|`VARCHAR(500)`|—|COLETA|

#### A3. `documento_chunks` _(vetorial; só `finalidade` em `merito`/`ambos`)_

|Campo|Tipo / Formato|Regra|Origem|
|---|---|---|---|
|`id_chunk` **PK**|`VARCHAR(40)`|—|DERIVADO|
|`id_documento_sei` **FK**|`VARCHAR(10)`|Único vínculo (metadados via `JOIN`)|DERIVADO|
|`ordem`|`INT`|—|DERIVADO|
|`texto`|`TEXT`|500–800 tokens, _overlap_ 10–15%, cabeçalho `[Processo \| Peça \| Seção]`|DERIVADO|
|`embedding`|`VECTOR(n)`|Dimensão conforme o modelo|IA (embeddings)|

#### A4. `andamentos` 🆕 _(Lista de Andamentos integral; substitui `timeline_eventos`)_

|Campo|Tipo / Formato|Regra|Origem|
|---|---|---|---|
|`id_andamento` **PK**|`BIGINT` auto|—|—|
|`numero_processo` **FK**|`VARCHAR(20)`|—|COLETA|
|`data_hora`|`TIMESTAMP`|—|COLETA|
|`unidade`|`VARCHAR(20)`|—|COLETA|
|`descricao`|`TEXT`|Texto integral|COLETA|
|`usuario`|`VARCHAR(80)`, nullable|Login citado|REGRA|
|`id_documento_sei` **FK**|`VARCHAR(10)`, nullable|De "Documento NNNNNNN"|REGRA|
|`tipo_evento`|`VARCHAR(30)`, nullable|`NULL` = ruído administrativo. Marcos: `abertura`, `instauracao_pp`, `instauracao_ia`, `instauracao_pa`, `diligencia`, `emenda_peticao`, `ingresso_terceiro`, `parecer_economico`, `atuacao_dee`, `declaracao_complexidade`, `medida_preventiva`, `reuniao`, `decisao_sg`, `remessa_tribunal`, `julgamento`, `arquivamento`|REGRA (fallback IA)|
|`hash_dedup`|`CHAR(64)` **UNIQUE**|Idempotência|DERIVADO|

#### A5. `organizacoes` 🆕 _(empresas, escritórios, consultorias, associações e órgãos)_

| Campo                          | Tipo / Formato            | Domínio / Regra                                                     | Origem                                       |
| ------------------------------ | ------------------------- | ------------------------------------------------------------------- | -------------------------------------------- |
| `id_organizacao` **PK**        | `INT` auto                | —                                                                   | —                                            |
| `nome_canonico`                | `VARCHAR(255)` **UNIQUE** | Ex.: `BMA Advogados`, `LCA`, `Alelo`                                | MANUAL (sugerido por IA)                     |
| `tipo`                         | `VARCHAR(15)`             | `parte`, `escritorio`, `consultoria`, `associacao`, `orgao_publico` | IA (revisável)                               |
| `cnpj`                         | `CHAR(14)`, nullable      | `NULL` para estrangeiras e órgãos sem CNPJ                          | REGRA + IA (documento); ENRIQ. (confirmação) |
| `razao_social`                 | `VARCHAR(255)`, nullable  | —                                                                   | ENRIQ.                                       |
| `cnae_principal`               | `CHAR(7)`, nullable       | —                                                                   | ENRIQ.                                       |
| `situacao_cadastral`           | `VARCHAR(15)`, nullable   | `ativa`, `baixada`, `suspensa`, `inapta`, `nula`                    | ENRIQ.                                       |
| `data_enriquecimento`          | `DATE`, nullable          | Última consulta externa                                             | ENRIQ.                                       |
| `id_grupo_economico` ✏️ **FK** | `INT`, nullable           | Organização controladora (auto-referência)                          | MANUAL (sugerido por IA)                     |
| `pais`                         | `CHAR(2)`                 | ISO 3166-1 (padrão `BR`)                                            | IA / MANUAL                                  |
| `dominios_email`               | `JSON` (array), nullable  | Domínios do escritório/consultoria                                  | COLETA (acessos externos) + MANUAL           |
| `validada`                     | `BOOLEAN`                 | `0` = criada automaticamente, aguardando revisão                    | MANUAL                                       |

> **Resolução de identidade (uma única vez, aqui):** CNPJ completo → raiz do CNPJ (mesma empresa, outra filial) → alias de nome → similaridade com revisão humana. Só o último passo cria `validada = 0`. O CNPJ costuma constar no formulário de notificação das ACs e nas procurações: a **regex** o captura e a **IA** o associa à parte correta.

**`organizacao_aliases`** 🆕: `alias_normalizado` **PK** `VARCHAR(255)` (sem acento, minúsculas, sem sufixo societário; inclui a forma normalizada do nome canônico), `id_organizacao` **FK**. Origem: IA (sugestão) + MANUAL (aprovação).

#### A6. `pessoas` 🆕 _(advogados, economistas e outros)_

|Campo|Tipo / Formato|Regra|Origem|
|---|---|---|---|
|`id_pessoa` **PK**|`INT` auto|—|—|
|`nome`|`VARCHAR(255)`|—|COLETA (e-mail de acesso externo) / IA (assinaturas, listas de presença)|
|`tipo`|`VARCHAR(12)`|`advogado`, `economista`, `outro`|IA|
|`email`|`VARCHAR(254)`, nullable, **UNIQUE**|—|COLETA ("Disponibilizado acesso externo")|
|`oab_uf`, `oab_numero`|`CHAR(2)`, `VARCHAR(10)`, nullable|Só advogados; `UNIQUE` em conjunto quando preenchidos|REGRA + IA (assinaturas)|
|`id_organizacao` **FK**|`INT`, nullable|Afiliação atual (escritório, consultoria ou empresa)|REGRA (domínio do e-mail) / IA|
|`validada`|`BOOLEAN`|—|MANUAL|

#### A7. `processo_atores` 🆕 _(partes e representantes do caso, numa só tabela)_

| Campo                           | Tipo / Formato           | Domínio / Regra                                                                                                                                                 | Origem                 |
| ------------------------------- | ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------- |
| `id_vinculo` **PK**             | `BIGINT` auto            | —                                                                                                                                                               | —                      |
| `numero_processo` **FK**        | `VARCHAR(20)`            | —                                                                                                                                                               | COLETA                 |
| `id_organizacao` **FK**         | `INT`                    | A parte **ou** o representante                                                                                                                                  | COLETA (autuação) + IA |
| `papel`                         | `VARCHAR(22)`            | Partes: `requerente`, `adquirente`, `vendedor`, `empresa_alvo`, `denunciante`, `representada`, `terceiro_interessado`, `orgao`. Representantes: `representante` | COLETA (fallback IA)   |
| `lado`                          | `CHAR(1)`, nullable      | `A` ou `B` (só partes; `NULL` em AC com partes lado a lado)                                                                                                     | COLETA (fallback IA)   |
| `id_representado` **FK**        | `INT`, nullable          | Só em `representante`: a parte defendida                                                                                                                        | IA                     |
| `id_documento_sei_fonte` **FK** | `VARCHAR(10)`, nullable  | Peça que comprova o vínculo; `NULL` = inferido por acesso externo                                                                                               | IA / REGRA             |
| `confianca`                     | `DECIMAL(3,2)`, nullable | Só nas linhas extraídas por IA                                                                                                                                  | IA                     |
| `validado`                      | `BOOLEAN`                | `1` após revisão humana                                                                                                                                         | MANUAL                 |

> Escritório ou consultoria? Vem de `organizacoes.tipo` do representante, sem coluna própria. Unicidade: (`numero_processo`, `id_organizacao`, `COALESCE(id_representado, 0)`). Uma consultoria que atua por duas partes gera duas linhas `representante`.

#### A8. `processo_pessoas` 🆕 _(advogados e economistas no caso)_

| Campo                       | Tipo / Formato          | Regra                                                                               | Origem                      |
| --------------------------- | ----------------------- | ----------------------------------------------------------------------------------- | --------------------------- |
| `numero_processo` **PK/FK** | `VARCHAR(20)`           | —                                                                                   | —                           |
| `id_pessoa` **PK/FK**       | `INT`                   | —                                                                                   | —                           |
| `funcao` **PK**             | `VARCHAR(25)`           | `acesso_externo`, `advogado_signatario`, `advogado_constituido`, `economista_autor` | REGRA (acesso externo) / IA |
| `id_vinculo` **FK**         | `BIGINT`, nullable      | Representante (em `processo_atores`) pelo qual a pessoa atua                        | IA                          |
| `status_acesso`             | `VARCHAR(10)`, nullable | `ativo`, `cancelado` (só em `acesso_externo`; a data está em `andamentos`)          | REGRA                       |

> `acesso_externo` é **indício** de representação, não prova.

#### A9. `processo_setores` 🆕 _(setor do mercado analisado; N:N)_

|Campo|Tipo / Formato|Regra|Origem|
|---|---|---|---|
|`numero_processo` **PK/FK**|`VARCHAR(20)`|—|—|
|`setor_economico` **PK**|`VARCHAR(40)`|Valor de `cnae_setor_map`|IA|
|`principal`|`BOOLEAN`|Um principal por caso|IA|

> **Dois setores, duas perguntas:** `processo_setores` responde "casos do setor X". O setor da **empresa** vem do CNAE (`cnae_setor_map`). Podem divergir.

#### A10. `processos_relacionados`

`numero_processo_pai` **FK**, `numero_processo_filho`, `tipo_relacao` (`apartado_restrito`, `conexo`). Origem: COLETA / REGRA.

#### A11. Tabelas de configuração (CONFIG)

- **`cnae_setor_map`**: `cnae_divisao` `CHAR(2)` **PK**, `setor_economico` `VARCHAR(40)`. Referência inicial de 8 grupos: Energia & Petróleo; Saúde & Farma; Serviços Financeiros; Agronegócio & Alimentos; Tecnologia & Telecom; Infraestrutura & Logística; Varejo & Consumo; Química & Mineração. **Revisar a granularidade.**
- **`etapas_catalogo`**: `segmento` + `ordem` **PK**, `titulo`, `evento_gatilho` (valor de `andamentos.tipo_evento`). IA (7 etapas): Protocolo → Triagem → PP → Instauração de IA → Instrução Probatória → Nota Técnica Final SG → Tribunal/Encerramento. AC Sumário (4), AC Ordinário (5) e PA (5) seguem o mesmo princípio.
- **`prazos_legais`**: `segmento` **PK** (`AC Sumário`, `AC Ordinário`, `AC Complexo`, `IA`, `PA`), `dias_legais` `INT` nullable.
    
    > ⚠️ Comparar duração corrida com o prazo ignora suspensões e prorrogações. Se o "% no prazo" for divulgado, registrar `suspensao_prazo` como `tipo_evento` e validar a regra com o jurídico.
    

---

### Bloco B: Extração de Mérito e Cache (Com LLM)

#### B1. `resultados` ✏️ _(1 linha ativa por caso)_

| Campo                        | Tipo / Formato                                 | Domínio / Regra                                                                                                            | Origem                               |
| ---------------------------- | ---------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | ------------------------------------ |
| `numero_processo` **PK/FK**  | `VARCHAR(20)`                                  | —                                                                                                                          | —                                    |
| `id_doc_base_analise` **FK** | `VARCHAR(10)`                                  | Peça que fundamentou a extração                                                                                            | IA                                   |
| `resultado_final` ✏️         | `VARCHAR(25)`                                  | `Aprovado s/ restrições`, `Aprovado c/ restrições`, `Reprovado`, `TCC`, `Condenação`, `Arquivado`, `NULL`                  | IA                                   |
| `remedio` ✏️                 | `VARCHAR(15)`                                  | `sim`, `nao`, `NAO_APLICAVEL`, `ACESSO_RESTRITO`, `NULL`                                                                   | IA                                   |
| `multa_total` ✏️             | `DECIMAL(18,2)`, nullable                      | R$                                                                                                                         | IA                                   |
| `multa_status` 🆕            | `VARCHAR(15)`                                  | `informado`, `zero`, `ACESSO_RESTRITO`, `NAO_APLICAVEL`, `NULL`                                                            | IA                                   |
| `natureza_operacao` 🆕       | `VARCHAR(25)`                                  | Só AC: `aquisicao_controle`, `participacao_minoritaria`, `joint_venture`, `contrato_associativo`, `outra`, `NAO_APLICAVEL` | IA                                   |
| `objeto_ou_conduta` 🆕       | `VARCHAR(500)`                                 | Operação (AC) ou conduta (IA/PA), em uma frase                                                                             | IA                                   |
| `mercado_relevante` 🆕       | `VARCHAR(500)`, nullable                       | Produto e geografia                                                                                                        | IA                                   |
| `principais_praticas`        | `JSON` (array de códigos)                      | Vocabulário controlado e versionado (lista a definir)                                                                      | IA                                   |
| `posicao_dominante`          | `VARCHAR(15)`                                  | `sim`, `nao`, `nao_definido`, `NULL` (só após Nota Técnica ou Parecer SG)                                                  | IA                                   |
| `teste_objeto_ou_efeito`     | `VARCHAR(10)`                                  | `objeto`, `efeito`, `misto`, `NULL`                                                                                        | IA                                   |
| `principios_chave`           | `JSON` (2 a 4 strings)                         | —                                                                                                                          | IA                                   |
| `jurisprudencia_citada`      | `JSON` (`[{processo, tipo, contexto}]`)        | —                                                                                                                          | IA (ou extração sob demanda + regex) |
| `evidencias_json`            | `JSON` (`{campo: {trecho, id_documento_sei}}`) | Auditoria de cada campo                                                                                                    | IA                                   |
| `versao_prompt`              | `VARCHAR(20)`                                  | —                                                                                                                          | —                                    |

> O setor do caso fica em `processo_setores`, e o `rito` em `processos`.

#### B2. `reunioes` e `reuniao_participantes` 🆕

|Campo|Tipo / Formato|Regra|Origem|
|---|---|---|---|
|`reunioes.id_documento_sei` **PK/FK**|`VARCHAR(10)`|A própria lista de presença (o processo vem de `documentos`)|COLETA|
|`reunioes.data_reuniao`|`DATE`|—|IA|
|`reuniao_participantes.id_documento_sei` **PK/FK**|`VARCHAR(10)`|—|—|
|`reuniao_participantes.id_pessoa` **PK/FK**|`INT`|Nome e organização vêm de `pessoas`|IA|
|`reuniao_participantes.cargo`|`VARCHAR(120)`, nullable|Como consta na lista|IA|

> **LGPD:** nomes de participantes são dado pessoal; restringir acesso e definir retenção.

#### B3. `llm_cache`

`hash_chave` **PK** `CHAR(64)` (SHA-256 de `texto + prompt + modelo`), `modelo`, `resposta_bruta` (`JSON`), `data_criacao`. Cobre mérito e entidades.

### Bloco C: Controle Interno da Consultoria

#### C1. `atuacao_interna` ✏️ _(nunca sobrescrita pelo robô do SEI)_

|Campo|Tipo / Formato|Domínio / Regra|Origem|
|---|---|---|---|
|`id_projeto` **PK**|`VARCHAR(30)`|—|MANUAL|
|`numero_processo` **FK**|`VARCHAR(20)`, nullable|`NULL` em pré-notificação|MANUAL / COLETA|
|`id_organizacao_cliente` ✏️ **FK**|`INT`|Substitui o texto `cliente`|MANUAL|
|`tipo_atuacao`|`VARCHAR(25)`|`parecer_publico`, `bastidores_sem_parecer`, `pre_notificacao`|MANUAL|
|`fonte_dado`|`VARCHAR(20)`|`detectado_sei`, `cruzamento_cliente`, `cadastro_manual`|MANUAL|
|`status_validacao`|`VARCHAR(12)`|`confirmado`, `suspeito`, `descartado`|MANUAL|
|`data_inicio`|`DATE`|—|MANUAL|

---

## 5. Fluxo do Pipeline

| Etapa                                                | O que faz                                                                                                                                                                           | Grava em                                                                                                                     |
| ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| **0. Coleta do SEI** (determinística)                | Lê autuação, protocolos e andamentos integrais; marca cancelados; cria partes da autuação e pessoas por e-mail de acesso externo; classifica `tipo_evento`; preenche `data_decisao` | `processos`, `documentos`, `andamentos`, `processo_atores`, `pessoas`, `processo_pessoas`, `processos_relacionados`          |
| **1. Triagem** (título + 1ª página)                  | Define `categoria`, `finalidade` e `id_organizacao_autora`                                                                                                                          | `documentos`                                                                                                                 |
| **2. Extração de texto** (`finalidade <> 'nenhuma'`) | Texto nativo, OCR só em páginas escaneadas; limpa cabeçalhos e rodapés **preservando `[ACESSO RESTRITO]`**                                                                          | texto em memória/cache                                                                                                       |
| **3. Mérito** (nível do processo)                    | LLM com _Structured Outputs_; exige estado explícito, evidência e confiança                                                                                                         | `resultados`, `processo_setores`                                                                                             |
| **4. Entidades e relações**                          | Lê procurações, petições, formulários, pareceres econômicos e listas de presença; regex captura CNPJ e OAB, a IA os atribui; aplica a resolução de identidade (seção 4, A5)         | `organizacoes`, `organizacao_aliases`, `pessoas`, `processo_atores`, `processo_pessoas`, `reunioes`, `reuniao_participantes` |
| **5. Enriquecimento cadastral**                      | Para CNPJ novo, consulta a base pública e preenche razão social, CNAE e situação                                                                                                    | `organizacoes`                                                                                                               |
| **Opcional: RAG**                                    | Chunking por seção jurídica, cabeçalho de contexto e _embedding_                                                                                                                    | `documento_chunks`                                                                                                           |

---

## 6. Atualização Incremental e Carga Histórica

**Em tramitação**

1. Consulta só `status_caso = 'em_tramitacao'`.
2. Compara `id_documento_sei` e `hash_dedup` e **ignora o que já existe**.
3. Triagem, texto, chunking e Etapa 4 rodam **só nos documentos novos**.
4. **Gatilhos de LLM:** Etapa 3 só com peça substantiva nova (Nota Técnica, Parecer SG, Decisão, Voto), atualizando campos mutáveis e preservando os imutáveis; Etapa 4 só com procuração, petição, parecer econômico ou lista de presença novos; Etapa 5 só para CNPJ novo ou enriquecimento vencido.
5. Ao detectar a decisão final, preenche `data_decisao` e encerra o caso.

**Carga histórica:** Etapa 0 em todo o acervo (barata); Etapas 3–4 começam pelos casos com parecer econômico; o `llm_cache` torna a carga retomável sem custo duplicado.

---

## 7. Estratégia de Consulta

| Demanda                   | Exemplo                                                                             | Caminho                                                                   |
| ------------------------- | ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| **Cruzamento de atuação** | "Casos de Saúde em que a consultoria X e o escritório Y defenderam a mesma empresa" | SQL sobre `vw_atuacoes` + `processo_setores` (seção 8)                    |
| **Ficha do processo**     | Estágio, rito, resultado e timeline                                                 | SQL direto (`processos` + `resultados` + `andamentos`)                    |
| **Perguntas abertas**     | "Preocupações concorrenciais em IAs com posição dominante"                          | RAG híbrido: `JOIN` com filtros + `VECTOR_DISTANCE` em `documento_chunks` |
| **Listas exaustivas**     | "Toda a jurisprudência citada"                                                      | SQL (Etapa 3) ou extração sob demanda + regex. Nunca RAG puro             |

---

## 8. Views e Consultas de Cruzamento

### 8.1 View-fato `vw_atuacoes` _(só chaves; nomes e CNPJ vêm dos `JOIN`s)_

sql

```sql
CREATE VIEW vw_atuacoes AS
SELECT rep.id_vinculo, rep.numero_processo,
       parte.id_organizacao AS id_parte,
       rep.id_organizacao   AS id_representante,
       rep.id_documento_sei_fonte, rep.confianca, rep.validado
FROM processo_atores rep
JOIN processo_atores parte
  ON parte.numero_processo = rep.numero_processo
 AND parte.id_organizacao  = rep.id_representado
WHERE rep.papel = 'representante';
```

### 8.2 Casos por consultoria + escritório + setor

sql

```sql
SELECT p.numero_processo, p.tipo, p.rito, p.status_caso
FROM processos p
WHERE EXISTS (SELECT 1 FROM processo_setores s
              WHERE s.numero_processo = p.numero_processo
                AND s.setor_economico = 'Saúde & Farma')
  AND EXISTS (SELECT 1 FROM vw_atuacoes a
              WHERE a.numero_processo = p.numero_processo
                AND a.id_representante = :id_consultoria)
  AND EXISTS (SELECT 1 FROM vw_atuacoes a
              WHERE a.numero_processo = p.numero_processo
                AND a.id_representante = :id_escritorio);
-- Mesma empresa defendida pelos dois: usar um único EXISTS com self-join de vw_atuacoes por id_parte.
-- "Só comprovado": AND (a.validado = 1 OR a.id_documento_sei_fonte IS NOT NULL)
```

### 8.3 Empresas defendidas por uma consultoria

sql

```sql
SELECT o.nome_canonico, SUBSTR(o.cnpj, 1, 8) AS cnpj_raiz,
       o.id_grupo_economico, COUNT(DISTINCT a.numero_processo) AS casos
FROM vw_atuacoes a
JOIN organizacoes o ON o.id_organizacao = a.id_parte
WHERE a.id_representante = :id_consultoria
GROUP BY o.nome_canonico, SUBSTR(o.cnpj, 1, 8), o.id_grupo_economico
ORDER BY casos DESC;
```

### 8.4 Advogados (ou economistas) × empresas

sql

```sql
SELECT pe.nome, pe.oab_uf, pe.oab_numero, parte.nome_canonico AS empresa,
       COUNT(DISTINCT pp.numero_processo) AS casos
FROM processo_pessoas pp
JOIN pessoas pe        ON pe.id_pessoa = pp.id_pessoa AND pe.tipo = 'advogado'
JOIN vw_atuacoes a     ON a.id_vinculo = pp.id_vinculo
JOIN organizacoes parte ON parte.id_organizacao = a.id_parte
GROUP BY pe.nome, pe.oab_uf, pe.oab_numero, parte.nome_canonico;
-- Troque 'advogado' por 'economista' para o mesmo cruzamento por economista.
```

### 8.5 Campos derivados (calculados, não gravados)

|Métrica|Definição|
|---|---|
|Estágio atual|Primeira etapa de `etapas_catalogo` cujo `evento_gatilho` ainda não ocorreu em `andamentos`|
|Duração|`COALESCE(data_decisao, hoje) − data_registro`|
|Tempestividade|Duração ≤ `prazos_legais.dias_legais` do segmento|
|Segmento|`AC Sumário`, `AC Ordinário`, `AC Complexo` (AC com `declaracao_complexidade`), `IA`, `PA`|
|Setor da empresa|`cnae_setor_map` aplicado a `SUBSTR(cnae_principal, 1, 2)`|
|Share de uma consultoria|Casos com parecer econômico dela ÷ casos com parecer econômico de qualquer consultoria|
|Entrada / Permanência|`MIN(data_documento) − data_registro` / `MAX − MIN` dos documentos da consultoria no caso (`id_organizacao_autora`)|
|Propensão de um escritório|Casos com economista ÷ carteira total do escritório|

---

## 9. Pontos em Aberto

1. **Cobertura consultoria ↔ empresa:** o parecer econômico nem sempre diz quem o contratou. Medir a proporção de vínculos com documento-fonte versus inferidos antes de divulgar cruzamentos.
2. **Fonte e licença do enriquecimento por CNPJ:** definir a base, a frequência de atualização e o tratamento do CNPJ alfanumérico.
3. **Empresas estrangeiras ou sem CNPJ no documento:** ficam `NULL` e dependem de alias e curadoria.
4. **Setores e vocabulários** (`principais_praticas`, `categoria`): fechar e versionar antes da carga em escala.
5. **Afiliação de pessoas:** `pessoas.id_organizacao` guarda só a afiliação atual. Se for preciso o histórico (advogado que mudou de escritório), a afiliação deve passar a ter data.
6. **LGPD:** e-mails, OAB e nomes de participantes são dado pessoal, ainda que de fonte pública.
7. **Tempestividade e rito em casos antigos:** validar com o jurídico e por amostragem, respectivamente.