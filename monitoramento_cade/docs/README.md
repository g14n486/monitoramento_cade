# Documentação

Uma árvore só. Cada página abre com a trilha até aqui, e cada nível aponta para as páginas de baixo. Comece pela [metodologia](methodology.md); depois desça pela etapa que interessa, na ordem em que os dados passam por elas.

O [`README` do repositório](../README.md) traz a instalação e a coleta (etapa 0). Visão do produto final (triagem, texto, LLM, RAG): `proposta_de_arquitetura_pipeline_cade.md`, mantida fora deste repositório.

## Visão geral

- [Metodologia](methodology.md): etapas, princípios de evidência, como se evita overfitting, como mudar o sistema, roteiro de uso e glossário
- [Arquitetura](architecture.md): pacotes, fluxo de uma execução, fronteiras, convenções de cache, log e erro, como acrescentar uma fonte
- [Processos do CADE e fontes documentais](processos_cade_fontes_documentais.md): referência do domínio, de que natureza é cada processo e em que peça cada fato aparece
- [Custos e tempos de processamento](custos_e_tempos.md): o que cada etapa custou na base real e a estimativa para 100 e 1.000 processos
- [Validação de padrões de leitura](validacao_de_padroes.md): como uma regra prova que serve a outros processos, e o primeiro teste em processos não vistos
- [Plano: base incremental e relações entre documentos](plano_incremental_e_relacoes.md): textos guardados, build incremental, coleta sem repetição e a relação do documento SEI citado
- [Vocabulário de classificação](vocabulario.md): todos os termos que dão tipo a documentos, trechos, fatos e pessoas, onde nascem e onde ficam, com os achados de 14/12/2026
- [Estágios da base](estagios_da_base.md): o que cada estágio grava, o que o deixa velho, o custo medido e onde estava o gargalo

## As etapas, na ordem do pipeline

### 0. Coleta (`sei-collector`)

- [A Pesquisa Pública do SEI na prática](sei_portal.md): como o portal se comporta (verificado em dez/2026) e o que ainda não tem amostra; o bloqueio por volume e como a coleta o evita
- [Modelo de dados da coleta](data_model.md): tabelas, chaves naturais, `first_seen_at` e consultas de exemplo

### 1 e 2. Construção da linha do tempo, por regra, e auditoria (`case-timeline-builder`)

- [case-timeline-builder](case-timeline-builder/README.md): variáveis no tempo, cronologia de fatos, partes, advogados e consultorias, cada fato com o documento que o prova
  - [Verificações por tipo de caso](case-timeline-builder/verificacoes_por_tipo.md): do geral ao AC sumário e ordinário, com regras, variáveis e testes de cada nível
  - [Gatilhos](case-timeline-builder/triggers.md): o que cada título, andamento e tipo cadastral dispara
  - [Eventos](case-timeline-builder/events.md): a cronologia de fatos e as regras lidas do texto
  - [Variáveis e perfis](case-timeline-builder/variables.md)
  - [Extração de valores e participações](case-timeline-builder/extraction.md)
  - [Premissas](case-timeline-builder/premises.md)
  - [Decisões](case-timeline-builder/decisions.md)
  - [Amostras reais e fixtures](case-timeline-builder/fixtures.md)
  - [O que ainda falta verificar](case-timeline-builder/pending.md)

### 3 e 4. Preenchimento assistido e execução do modelo (`case-ai-packs`, `case-ai-runner`)

- [case-ai-packs](case-ai-packs/README.md): pacotes de contexto, conferência pelo contexto, conferência das respostas e promoção confirmada por pessoa
  - [Indícios de jurisprudência e o modelo mais barato](resumo_jurisprudencia_ia.md): citações, dossiês e o resultado da execução na base
  - [Perguntas por lacunas: embasamento teórico e como validar](metodologia_ia_lacunas.md): a literatura por trás de cada escolha, os protocolos 1 a 3, as métricas e o gabarito
- [Leitura por documento](leitura_por_documento.md): o que foi construído do plano das fichas (triagem, esquema por família e órgão, pastas de leitura, métricas, consolidação em SQL, `ficha.md`), como usar e o que espera o piloto

### 5. Base consolidada (`case-consolidation`)

- [case-consolidation](case-consolidation/README.md): `consolidado.sqlite3`, com fichas, evidências e seu estado de conferência, e alertas para auditoria
  - [Base de dados para o painel](dashboard_data_model.md)
  - [Levantamento: base consolidada, cobertura e a linha do tempo do painel](levantamento_painel_e_base.md): registro de 14/12/2026, superado em parte (o `publish` proposto ali deu lugar às tabelas `tela_*`): o que o painel pedia e de onde vinha cada dado. O estado atual está na [base de dados para o painel](dashboard_data_model.md)

## Planos e tarefas pendentes

- [Fichas: comparação e plano de leitura por documento](plano_fichas_leitura_por_documento.md): as fichas da pesquisa_cade e as deste projeto, a leitura por documento consolidada em SQL, custo comparado e otimizações (construído em 16/12/2026, sem leitura real: [leitura por documento](leitura_por_documento.md))
- [Tarefa pendente: OCR](tarefa_ocr.md): páginas sem texto, para executar depois
- [Guia de redação para o economista](guia_redacao_economista.md): como escrever e revisar a documentação para quem vai julgar a análise econômica

## Histórico: registros datados, superados em parte

Cada página abre dizendo a data e o que já mudou. O estado atual está na [arquitetura](architecture.md), nos [estágios da base](estagios_da_base.md) e na página de cada etapa.

- [Crítica do projeto, por camada](critica_do_projeto.md): medida na base real em 10/12/2026, com o andamento de cada ponto
- [Plano de evolução](plano_evolucao.md): diagnóstico do modelo de dados de 10/12/2026, o que foi feito e o que foi adiado
- [Plano da base consolidada](plano_base_consolidada.md): três bases, fichas, proveniência e decisões
- [Dicionário dinâmico](plano_dicionario_dinamico.md): CSV como fonte, versões na base, sugestões da IA decididas por pessoa (implementado em 10/12/2026; o código está em `cade-dictionaries`)
