[Documentação](README.md) › Metodologia

# Metodologia

Como o projeto transforma o que o portal público do SEI/CADE mostra em uma base consultável de fatos datados, sem afirmar mais do que os documentos provam. Este arquivo é o mapa; os detalhes de cada parte estão nos documentos citados.

## 1. Objetivo

Dado um processo do CADE, responder com **a peça que prova**: qual é a classe e o rito em cada data, se o caso mudou de rito ou de classe (PP → IA → PA; sumário → ordinário), quem são as partes e o papel de cada uma, quais advogados e consultorias atuaram e para quem, e o que foi decidido. Tudo com número SEI, página e trecho para conferir.

## 2. Etapas

| Etapa | Pacote | O que faz | Determinística? | Saída |
|---|---|---|---|---|
| 0. Coleta | `sei-collector` | Lista processos, lê página do caso, baixa as peças públicas. Respeita pausas e **não contorna** CAPTCHA ou bloqueio (suspende a fonte). | sim | tabelas `cases`, `case_protocols`, `case_movements`…, arquivos com SHA-256 ([data_model.md](data_model.md)) |
| 1. Construção | `case-timeline-builder` | Gatilhos sobre tipo cadastral, títulos e andamentos; leitura do texto das peças (`pdftotext`, sem OCR) por regras e dicionários; cronologia de fatos; papéis das partes. | sim | tabelas `case_timeline_*` e views `v_case_timeline_*` ([case-timeline-builder/README.md](case-timeline-builder/README.md)) |
| 2. Auditoria | `case-timeline-builder` (`mentions`, `dict/`) | Lista onde os termos aparecem, com contexto, e se alguma regra já os lê. Uma pessoa decide o que vira regra ou dicionário. | sim (a decisão é humana) | CSV editáveis em `dict/`, regras novas com amostra |
| 3. Preenchimento assistido | `case-timeline-ai-filler` | Para cada linha que as regras não preencheram, monta um pacote de um único documento; confere a resposta em código; promove só com confirmação de pessoa. Não chama modelo nem rede. | a conferência, sim | `case_ai_proposals`; valores em `case_timeline_recorded_values` ([case-timeline-ai-filler/README.md](case-timeline-ai-filler/README.md)) |
| 4. Execução do modelo | `case-timeline-ai-runner` | Lê os pacotes exportados e os responde com o modelo mais barato (`claude-haiku-5-5`) pelo CLI do Claude Code, na assinatura de quem roda; grava a resposta e o uso medido; retoma de onde parou. As respostas voltam para a etapa 3, que as confere. | não (por isso a etapa 3 confere tudo) | arquivo JSONL de respostas e `*.runner.json` |

| 5. Consolidação | `case-consolidation` | Lê as tabelas das etapas 1 a 3 (só por SQL) e escreve `consolidado.sqlite3`: ficha de cada documento, ficha do caso, evidência (página e trecho) e execução (regra num commit, ou modelo numa versão). Com leituras por documento, também a ficha do processo por regra de agregação declarada, os invariantes legais e o uso do modelo. | sim | `consolidado.sqlite3` ([case-consolidation/README.md](case-consolidation/README.md)) |

**Leitura por documento** (construída em 16/12/2026, sem leitura real; [leitura_por_documento.md](leitura_por_documento.md)): o filler exporta um pacote por documento no esquema das fichas, podado pela competência legal do órgão emissor; o runner o responde e grava uma pasta por leitura; o filler confere e importa; a consolidação faz a ficha do processo **em SQL**, nunca por outra chamada ao modelo. O builder continua alimentando o painel e passa a servir também de conferência da leitura.

Cada etapa só depende das anteriores. Os pacotes seguem a regra de dependências em [architecture.md](architecture.md), conferida por teste. O `case-timeline-builder` não usa inteligência artificial. Para perguntas de leitura (por exemplo, se um processo citado funciona como precedente), o programa faz o trabalho pesado antes: conta, localiza (corpo ou nota de rodapé), classifica por regra e entrega ao modelo só um dossiê com trechos literais e um molde de resposta fechado ([resumo_jurisprudencia_ia.md](resumo_jurisprudencia_ia.md)). As perguntas por lacunas seguem o mesmo princípio. Seu embasamento teórico e o procedimento de validação com gabarito estão em [metodologia_ia_lacunas.md](metodologia_ia_lacunas.md).

