[Documentação](README.md) › Plano de evolução

# Plano de evolução da base e do pipeline

Estado em 10/12/2026, atualizado após a execução dos passos 2, 3, 4 e 7. Resume a crítica ao modelo de dados, o que já foi implementado, o que foi adiado de propósito e a ordem sugerida do que vem a seguir. Detalhes técnicos: [dashboard_data_model.md](dashboard_data_model.md), [architecture.md](architecture.md), [methodology.md](methodology.md).

## 1. Diagnóstico (base real: 6 processos, 6,4 MB, WAL)

- **Desempenho não é o problema hoje.** Com ~7.400 processos sintéticos as views do painel responderam em 6 a 35 ms. O que importa é a **forma do modelo**.
- **O painel não precisa de uma base separada agora.** A camada de leitura (tabela-resumo, views `v_dash_*` e `export_dashboard_data`) já é derivada e descartável. Uma segunda base só se justifica com vários usuários simultâneos ou hospedagem externa.
- **Quatro padrões que o SQL responde mal**: estado do caso numa data passada; parcerias que dependem de `party_name`; empresas duplicadas por nome; linhagem entre processos.
- **A base é de fatos extraíveis por regra.** "Debate do mercado relevante" e jurisprudência são de outra natureza (N posições por processo, autores diferentes, evolução no tempo, fontes externas).

## 2. Já implementado (schema 11, 400 testes)

| Prioridade | Entrega | Limite |
|---|---|---|
| Valores fechados | `CHECK` em `rite`, `case_class` e `closing_basis`, com listas vindas do vocabulário de eventos (teste impede divergência) | — |
| Estado no tempo | `case_timeline_state_intervals` (classe, rito, complexidade, fase como `[valid_from, valid_to)`), gerada de `state_as_of`; consulta "casos no rito X em D" com índice | testada contra `state_as_of` em cada data de evento, inclusive na base real |
| Empresa canônica | `case_timeline_party_companies` pela raiz do CNPJ | 28 de 153 partes (18%) têm raiz, depois de os instrumentos passarem a ser lidos antes dos CNPJs (eram 5, 3%); grupo econômico não é inferível por regra |
| Citações entre processos | `case_timeline_case_citations` (`relacionado`/`citado`, sem autocitação) e `v_dash_citation_graph` | um número citado **não** é precedente |
| Mercado relevante (âncoras) | `dict/termos_de_analise.csv`, `case_timeline_topic_passages`, `v_dash_topic_timeline` | localiza onde e quando se discute; não lê autor nem posição |
| Setor e prazos | `dict/setores_cnae.csv` (IBGE, 21 seções, 87 divisões), setor declarado no Edital, `dict/prazos_legais.csv` (240 e 330 dias, com base legal) | prazo do rito sumário (30 dias) **não confirmado**, fora |
| Correções | views de requerentes contavam linhas duplicadas (um processo aparecia com 12 casos); `main_cnae` usava a moda dos CNAEs do grupo | com testes de regressão |
| Estrutura | `cade-core` dissolvido em `run-toolkit`, `text-tools` e `cade-case-store`; `sei-collector` em `portal/` e `collection/`; testes por pacote; `tools/check.sh` | `run_toolkit.config` guarda só caminhos e log; `[collection]` e `[sources.sei]` são lidos por `sei_collector/settings.py` do mesmo `config.toml`, sem mudar o formato |
| Autor da peça | `case_timeline_documents.author_role` (8 valores, `CHECK` e teste), derivado da unidade; migração da versão 9 sem apagar dados; na base real nenhum documento ficou `desconhecido` | não separa parte de terceiro dentro do protocolo (761 documentos) |
| Setor do Edital | o extrator aceita "Setores econômicos" no plural e CNAE pontuado (`93.19-1-01`); o Edital 487 do processo 08700.003978/2026-95 agora rende setor (R, esporte) | só um CNAE por edital; vários setores sob o mesmo CNAE são aceitos |
| Pacote de IA menor | a lista de partes só viaja quando a pergunta pede nomes (`PROMPT_VERSION` 2); no caso 08700.005422/2019-12 a entrada caiu de ~4.880 para ~3.520 tokens estimados (−28%), e instrução e esquema de 72% para 61% | o rendimento (0%) não foi medido de novo: ninguém respondeu os pacotes novos |
| Indícios de jurisprudência | cada menção a outro processo (`case_timeline_citation_mentions`), com nota de rodapé e classe pelo rótulo do texto; `v_case_timeline_precedent_signals`; um dossiê por citação no filler; `v_case_ai_citation_assessments` ([resumo_jurisprudencia_ia.md](resumo_jurisprudencia_ia.md)) | a função da citação é proposta do modelo; só vira fato com confirmação humana |
| Modelo no pipeline | `case-timeline-ai-runner`: `claude-haiku-5-5` pelo CLI do Claude Code, retomável, com uso medido | depende do limite diário da assinatura de quem roda |
| Etapa de IA | `export-packs` e `import-answers` devolvem o registro padronizado `case-timeline-ai-filler.run/1`; `report` consolida em relatório | todos os números de tokens são estimados (caracteres ÷ 4) |

