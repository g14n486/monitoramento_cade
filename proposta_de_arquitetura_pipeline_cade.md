# Proposta de Arquitetura: Pipeline de Dados e Análise de Casos do CADE

## 1. Visão Geral e Premissas
Esta arquitetura foi desenhada para coletar, estruturar, acompanhar em tramitação e consultar grandes volumes de processos do CADE (SEI) com foco em **confiabilidade, baixo custo de processamento e zero duplicação de dados**.

* **Arquivos pesados no disco:** PDFs originais permanecem intactos no sistema de arquivos, organizados apenas por processo (sem subpastas por tipo de documento, evitando quebras por falta de padronização).
* **Banco SQL unificado (Relacional + Vetores Nativos):** Seguindo o padrão do *Azure SQLAIWorkshop*, os metadados, resultados analíticos, timeline e *embeddings* vivem no mesmo banco SQL (usando tipo nativo `VECTOR` via Azure SQL/SQL Server, PostgreSQL `pgvector` ou SQLite `sqlite-vec`).
* **Extração de mérito sem RAG:** Variáveis estruturadas são extraídas diretamente das peças relevantes completas (preservando a hierarquia decisória do CADE). O RAG entra como camada complementar para perguntas abertas/argumentativas.
* **Separação entre dado público e interno:** Informações da atuação da consultoria ficam isoladas em tabela própria para nunca serem sobrescritas pelo coletor do SEI.

---

## 2. Organização no Disco
Todos os arquivos de um processo ficam juntos em estrutura *flat*:

```text
data/
├── raw/
│   └── 08700.002228_2024_34/
│       ├── 1370648.pdf
│       ├── 1552639.pdf
│       └── ...
└── pipeline.db  (ou instância SQL com suporte vetorial)
```

---

## 3. Modelo de Dados Normalizado (SQL + Vetor Nativo)

Cada informação existe em um único lugar. Filtros de busca vetorial e consultas de dashboard utilizam `JOIN` padrão do SQL.

### Bloco A: Controle e Metadados do SEI (Sem LLM)

#### 1. `processos` *(1 linha por caso)*
| Coluna | Chave / Tipo | Descrição / Regra |
| :--- | :--- | :--- |
| `numero_processo` | **PK** (Texto) | Identificador único do caso (ex: `08700.002228/2024-34`) |
| `tipo` | Texto | `AC`, `PP`, `IA`, `PA` |
| `data_registro` | Data | Imutável (extraída da autuação) |
| `status_caso` | Texto | `em_tramitacao` ou `encerrado` |
| `estagio_atual` | Texto | Calculado automaticamente pela `timeline_eventos` |
| `ultima_checagem` | Data/Hora | Controle da rotina de atualização incremental |

#### 2. `documentos` *(1 linha por peça — pública ou interna)*
| Coluna | Chave / Tipo | Descrição / Regra |
| :--- | :--- | :--- |
| `id_documento_sei` | **PK** (Texto) | ID do protocolo no SEI (ou ID interno) |
| `numero_processo` | **FK** (`processos`) | Vínculo com o caso |
| `origem` | Texto | `sei_publico` ou `interno` |
| `titulo_sei` | Texto | Título original na árvore do SEI |
| `data_documento` | Data | Data da peça |
| `unidade` | Texto | `CGAA1`, `SG`, `DIAP`, `PROT`, `Tribunal` |
| `categoria` | Texto | `nota_tecnica`, `voto`, `parecer_sg`, `parecer_partes`, `administrativo` |
| `relevante` | Booleano (`0`/`1`) | `1` (entra na extração de texto) / `0` (ignorado) |
| `cancelado` | Booleano (`0`/`1`) | `1` se constar `"Cancelado documento"` nos andamentos |
| `caminho_pdf` | Texto | Caminho do PDF original no disco |

#### 3. `documento_chunks` *(Tabela vetorial nativa — Zero metadados repetidos)*
| Coluna | Chave / Tipo | Descrição / Regra |
| :--- | :--- | :--- |
| `id_chunk` | **PK** (Texto) | Identificador único do trecho |
| `id_documento_sei` | **FK** (`documentos`) | Único vínculo necessário (metadados vêm via `JOIN`) |
| `ordem` | Inteiro | Sequência do pedaço no documento (`1, 2, 3...`) |
| `texto` | Texto | Trecho limpo (500–800 tokens, *overlap* 10–15%) com cabeçalho de contexto colado |
| `embedding` | **`VECTOR`** | Vetor binário (`float32`) indexado nativamente no SQL |