## 3. Princípios de evidência

1. **O título é pista; o conteúdo confirma** (P-01). Um título dá nome ao tipo de documento e aponta a peça a ler. Não afirma o que a peça decidiu.
2. **Todo fato tem origem.** Fato = tipo, data, valor, documento ou andamento, página e trecho. Sem origem não entra.
3. **Hierarquia de força**, da mais forte à mais fraca: conversão explícita ou adoção pela SG ou Tribunal → pedido da parte → tipo cadastral na coleta. O tipo cadastral só diz como o caso está hoje e **nunca é projetado para trás** (P-04, P-29).
4. **Estado numa data (`--as-of`)** = a evidência mais forte que não é posterior à data. Instauração abre fase; arquivamento e encerramento fecham (P-30).
5. **Autoria decide o que o trecho prova** (P-34): pedido de parte, ementa da SG e citação de um ato anterior são coisas diferentes.
6. **Mudança é derivada, nunca inventada**: só se afirma mudança entre dois valores provados e diferentes; se falta o anterior, `from_value` fica vazio (P-30, P-31).
7. **Hipótese é declarada.** Gatilho ou regra sem amostra real é `hipotese`; com amostra real é `observado`. Linha de papel de parte sem legenda é hipótese do tipo de caso (P-27, P-32). `evidence_strength` separa `direto` de `indicio`.
8. **Documento cancelado invalida** o que dele saiu, sem apagar: o fato fica marcado com quem o invalidou.
9. **Nada é descartado em silêncio**: valores sem dono provado ficam com a lista de candidatos; registros não reconhecidos são contados; documentos sem texto aparecem com o motivo.
10. **Valor registrado nunca é apagado pelo `build`** (P-26). As tabelas derivadas são refeitas por processo, em uma transação.

As premissas P-01 a P-35 estão em [case-timeline-builder/premises.md](case-timeline-builder/premises.md), com a cobertura (gatilhos, variáveis, desenho) e as lacunas.

## 4. Como o texto é lido

- Só peças públicas, não canceladas e baixadas; só os tipos de documento que fazem sentido para a classe do caso (`extraction/search_scope.py`), para manter a busca relevante e barata.
- `pdftotext -layout`, em cache por SHA-256. PDF digitalizado não tem texto (sem OCR) e aparece como `sem_camada_de_texto`.
- O texto é normalizado (sem acento, minúsculas) mantendo o mesmo comprimento, então a posição achada vale no original.
- E-mails têm o usuário ocultado nos trechos guardados.

## 5. Como se evita overfitting

Cada regra nasce de poucos casos reais, então a metodologia desconfia dela:

1. **Auditar antes de criar regra**: `case-timeline-builder mentions <processo> [--topic …] [--uncovered]` mostra cada menção dos dicionários de termos (`dict/termos_*.csv`) com contexto e a regra que a cobre. O que não é coberto é candidato a regra ou ruído (P-33).
2. **Amostra real e negativos em cada regra**: uma regra só é `observado` com trecho real, e traz exemplos que não deve casar (citações, trechos de outro autor). Testes conferem as duas listas.
3. **Casos reais travados**: `packages/case-timeline-builder/tests/test_case_timeline_real_cases.py` fixa a cronologia dos processos coletados. Se um ajuste muda um fato, falha.
4. **Casos de reserva**: processos ainda não coletados servem de teste cego: congelam-se as regras e mede-se quanto elas acham.
5. **Cada estado confere seus nomes**: o vocabulário de eventos é único (`domain/event_vocabulary.py`) e um teste confere que cada nome é produzido.
6. **Pendências à vista**: o que não foi verificado está em [case-timeline-builder/pending.md](case-timeline-builder/pending.md).

Limite conhecido: a auditoria mede o que a base **achou**, não o que escapou. Para o que escapou, leia documentos sem nenhuma menção.

## 6. Dicionários

