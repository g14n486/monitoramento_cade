[Documentação](README.md) › Coleta › Modelo de dados

# Modelo de dados

Uma base SQLite `STRICT` em `var/data/cade.sqlite3` (WAL, `foreign_keys=ON`, `user_version=1`). DDL em `packages/cade-case-store/src/cade_case_store/schema.py`.

## Tabelas

| Tabela | Chave | Conteúdo |
|---|---|---|
| `cases` | `case_id`; `normalized_number` único | processo: números (17 dígitos e formatado), `sei_case_id`, tipo (código e rótulo), especificação, assuntos, `case_status` (`active`/`archived`), `registration_date` (autuação), `inclusion_date` (pesquisa), unidade (sigla/nome), URL pública, dados da página em cache (`case_page_sha256`, `case_page_cache_path`, `case_page_captured_at`), `first_seen_at`, `updated_at` |
| `case_interested_parties` | `(case_id, position)` | interessados da autuação, na ordem do portal |
| `case_attributes` | `(case_id, attr_name)` | demais campos do cabeçalho da autuação |
| `case_protocols` | `(case_id, protocol_number)` | uma linha por peça ou processo relacionado da Lista de Protocolos: `sei_document_id`, `document_type`, `document_date`, `registration_date`, unidade (sigla/nome), `access_status` (`public`/`restricted`/`related_case`/`missing_url`), `is_cancelled`, `public_url`, arquivo atual (`current_file_*`, `downloaded_at`), `first_seen_at` |
| `protocol_files` | `(case_id, sei_document_id, sha256)` | todas as versões baixadas de cada peça (formato, tamanho, caminho relativo, URL, quando) |
| `case_movements` | `(case_id, sei_movement_id)` | andamentos: `occurred_at` ISO-8601, unidade, descrição, `event_category`, `referenced_document_id`, `movement_order` (0 = mais recente), `first_seen_at`. O id é o comentário numérico que o portal coloca antes de cada linha |
| `case_external_accesses` | único `(case_id, nome, e-mail, status, data)` | advogados/usuários externos com acesso concedido (`granted`) ou cancelado (`revoked`), com domínio do e-mail |
| `related_cases` | `(case_id, número relacionado, tipo)` | processos ligados: `linked` (linha de processo na lista de protocolos; no único caso visto, é o processo anexado), `restricted_appendix` (apartado restrito), `document_moved`, `annexed` (anexado a este processo, pelo último "anexado"/"desanexado" dos andamentos) |
| `collection_runs` | `run_id` | execução: comando, escopo, status, contadores, caminho do log |
| `collection_errors` | `error_id` | erro de uma execução: etapa, alvo, tipo, mensagem, HTML de diagnóstico |
| `search_checkpoints` | `(run_id, window_key)` | posição de retomada de cada janela de pesquisa |
| `run_window_cases` | `(run_id, window_key, número)` | quais processos cada janela devolveu |
| `source_controls` | `source_name` | próximo instante permitido e motivo de suspensão por fonte |

Processos relacionados com link público são registrados em `cases`; `sei-collector collect --pending` os coleta.

## Tabelas derivadas da linha do tempo

Criadas por `case-timeline-builder` (não fazem parte de `SCHEMA_VERSION`). todas as tabelas `case_timeline_*` exceto `case_timeline_recorded_values` (documentos, partes, entidades, participações, observações, eventos datados, linhas) são **derivadas** e reconstruídas por `case-timeline-builder build`; `case_timeline_recorded_values` guarda os valores lidos dos documentos e **nunca** é apagada pelo build; `case_timeline_builds` e `case_timeline_meta` registram versões e execuções. Colunas e papel em [case-timeline-builder/README.md](case-timeline-builder/README.md).

Criadas por `case-timeline-ai-filler` (também fora de `SCHEMA_VERSION`): `case_ai_meta` (versão própria, hoje 1) e `case_ai_proposals` (respostas conferidas, uma por processo, variável, documento e pacote; status `valida`, `nome_fora_das_partes`, `rejeitada`, `sem_resposta`, `promovida`). Não têm chave para `case_timeline_entries` (reescrita a cada `build`) e o build não as toca. Veja [case-timeline-ai-filler/README.md](case-timeline-ai-filler/README.md).

## Mapeamento para a proposta

| Proposta (seção 3) | Aqui | Observação |
|---|---|---|
| `processos` | `cases` | `status_caso` ≈ `case_status` (heurística, ver [sei_portal.md](sei_portal.md)); `estagio_atual` e `tipo` AC/PP/IA/PA ficam para a etapa de classificação — `sei_type_label` guarda o tipo literal do SEI |
| `documentos` (`origem='sei_publico'`) | `case_protocols` + `protocol_files` | `categoria` e `relevante` serão preenchidos na triagem (etapa 1) |
| `timeline_eventos` | `case_movements` | aqui guarda **todos** os andamentos, com categoria; a filtragem de ruído e o agrupamento de diligências são uma visão derivada |
| `advogados`, `processo_representantes` | `case_external_accesses` | normalização N:N por e-mail pode ser uma view/tabela derivada |
| `processos_relacionados` | `related_cases` | |
| `resultados`, `llm_cache`, `documento_chunks`, `atuacao_interna` | — | etapas posteriores |

## Consultas úteis

```sql
-- Peças novas (vistas nos últimos 7 dias) em processos ativos
SELECT c.formatted_number, p.document_type, p.document_date, p.first_seen_at
FROM case_protocols p JOIN cases c USING (case_id)
WHERE c.case_status = 'active' AND p.first_seen_at >= datetime('now', '-7 days')
ORDER BY p.first_seen_at;

-- Linha do tempo de um processo
SELECT occurred_at, unit, event_category, description
FROM case_movements m JOIN cases c USING (case_id)
WHERE c.normalized_number = '08700011814202631' ORDER BY occurred_at;

-- Escritórios por domínio de e-mail com acesso concedido
SELECT email_domain, COUNT(DISTINCT case_id) AS processos
FROM case_external_accesses WHERE access_status = 'granted'
GROUP BY email_domain ORDER BY processos DESC;

-- Peças públicas ainda não baixadas
SELECT c.formatted_number, p.sei_document_id FROM case_protocols p JOIN cases c USING (case_id)
WHERE p.access_status = 'public' AND p.is_cancelled = 0 AND p.current_file_path = '';

-- Erros da última execução
SELECT stage, target, error_type, message, diagnostic_cache_path
FROM collection_errors WHERE run_id = (SELECT run_id FROM collection_runs ORDER BY started_at DESC LIMIT 1);
```

## Texto lido do portal

O portal declara `iso-8859-1`, mas títulos digitados por usuários trazem sequências UTF-8 na mesma linha. `text_tools.text_decoding.decode_portal_bytes` lê Windows-1252 e trata como UTF-8 as sequências bem formadas; bytes indefinidos são preservados. Para reaplicar o parser às páginas já em cache, sem rede: `sei-collector reparse [numero]`.

## Evolução do esquema

`SCHEMA_VERSION` em `schema.py`. Ao mudar tabelas: incrementar a versão e escrever a migração; uma base com versão diferente é recusada (`DatabaseSchemaError`) em vez de ser alterada às escondidas.