#### 4. `timeline_eventos` *(Marcos cronológicos filtrados)*
| Coluna | Chave / Tipo | Descrição / Regra |
| :--- | :--- | :--- |
| `id_evento` | **PK** (Auto) | Identificador único do marco |
| `numero_processo` | **FK** (`processos`) | Vínculo com o caso |
| `id_documento_sei` | **FK** (`documentos`, nullable) | Aponta para a peça (nulo apenas para eventos agrupados, ex: rodada DIAP) |
| `data_evento` | Data | Ordenação cronológica |
| `tipo_evento` | Texto | Categoria fechada (`abertura`, `instauracao_pp`, `instauracao_ia`, `diligencia`, `medida_preventiva`, `reuniao`, `julgamento`) |
| `descricao_custom` | Texto (nullable) | Preenchido só para eventos agrupados; nos demais, lê `titulo_sei` via `JOIN` |
| `hash_dedup` | Texto (**UNIQUE**) | Garante idempotência nas atualizações |

#### 5. `advogados` e `processo_representantes` *(Normalização N:N)*
* **`advogados`**: `email` (**PK**), `nome`, `dominio_escritorio`.
* **`processo_representantes`**: `numero_processo` (**FK**), `email` (**FK**), `status_acesso` (`ativo` / `cancelado`).
  * *Fonte:* Linhas `"Disponibilizado acesso externo"` e `"Cancelada disponibilização"` da Lista de Andamentos.

#### 6. `processos_relacionados`
* `numero_processo_pai` (**FK**), `numero_processo_filho`, `tipo_relacao` (`apartado_restrito`, `conexo`), `parte`.

---

### Bloco B: Extração de Mérito e Cache (Com LLM)

#### 7. `resultados` *(1 linha ativa por caso — Ficha Analítica)*
| Coluna | Chave / Tipo | Descrição / Regra |
| :--- | :--- | :--- |
| `numero_processo` | **PK / FK** (`processos`) | Vínculo com o caso |
| `id_doc_base_analise` | **FK** (`documentos`) | Peça substantiva que fundamentou a extração atual |
| `rito` | Texto | `Sumário`, `Ordinário`, `NAO_APLICAVEL` |
| `resultado_final` | Texto | `Aprovado`, `Aprovado c/ restrições`, `Condenação`, `Arquivado`, `NULL` |
| `teve_remedio` | Texto / Booleano | `1`, `0`, `NAO_APLICAVEL` |
| `multa_total` | Texto / Numérico | Valor numérico, `0` ou `ACESSO_RESTRITO` |
| `principais_praticas` | JSON | Lista padronizada de condutas investigadas |
| `posicao_dominante` | Texto | `sim`, `nao`, `nao_definido`, `NULL` *(só preenchido após Nota Técnica/Parecer SG)* |
| `teste_objeto_ou_efeito` | Texto | `objeto`, `efeito`, `misto`, `NULL` |
| `principios_chave` | JSON | 2 a 4 teses centrais extraídas da análise |
| `jurisprudencia_citada` | JSON | Precedentes (AC/PA) invocados pelo CADE |
| `evidencias_json` | JSON | Trechos literais de origem de cada campo (auditoria) |
| `versao_prompt` | Texto | Controle de versão do prompt utilizado |

#### 8. `llm_cache` *(Seguro contra custos duplicados)*
* `hash_chave` (**PK**: hash de `texto + prompt + modelo`), `modelo`, `resposta_bruta`, `data_criacao`.

---

### Bloco C: Controle Interno da Consultoria