`dict/` (caminho em `config.toml`) tem CSV editáveis por quem não é técnico: escritórios de direito, consultorias econômicas (nomes, apelidos, domínios de e-mail, pessoas) e termos de busca. **Empresas e CNAEs não têm dicionário**: as partes vêm do cabeçalho do SEI e o CNAE, só do texto dos documentos. Um dicionário **aponta onde olhar**; a participação se prova pelo documento (P-28). Guia: [../dict/README.md](../dict/README.md).

## 7. Como mudar o sistema

| Quero… | Faça | Confira |
|---|---|---|
| Incluir um escritório ou consultoria | linha em `dict/*.csv` | `case-timeline-builder dictionaries`, depois `build` |
| Incluir termos de busca | linha em `dict/termos_*.csv` | `mentions --summary` |
| Reconhecer um novo título ou andamento | gatilho em `triggers/` com amostra real e negativos | testes; `docs` regenera [triggers.md](case-timeline-builder/triggers.md) |
| Ler um novo fato do texto | regra em `events/text_rules.py` com amostra e negativos | `mentions --uncovered` antes; testes e o teste dos casos reais depois |
| Nova variável | `domain/variables.py` com tipos de documento, perfis e premissas | `docs`, [variables.md](case-timeline-builder/variables.md) |
| Nova premissa | `domain/premises.py` com a cobertura | `docs`, [premises.md](case-timeline-builder/premises.md) |
| Mudar a lógica | acrescente a decisão em [decisions.md](case-timeline-builder/decisions.md) | o `logic_hash` muda e as linhas antigas ficam reconhecíveis como desatualizadas |

Regras do código (conferidas por teste): módulos de até 260 linhas; pastas do builder só importam as de cima da lista `domain < triggers < entries < extraction < events < analysis < storage < audit`; nenhum pacote do builder importa rede.

## 8. Roteiro de uso (do zero a uma resposta)

```bash
uv sync --locked --all-packages
uv run sei-collector collect 08700.009531/2022-04                   # etapa 0
uv run case-timeline-builder build                                  # etapa 1
uv run case-timeline-builder chronology 08700.009531/2022-04 --as-of 2023-06-01
uv run case-timeline-builder party-roles 08700.009531/2022-04
uv run case-timeline-builder participations 08700.009531/2022-04    # quem representou quem, com o documento
uv run case-timeline-builder mentions 08700.009531/2022-04 --summary  # etapa 2 (auditoria)
uv run case-timeline-ai-filler plan                                  # etapa 3, sem custo
uv run case-timeline-ai-filler export-packs --output var/ai/todos.packs.jsonl
uv run case-timeline-ai-runner run --packs var/ai/todos.packs.jsonl --answers var/ai/todos.answers.jsonl   # etapa 4, usa a assinatura
uv run case-timeline-ai-filler import-answers --packs var/ai/todos.packs.jsonl --answers var/ai/todos.answers.jsonl --model claude-haiku-5-5
uv run case-consolidation build                                      # etapa 5: base consolidada para o painel
tools/check.sh                          # verificação
```

## 9. Verificação do projeto

`tools/check.sh` (testes sem rede), `uvx ruff check packages tests --select F,E4,E7,E9,B,C4`, `uv run case-timeline-builder docs --check` (documentação gerada em dia) e, na base real, `PRAGMA foreign_key_check` e `integrity_check`. Os testes de casos reais só rodam com a base local.

## 10. Glossário

- **AC, PP, IA, PA, APAC**: ato de concentração; procedimento preparatório; inquérito administrativo; processo administrativo; apuração de ato de concentração.
- **SG**: Superintendência-Geral. **Tribunal**: Tribunal Administrativo do CADE.
- **Rito sumário / ordinário**: formas de análise de um AC. **Complexidade**: declaração expressa da SG.
- **Gatilho**: regra declarativa que reconhece um registro-fonte. **Evento**: fato datado. **Variável**: informação que muda no tempo. **Perfil**: conjunto de variáveis conforme a classe do caso.
- **`a_preencher`**: linha que aponta uma peça a ler. **Valor registrado**: valor lido de uma peça, gravado à parte e nunca apagado pelo `build`.
- **Pacote de contexto**: um documento, as páginas relevantes e o que o caso já provou, para uma pergunta.
- **Dossiê de citação**: tudo o que as regras sabem sobre um processo citado por outro (menções, notas de rodapé, classes, relação), com os trechos literais, para o modelo classificar a função da citação.