## 3. Adiado de propósito

| Item | Por quê |
|---|---|
| `build` incremental (por `sha256` e `logic_hash`) | só compensa com milhares de processos |
| Base de leitura separada | não há vários usuários; as views e o `export_dashboard_data` já são o contrato |
| Posições no debate (tese, autor, mudança de posição) | é leitura de argumento; pede variável nova no `case-timeline-ai-filler` com texto livre e trecho literal obrigatório, e extensão da validação de respostas |
| Jurisprudência como acervo (decisões do Tribunal) | outra coleta, com rede; os indícios nas peças já coletadas foram feitos (veja a seção 2) |
| Tempestividade, fatores de alongamento, resultado da decisão | sem fonte coletada (suspensões de prazo, emenda, terceiro interessado) |

## 4. Próximos passos sugeridos (ordem)

Feitos nesta rodada: passos 2 (cobertura de CNPJ e setor), 4 (autor da peça, só pela unidade), 7 (configuração; o índice em `case_timeline_parties(role, case_id)` ficou de fora porque com 6 processos a varredura não pesa) e metade do 3 (pacote menor).

1. **Ampliar a amostra.** Coletar mais processos (inclusive os 4 casos de referência pendentes: PA de cartel, APAC, Consulta, TCC apartado). **Não feito**: é coleta no portal do SEI, com rede, e depende de você autorizar.
2. **Cobertura de CNPJ, o que sobrou.** Dos 153 nomes, 125 seguem sem raiz: pessoas físicas não têm CNPJ; clubes aparecem com grafia diferente da cadastrada ("Sociedade Anônima **do** Futebol" × "**de** Futebol"), e tabelas achatadas pelo PDF misturam nome e número. Resolver os dois últimos pede casamento aproximado de nomes, que arrisca juntar duas empresas; precisa de decisão sua e de mais amostras.
3. **Seleção de documentos da IA, o que sobrou.** Agrupar variáveis do mesmo documento num só pacote muda o contrato de `import-answers` e do registro `case-timeline-ai-filler.run/1`, e escolher melhor os documentos exige respostas de verdade para comparar (hoje 0% de rendimento, 5 `sem_resposta`). Fica para quando houver respostas.
4. **Autor da peça, o que sobrou.** Separar parte de terceiro dentro do protocolo, ligando a peça a uma parte (procuração, assinatura, cabeçalho). Pré-requisito para qualquer análise de posições.
5. **Proposições do mercado relevante.** Só depois dos itens 3 e 4: variável nova no filler (produto, geografia, autor), validação de texto livre com trecho literal, promoção sempre por pessoa. Antes de enviar documentos reais a um modelo, decidir privacidade e custo.
6. **Coleta de decisões do Tribunal** para jurisprudência (os indícios nas peças coletadas já existem: citações, notas de rodapé, dossiês classificados pelo modelo), como pacote próprio e com a política de coleta educada do `sei-collector`. **Não feito**: outra coleta, com rede.

## 5. Riscos e decisões que são suas

- Mandar texto de documentos a um serviço externo é decisão sua (privacidade e custo); nada disso é feito pelo projeto.
- Um grupo econômico exigiria um CSV mantido por você, o que reverte a decisão atual de `dict/` (empresas vêm da base e dos documentos, não de lista).
- Promover uma resposta de IA a valor do processo continua sendo ato humano (`promote --reviewer`).