#### 9. `atuacao_interna` *(Nunca sobrescrita pelo robô do SEI)*
| Coluna | Chave / Tipo | Descrição / Regra |
| :--- | :--- | :--- |
| `id_projeto` | **PK** (Texto) | Código interno do projeto |
| `numero_processo` | **FK** (`processos`, nullable) | `NULL` para casos em pré-notificação; preenchido após protocolo |
| `cliente` | Texto | Nome do cliente atendido |
| `tipo_atuacao` | Texto | `parecer_publico`, `bastidores_sem_parecer`, `pre_notificacao` |
| `fonte_dado` | Texto | `detectado_sei`, `cruzamento_cliente`, `cadastro_manual` |
| `status_validacao` | Texto | `confirmado`, `suspeito`, `descartado` |
| `data_inicio` | Data | Data de início do trabalho |

---

## 4. Fluxo do Pipeline

### Etapa 0 — Coleta da Página do SEI (Regras Determinísticas)
1. Lê a autuação (`processos`), a *Lista de Protocolos* (`documentos`) e a *Lista de Andamentos*.
2. Marca `cancelado = 1` para documentos cancelados, extrai apartados restritos (`processos_relacionados`) e advogados/escritórios (`advogados`).
3. Popula `timeline_eventos` descartando ruído administrativo (recibos, procurações, ofícios rotineiros) e agrupando diligências repetitivas (ex: rodadas de questionários do DIAP).
4. Calcula `estagio_atual` automaticamente pelo marco mais recente:
   * `Investigação Preliminar` → `Abertura de IA` → `Coleta de Informações` → `Parecer SG / Abertura de PA` → `Julgamento` → `Caso Encerrado`.

### Etapa 1 — Triagem (Leitura da 1ª Página)
* Para documentos ainda não classificados, lê apenas o **título SEI + 1ª página do PDF**.
* Define `categoria` e `relevante` (`1` ou `0`), evitando extrair texto ou rodar OCR em anexos inúteis.

### Etapa 2 — Extração de Texto (Apenas `relevante = 1`)
* Extrai texto nativo do PDF (acionando OCR somente em páginas escaneadas).
* Limpa cabeçalhos, rodapés e assinaturas do SEI, **preservando intactas as tarjas `[ACESSO RESTRITO]`**.

### Etapa 3 — Extração de Variáveis de Mérito (Nível do Processo)
* Reúne os textos relevantes do processo, consulta `llm_cache` e chama a LLM com *Structured Outputs* (JSON Schema rígido).
* Exige estados explícitos (`null`, `"ACESSO_RESTRITO"`, `"NAO_APLICAVEL"`) e `evidencia_textual` para cada campo.
* Grava em `resultados` vinculando o `id_doc_base_analise`.

### Ramificação Opcional — Indexação Vetorial (RAG)
* Quebra o texto limpo da Etapa 2 respeitando seções jurídicas (500–800 tokens + *overlap*), cola o cabeçalho de contexto (`[Processo | Peça | Seção]`), gera o *embedding* e grava em `documento_chunks`.

---

## 5. Atualização Incremental (Casos em Tramitação)
1. A rotina consulta apenas processos com `status_caso = 'em_tramitacao'`.
2. Compara os `id_documento_sei` atuais com a tabela `documentos` e **ignora 100% dos antigos**.
3. Executa Triagem, Extração de Texto e Chunking **apenas nos documentos novos**.
4. **Gatilho inteligente:** Só re-executa a Etapa 3 (LLM) se entrar uma nova peça substantiva (ex: Nota Técnica ou Voto), atualizando apenas campos mutáveis em `resultados` e preservando dados imutáveis (como `data_registro`).

---

## 6. Estratégia de Consulta (Dashboard + Perguntas)

| Tipo de Demanda | Exemplo | Caminho no Sistema |
| :--- | :--- | :--- |
| **Dashboard / Perguntas Objetivas** | *"Qual o estágio, rito, resultado e timeline do processo X?"* | **SQL Direto** (`processos` + `resultados` + `timeline_eventos`). Sem RAG. |
| **Perguntas Abertas / Argumentativas** | *"Quais as preocupações concorrenciais em IAs com posição dominante?"* | **RAG Híbrido em 1 query SQL:** `JOIN` com filtros exatos + `VECTOR_DISTANCE` em `documento_chunks`. |
| **Listas Exaustivas** | *"Toda a jurisprudência citada"* ou *"Referências do Parecer da Tendências"* | **SQL (Etapa 3)** ou **Extração sob demanda (*Lazy Extraction*) + Regex** na peça específica. Nunca RAG puro. |