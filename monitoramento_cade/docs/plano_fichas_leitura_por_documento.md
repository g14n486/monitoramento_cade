[Documentação](README.md) › Fichas: comparação e plano de leitura por documento

# Fichas: comparação entre as duas abordagens e plano de leitura por documento

Estado em 15/12/2026 (seção 5.7 acrescentada em 16/12/2026 com otimizações ancoradas na Lei nº 12.529/2011; em 16/12/2026 também as métricas por leitura (5.8), a avaliação contra o gabarito (5.9), um exemplo de leitura (3.9) e as referências (8)). Compara as fichas de `pesquisa_cade/04_fichas` com a base deste projeto, propõe como trazer o método das fichas para cá sem perder a base estruturada, mede o custo das duas abordagens e lista como otimizar. **Construído em 16/12/2026, sem nenhuma leitura real** (seção 7 e [leitura por documento](leitura_por_documento.md)): o código, as tabelas, as views e os testes existem; o piloto, o gabarito e o que depende deles não. Números marcados como **medido** vêm dos logs ou da base; os marcados como **estimado** são projeção.

## 1. As duas abordagens

| | **pesquisa_cade/04_fichas** | **monitoramento_cade** |
|---|---|---|
| Grão | uma ficha por **processo**, em Markdown: 53 chaves YAML, Síntese, 3 tabelas (partes e representação, documentos, cronologia) e Observações | `ficha_documento`, uma linha por **documento**; o caso é a agregação |
| Quem extrai | um LLM (Codex, gpt-6-luna e gpt-6.1-terra, esforço alto) lê o processo inteiro numa chamada, até 600 mil caracteres, ou em partes que um consolidador junta | regras do `case-timeline-builder` e perguntas pequenas por documento ao Haiku (`case-timeline-ai-runner`) |
| Prova | SEI e localizador em texto livre na célula | tabela `evidencia`: página, trecho e `id_execucao` |
| Saída | arquivos `.md`; `03_base_triagem.R` gera parquet e xlsx | `consolidado.sqlite3`, com `CHECK` e vocabulário fechado |
| Escala | ~8,2 mil pastas de processo | 6 processos, 1.571 documentos |

### Pontos positivos

**pesquisa_cade**
- Cobertura: milhares de processos com ficha; é o único dos dois que serve hoje para triagem.
- Riqueza semântica: objeto, natureza da operação, condutas, decisão, trânsito em julgado e duração prontos. A Tabela 1 (parte × escritório × advogado × consultoria) responde quem representou quem.
- Dicionários maduros: advogados com 13 mil linhas e consultorias com 389 (aqui, 3 linhas).
- Lê todos os documentos, inclusive ofícios, e-mails e certidões (Tabela 2).
- Legível por pessoas: Síntese e `resumo_busca` servem a um leitor ou a outro agente sem SQL.

**monitoramento_cade**
- Histórico de graça: cada documento diz só o que afirma, e a trajetória sai da ordenação (`caso_rito_historico`, `caso_rito_trajetoria`). Não há ficha a "atualizar".
- Prova verificável por máquina: o trecho pode ser conferido contra o texto, e cada valor aponta para a execução (commit, modelo, esforço, prompt).
- Determinístico e barato: build em segundos; 313 respostas de IA por cerca de US$ 0,30; dois modelos comparáveis sobre o mesmo pacote.
- Forma garantida pelo esquema, e não pelo prompt.
- Operação simples: o consolidado é derivado, apagado e refeito, sem migração.

### Pontos negativos

**pesquisa_cade**
- A forma não é garantida: em 08700.000266/2016-42, `outras_partes` tem duplicatas (Onconsult, Memorial Guararapes, Hospital de Ávila, Santa Teresinha, Unidade de Hemoterapia), embora o prompt proíba.
- Erros nos campos-chave: o LOG-FRENTE de 02/12/2026 registra 9 fichas retificadas em `rito_convertido` e `declarado_complexo`, achadas pelo detector de eventos deste projeto. A regra da linha 118 do `prompt-fichas.md` continua sabidamente errada (marca como convertido o caso que só passou pelo Tribunal).
- Miolo omitido: documento longo é lido só pelo início e pelo fim, e parecer, voto e nota técnica são justamente os longos. No modo particionado, o consolidador nunca vê os documentos.
- Nada verificado: `ficha_verificacao: "Não verificada"` é o padrão, a calibração usa 2 processos de referência, e as retificações registram "sem revisão humana".
- Ficha como retrato: a atualização exige proteção contra perdas, recomposição da ficha anterior e bloqueios. A rodada de 25/11/2026 falhou com 133 pendentes; a agenda trata um processo por dia.
- Operação frágil: trava global, calibração por hash, agenda Codex, avisos por Outlook, caminhos `\\appy\...` e estado espalhado em JSON.
- Templates divergentes: o LEIA-ME aponta `05_templates` como os atuais, a rotina usa `04_templates`, e os quatro arquivos comuns têm hashes diferentes; `05_templates` nem tem o `prompt-fichas.md`.

**monitoramento_cade**
- Amostra pequena: 6 processos, com as regras calibradas nesses mesmos 6; nenhum cartel e nenhuma conversão de rito real.
- Lê pouco: o builder lê 20% dos documentos (307 de 1.571) e descarta e-mails, certidões e ofícios pelo tipo.
- Semântica rasa: sem objeto, síntese, natureza horizontal ou vertical, valor da operação; o desfecho é lido só nos formatos já vistos.
- Entidades quase ausentes: 3 linhas no dicionário, sem descoberta de novos nomes; 28 de 153 partes com raiz de CNPJ.
- Sem narrativa: ótimo para filtrar no painel, ruim para entender o caso.

**Em comum:** nenhum dos dois mede acerto contra um gabarito humano. Nenhum pode dizer que é mais preciso, só que é mais **conferível**.

### O que um pode tomar do outro

- O monitoramento pode tomar da pesquisa: os dicionários de advogados e consultorias; o desenho da Tabela 1; Síntese, `resumo_busca` e objeto como campos de LLM no consolidado, com `id_execucao`.
- A pesquisa pode tomar do monitoramento: a prova em tabela, com trecho literal; valores por documento, o que elimina a lógica frágil de atualização; as regras determinísticas como conferência automática das fichas (o que já aconteceu em 02/12).

## 2. Primeira proposta: ficha por processo com JSON validado

Mantém coleta, cache de texto, `consolidado.sqlite3` e painel; troca a extração pela ficha de processo lida por LLM, como na pesquisa_cade, com uma diferença decisiva: **o modelo devolve JSON validado, e não Markdown**. A base guarda o JSON como verdade, e o `.md` é gerado para leitura humana.

| Camada | Hoje | Proposta |
|---|---|---|
| Coleta (`sei-collector`, `var/data/sei/documents/`) | fica | igual |
| Texto (cache por `sha256` + extrator) | fica | vira o insumo do modelo |
| `case-timeline-builder` | extrai | só confere: rito, complexidade e desfecho viram alerta quando divergem |
| `case-timeline-ai-runner` | um pacote por pergunta | leitura por lote de documentos e consolidação por processo, com `claude -p --json-schema` |
| `consolidado.sqlite3` | fichas de documento | ficha de processo em tabelas, mais a ficha de documento enriquecida |
| Painel | `painel_*` | as mesmas views, apontando para as novas tabelas; `resumo` deixa de ser `NULL` |

Fluxo: leitura (map) por lote de documentos, com cache por hashes dos documentos, versão do prompt e modelo; consolidação (reduce) que recebe as leituras e devolve o JSON da ficha; conferência em código (esquema, trecho existe no texto, comparação com as regras).

Esta proposta foi superada pela da seção 3, que leva a consolidação para SQL. Ficam dela as tabelas (seção 3.4), os arquivos no disco e a importação do acervo.

## 3. Proposta adotada: leitura por documento no modelo das fichas, consolidação em SQL

Mantém o grão de documento deste projeto e usa o vocabulário e o rigor das fichas da pesquisa_cade. **A consolidação é SQL, e não chamada ao modelo**: o estado do processo em qualquer data é uma consulta determinística e reproduzível. É o que o [plano da base consolidada](plano_base_consolidada.md) já pedia ("ficha do caso consolidada pelas fichas dos documentos"), com o modelo preenchendo a ficha de cada documento no lugar das regras.

```
documento (sha256 + texto do cache)
   └─ leitura pelo modelo, no esquema da ficha  ──►  JSON cru no disco (imutável)
          └─ conferência em código (enum, trecho existe no texto)
                 └─ importação para SQL (leitura, afirmação, ato, representação)
                        └─ agregação em SQL por regra declarada  ──►  ficha do processo, linha do tempo, painel
                               └─ ficha.md gerada para leitura humana
```

### 3.1 Leitura por documento

Esquema JSON derivado do `ficha-modelo.md` e do `dicionario-campos.md`, recortado para o que **um documento pode afirmar**:

```json
{
  "categoria": "<enum do dicionário>",
  "descricao": "até 40 palavras (Tabela 2)",
  "atos": [{"ato": "<enum da lista fechada>", "data": "AAAA-MM-DD", "orgao": "...", "trecho": "...", "pagina": 3}],
  "afirmacoes": [{"campo": "rito_convertido|declarado_complexo|decisao_resultado|medida_preventiva|situacao|objeto|natureza_operacao|...",
                  "valor": "<enum quando o campo é controlado>", "trecho": "...", "pagina": 2}],
  "partes": [{"nome": "...", "papel": "<enum>", "cnpj": "", "habilitacao": "<enum>", "trecho": "...", "pagina": 1}],
  "representacao": [{"parte": "...", "escritorio": "", "advogado": "", "oab": "", "consultoria": "", "consultor": "", "trecho": "...", "pagina": 5}],
  "processos_citados": [{"numero": "...", "relacao": "<enum>", "trecho": "..."}]
}
```

- Forma garantida pelo `--json-schema`, que o `model_call.py` já usa: sem regra de forma no prompt e sem duplicata em lista.
- O prompt reaproveita as seções 1 e 3 do `prompt-fichas.md` (o que não entra, ausência literal, nada de mérito); as regras de frontmatter e de tabela saem.
- Documento longo é dividido em pedaços com o mesmo esquema e juntado em código. Nada é cortado no meio. Os modelos usam mal o que fica no meio de um contexto longo (Liu et al., 2024), o que é justamente a falha da leitura "início e fim" da pesquisa_cade; o tamanho do pedaço é parâmetro do piloto (5.8).
- Um campo curto `motivo` (até 25 palavras) fica no esquema até o piloto dizer se tirá-lo custa acerto (5.4).
- Documentos curtos podem ir vários por chamada, com resposta por documento; o cache é gravado por documento.
- Contexto mínimo e estável no cabeçalho: classe, número e interessados da autuação (`case_interested_parties`). O hash desse contexto entra na chave.

### 3.2 Versionamento

```
var/leituras/<sha256 do documento>/
    <prompt_version>__<modelo>__<esforco>/
        entrada.md        o prompt como enviado
        resposta.json     a saída validada
        meta.json         métricas da chamada (seção 5.8), commit, hash do contexto, resultado da conferência
        cli.json          a saída inteira do CLI, sem `result`: campo novo do CLI não se perde
```

- Chave da leitura: `(sha256, extrator, hash do contexto, prompt_version, schema_version, modelo, esforço)`, o mesmo princípio do produtor na chave da versão 4 de `case_ai_proposals`. Nada é sobrescrito; comparar modelos ou prompts é um `JOIN`.
- A tabela `leitura` fica no processamento (durável). O consolidado continua derivado; se a base se perder, é reconstruída a partir dos JSON.
- Leitura vigente escolhida no `config.toml` (por exemplo `[leitura] prompt_version = "ficha-doc-3"`, `model = "..."`). Voltar à metodologia de uma data passada é mudar uma linha.
- Atualização sem maquinaria: só documento novo gera chamada; o histórico é o conjunto de leituras.

### 3.3 Consolidação em SQL

Tabelas longas, direto do JSON:

```sql
afirmacao      (id_sei_process, id_sei_document, document_date, campo, valor, pagina, trecho, verificado, id_leitura)
ato            (id_sei_process, id_sei_document, data, ato, orgao, pagina, trecho, id_leitura)
parte_citada   (id_sei_process, id_sei_document, nome, nome_key, papel, cnpj_root, habilitacao, id_leitura)
representacao  (id_sei_process, id_sei_document, parte_key, escritorio_key, advogado, oab, consultoria_key, origem, id_leitura)
```

A regra de agregação é dado versionado no git, `regra_agregacao.csv`:

| campo | regra | observação |
|---|---|---|
| `data_autuacao`, `origem_processo` | `primeira` | a primeira afirmação por data |
| `fase_atual`, `situacao` | `ultima` | a mais recente por data, empate pelo SEI |
| `decisao_resultado`, `decisao_instancia` | `decisoria` | a última decisão de mérito, Tribunal acima de SG, embargos à parte (generaliza `caso_resultado`) |
| `rito_convertido`, `declarado_complexo` | `qualquer_ato` | "Sim" só com ato de conversão ou declaração; corrige por construção o erro da linha 118 do prompt |
| `requerentes`, `escritorios`, … | `uniao` | `DISTINCT` por `nome_key` |

Views:
- `caso_campo_historico`: cada valor afirmado, com o anterior (`LAG`); generaliza `caso_rito_historico` e dá o estado do caso em qualquer data.
- `caso_campo_vigente`: aplica a regra; equivale ao frontmatter.
- `caso_campo_conflito`: documentos de mesmo nível com valores diferentes; vira alerta.
- `caso_linha_do_tempo`: `ato` ordenado por data e SEI (Tabela 3); alimenta `painel_evento` e `painel_etapa`.

### 3.4 Tabelas da ficha do processo e consultas

Para o que o painel e a ficha gerada leem (SQL comum, lista como linha, sem JSON em coluna de filtro):

```sql
ficha_processo   (id_sei_process PK, id_execucao, objeto, natureza_operacao, setor, fase_atual, decisao_resultado, ...,
                  sintese, resumo_busca, arquivo_md)
ficha_lista      (id_sei_process, lista, nome, nome_key, PK(id_sei_process, lista, nome_key))
ficha_vinculo    (id_sei_process, parte, papel, habilitacao, escritorio, advogado, oab, consultoria, id_sei_document,
                  origem CHECK IN ('documento','dicionario'))
ficha_observacao (id_sei_process, tipo, texto, id_sei_document)
```

- Índices em `ficha_lista(lista, nome_key)`, `ficha_vinculo(escritorio)` e `(consultoria)`: "processos com a consultoria X" é um índice, e não um `LIKE`.
- Busca textual sobre `sintese`, `resumo_busca` e `descricao`: FTS5 em tabela à parte no SQLite, `tsvector` no Postgres.
- `tela_*` materializadas no build, como hoje.

### 3.5 O que o SQL não resolve

- **Síntese e `resumo_busca`:** uma chamada pequena cuja entrada são as views consolidadas, não os documentos, com cache pelo hash desses fatos. Opcional para o painel.
- **Mesma entidade com nomes diferentes:** `nome_key`, raiz de CNPJ e os dicionários de advogados e consultorias, aplicados no SQL.
- **Contexto entre documentos** (papel de uma parte dito em outro documento, embargos e mérito): contexto da autuação, regra `decisoria` e o que sobrar em `caso_campo_conflito`.
- **Correção humana:** `dict/correcoes.csv` vira afirmação com `metodo = 'humano'` e precedência máxima; sobrevive a qualquer releitura.
- **Regras do builder** ficam como conferência: rito, complexidade e desfecho por regex, comparados com `afirmacao`.

### 3.6 Arquivos para leitura humana

- `var/fichas/<processo>/ficha.md`, gerada do SQL no layout do `ficha-modelo.md` (frontmatter, Síntese, três tabelas, Observações), com links para o PDF local e para o SEI, a data e o produtor da consolidação. Nunca editada à mão.
- `var/leituras/…/resposta.json` mostra o que o modelo disse sobre cada documento.

### 3.7 Importar o acervo da pesquisa_cade

A ficha de processo se divide por documento em boa parte: a Tabela 2 é por SEI; a Tabela 3 tem o SEI de cada ato; a coluna de evidência da Tabela 1 tem o SEI de cada vínculo; `decisao_sei`, `conversao_rito_sei`, `medida_preventiva_sei` e `origem_sei` apontam o documento de cada campo. Isso entra como leituras com `metodo = 'importado'`. O que não tiver SEI fica como afirmação do processo, sem documento e com precedência baixa.

### 3.8 Ordem

1. Esquema JSON e prompt, a partir do `ficha-modelo.md` e do `dicionario-campos.md` (resolver antes a divergência entre `04_templates` e `05_templates`).
2. Rodar nos 6 processos (1.571 documentos); medir custo e tempo por documento; comparar com o builder e, se houver, com a ficha da pesquisa_cade.
3. Tabelas longas, `regra_agregacao.csv` e as views `historico`, `vigente`, `conflito` e `linha_do_tempo`.
4. Apontar as `painel_*` para as novas views; o builder passa a ser só conferência.
5. Importar o acervo da pesquisa_cade e escrever o gabarito humano nos termos da seção 5.9.

Riscos: mais chamadas (cada documento lido uma vez só), o que o passo 2 mede; perda de contexto entre documentos, por isso `caso_campo_conflito` precisa ser olhado.

### 3.9 Exemplo de uma leitura

**Ilustrativo**: documento, trechos e números inventados para mostrar a forma; os nomes de campo do `meta.json` são os que o CLI devolve (chamada de teste de 16/12/2026). Um despacho da SG em AC.

Entrada, com o prefixo estável antes e o que varia no fim (5.2):

```
[system] instruções ficha-doc-3 (meta: ~5 mil tokens) + esquema da família AC (5.7.1)
[user]   contexto: classe=AC, processo=08700.0XXXXX/2026-XX, interessados=[A S.A., B Ltda.]
         documento: tipo=Despacho SG, unidade=SG/CGAA2, data=2026-05-12
         trechos: [1] "Trata-se de ato de concentração..." [2] ... [17] "...aprovo sem restrições..."
```

`resposta.json`, com trechos numerados (5.4):

```json
{
  "categoria": "despacho_decisorio",
  "descricao": "Despacho da SG que aprova sem restrições a aquisição de controle de B por A, rito sumário.",
  "atos": [{"ato": "aprovacao_sem_restricoes_sg", "data": "2026-05-12", "orgao": "SG", "trecho_id": 17}],
  "afirmacoes": [{"campo": "decisao_resultado", "valor": "aprovacao_sem_restricoes", "trecho_id": 17},
                 {"campo": "natureza_operacao", "valor": "aquisicao_de_controle", "trecho_id": 2}],
  "partes": [{"nome": "A S.A.", "papel": "requerente", "trecho_id": 1}],
  "motivo": "Dispositivo do despacho no trecho 17."
}
```

`meta.json` (valores **estimados**, proporcionais aos de [custos_e_tempos.md](custos_e_tempos.md)):

```json
{
  "id_leitura": "lei-3f9a…", "sha256": "…", "extrator": "…", "prompt_version": "ficha-doc-3", "schema_version": "ac/1",
  "modelo_pedido": "claude-haiku-5-5", "modelo_usado": "claude-haiku-5-5", "esforco": "medium",
  "tokens": {"entrada": 1200, "cache_criado_5m": 0, "cache_criado_1h": 0, "cache_lido": 5000, "saida": 380, "raciocinio": 60},
  "tokens_texto_documento": 1200, "pedacos": 1, "custo_usd": 0.0012, "base_custo": "list",
  "duracao_ms": 4100, "duracao_api_ms": 3900, "ttft_ms": 900, "turnos": 2, "stop_reason": "tool_use",
  "conferencia": {"esquema_ok": true, "trechos_validos": 4, "trechos_pedidos": 4, "invariantes_violados": []}
}
```

## 4. Custo comparado

Fontes: os 267 registros de `pesquisa_cade/04_fichas/00_guia/rotina_diaria/execucoes/*/log_chamadas.csv` (216 pares processo-rodada) e [custos_e_tempos.md](custos_e_tempos.md).

### 4.1 Erro no relatório de simulação da pesquisa_cade

`RELATORIO_SIMULACAO_TEMPO_CUSTO.md` diz 3.170 minutos no total e média de 11,87 min por chamada. Nos logs, o maior valor de `minutos` é **4,7**, e a soma é **cerca de 372 min (média de 1,4 min)** (medido). O total errado é cerca de 8,5 vezes o certo, o que bate com decimais com vírgula lidos como inteiros ("1,9" → 19). A frase "a média é elevada por chamadas longas" não tem base e precisa ser corrigida.

### 4.2 Comparação

| | **pesquisa_cade** (logs, medido) | **monitoramento_cade** ([custos e tempos](custos_e_tempos.md), medido) |
|---|---|---|
| Modelo | gpt-6-luna e gpt-6.1-terra, esforço alto | claude-haiku-5-5, esforço médio |
| Por chamada | ~52 mil tokens de entrada, ~4,4 mil de saída | ~3,5 mil de entrada (2,4 mil criados em cache, 1,1 mil lidos), ~920 de saída |
| Ficha nova (mediana: 13 docs, 1 chamada) | 65 mil de entrada, 6,7 mil de saída, 2,1 min | — |
| Atualização (mediana: 3 docs) | 47 mil de entrada, 3,1 mil de saída, 1,0 min | — |
| Processo de 181 docs (média do monitoramento) | ~400 mil de entrada (**estimado**: ~42 mil fixos + ~1,9 mil por documento; o maior nos logs tem 50 docs) | ~180 mil de entrada, ~48 mil de saída, ~2 min com 3 em paralelo |
| US$ por processo | não calculável: `custo_usd = NA` em todos os registros | ~US$ 0,05, equivalente de API informado pelo CLI |
| O que entrega | ficha completa: 53 campos, 3 tabelas, síntese | 4 perguntas (rito, complexidade, representadas, jurisprudência), com 65% de respostas válidas |

### 4.3 Leitura

1. Em tokens, a pesquisa_cade gasta cerca de 2 vezes mais na entrada e menos na saída para um processo do mesmo tamanho (a saída do monitoramento é alta por causa da justificativa livre).
2. O custo em dinheiro depende quase todo do preço por token: custo da pesquisa ≈ (2 × razão de preço de entrada GPT-6/Haiku + 0,5 × razão de preço de saída) × custo do monitoramento. Com GPT-6 a 10 vezes o Haiku por token, algo como 10 a 20 vezes mais caro por processo. Não se sabe se `tokens_saida` do Codex inclui o raciocínio do esforço alto; se não incluir, o custo real é maior. Fechar em dólares exige a tarifa do gpt-6-luna e do gpt-6.1-terra (entrada, saída e cache).
3. Por resultado, a conta se inverte: o monitoramento gasta US$ 0,05 para 4 perguntas, com um terço das respostas vazio; a pesquisa entrega a ficha inteira na mesma faixa de tokens.
4. Lição para a seção 3: cerca de 40 mil dos 42 mil tokens de uma atualização de 1 documento são texto fixo (prompt, dicionário de campos, Anexo C). Repetido a cada documento, um processo de 181 documentos custaria ~7 milhões de tokens. A leitura por documento só se paga com prefixo em cache, lotes de vários documentos e dicionários fora do prompt (seção 5).

## 5. Como otimizar a leitura por documento

> **custo ≈ nº de chamadas × (texto fixo + texto dos documentos + saída) × preço do modelo**

O texto fixo domina hoje: `prompt-fichas.md` (68 KB), `dicionario-campos.md` (37 KB) e `ficha-modelo.md` (7 KB) somam 112 KB, uns 30 mil tokens. Cortado o texto fixo, domina o texto dos documentos, e depois a saída.

### 5.1 Chamar menos o modelo
- Triagem antes do modelo: e-mails (495) e certidões (259) são 48% dos 1.571 documentos. A categoria sai de `document_kind` (`categoria_por_tipo_de_documento.csv`) e a descrição do título e dos metadados. Ofícios e questionários vão com esquema curto (destinatário, assunto, prazo).
- Esquema por categoria, cruzado com espécie processual e órgão emissor (seção 5.7.1): completo para nota técnica, parecer, voto e despacho decisório; partes e representação para petição; só atos para expediente — excluindo os campos juridicamente impossíveis para aquela espécie ou órgão.
- Leitura em duas etapas pelos atos-âncora legais (seção 5.7.2): ler primeiro as peças de decisão e consolidação previstas em lei para definir o alcance da leitura do restante dos autos.
- Ler cada arquivo uma vez só, mesmo entre processos: a chave é o `sha256`.
- Ler só o que é novo.

### 5.2 Texto fixo menor e em cache
- Prompt só com o que um documento precisa; as listas fechadas vão para o `--json-schema` como `enum`, particionado por família legal do art. 48 da Lei nº 12.529/2011 (seção 5.7.1). Meta: ~5 mil tokens, contra ~30 mil.
- Dicionários de advogados e consultorias fora do prompt: o modelo extrai os nomes como escritos e o SQL casa depois. O dicionário também sai da chave do cache, e crescer o dicionário não obriga a reler nada.
- Prefixo idêntico byte a byte, com o que varia no fim. Hoje o CLI cria ~2,4 mil tokens de cache a cada chamada, sinal de que nem isso é reaproveitado: verificar se o esquema, que muda por pacote, vem antes do prefixo, e aquecer o cache com 1 chamada antes de abrir as 3 em paralelo.
- O CLI grava o cache com validade de **1 hora** (medido em 16/12/2026: uma chamada isolada criou 4.345 tokens em `ephemeral_1h_input_tokens` e não leu nenhum). Segundo a documentação da Anthropic, gravar cache de 1 h custa cerca de 2 vezes a entrada normal, e o de 5 min cerca de 1,25 vez. Gravar sem nunca ler sai mais caro do que não ter cache. Por isso `meta.json` separa as duas validades, e a taxa de acerto do cache (5.8) diz se a alavanca funciona.
- A saída estruturada usa um turno a mais (`num_turns = 2`, `stop_reason = "tool_use"`), que também é cobrado e entra na medição.

### 5.3 Menos texto de documento
- Remover texto repetitivo: carimbo "Documento assinado eletronicamente…", cabeçalhos e rodapés por página, códigos verificadores, URLs de autenticação.
- Anexos grandes e planilhas: só as páginas que o filtro de palavras-chave do builder aponta; o resto marcado como "não lido".
- Documentos curtos em lote de até ~N mil tokens, com resposta e cache por documento.

### 5.4 Menos saída
- Trechos numerados em vez de trecho copiado: o código numera os parágrafos (como nos pacotes de lacuna) e o modelo devolve `{"campo": ..., "valor": ..., "trecho_id": 17}`. Corta a saída e torna a verificação exata.
- Justificativa curta, e não livre (os ~920 tokens por resposta de hoje). Cortá-la de vez não é ganho garantido: restringir a saída a um formato estrito pode derrubar o acerto (Tam et al., 2024), e raciocinar antes de responder melhora tarefas de várias etapas (Wei et al., 2022). O piloto compara três braços: sem `motivo`, `motivo` de até 25 palavras e raciocínio interno com orçamento baixo. O CLI mede o raciocínio à parte (`thinking_tokens`), então o custo de cada braço é medido, e não suposto.
- Omitir lista vazia e campo ausente.
- Esforço baixo ou médio; medir o rendimento antes de subir.

### 5.5 O modelo certo para cada documento
- Haiku como padrão; sobem para um modelo maior só os documentos decisórios, o que cair em `caso_campo_conflito` (após aplicada a hierarquia legal de competência da seção 5.7.3) e o que falhar na conferência. É uma cascata de modelos no sentido de FrugalGPT (Chen, Zaharia e Zou, 2023), com uma vantagem: o critério para subir é externo ao modelo (esquema, trecho, invariante legal, conflito), e não a confiança que o modelo declara.
- Releitura de uma amostra (cerca de 5% dos documentos, mesma chave) para medir a concordância do modelo consigo mesmo, porque o CLI não expõe temperatura. Documento em que duas leituras discordam também sobe de modelo (Wang et al., 2023).
- Batch API para a carga histórica: a documentação da Anthropic informa 50% de desconto em lote assíncrono. Hoje o CLI roda na assinatura e a API é cobrada à parte; para a rotina diária, o CLI basta.

### 5.6 Reler o mínimo quando o método muda
- Versão do prompt por grupo de campos (rito e complexidade, decisão, partes, atos): mudar a regra de rito relê só os documentos candidatos a rito.
- Chave da leitura sem nada que não mude o resultado: nem dicionário, nem data, nem caminho.

### 5.7 Otimizações ancoradas na Lei nº 12.529/2011

As otimizações abaixo usam regras estruturais da [Lei nº 12.529, de 30 de novembro de 2011](https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12529.htm) (Lei de Defesa da Concorrência) para **podar esquemas**, **reduzir escalonamento de modelos**, **resolver conflitos em SQL sem IA** e **priorizar a coleta no SEI**. Separa-se o que decorre de **incompetência ou impossibilidade legal** (poda segura de campos e regras determinísticas) do que decorre de **prazos legais** (usado apenas para agendamento de coleta, nunca para presumir desfecho).

#### 5.7.1 Poda de esquema por espécie processual e competência do órgão

A lei define um rol fechado de procedimentos e distribui competências exclusivas entre Superintendência-Geral (SG), Tribunal (Plenário e Conselheiro-Relator), Procuradoria Federal Especializada (ProCADE) e Departamento de Estudos Econômicos (DEE). Como a classe cadastral e a unidade emissora constam nos metadados do SEI, cada chamada ao modelo recebe apenas os campos juridicamente cabíveis para aquele par `(espécie, órgão emissor)`:

| Passo de otimização | Regra de poda no esquema / prompt | Embasamento na Lei nº 12.529/2011 |
|---|---|---|
| **Separar o `--json-schema` por família do art. 48** | Dividir o esquema único de 53 campos em 3 famílias (AC; Condutas PP/IA/PA; APAC e Consulta), preservando prefixo estável por família para o cache. Em AC, omitir campos de conduta, representadas, TCC e leniência; em PP/IA/PA, omitir rito sumário/ordinário, conversão de rito, complexidade, natureza da operação e ACC; em Consulta, omitir fase instrutória de impugnação da SG. | **Art. 48, I–VI** (enumera os seis procedimentos administrativos: I – procedimento preparatório; II – inquérito administrativo; III – processo administrativo sancionador; IV – processo administrativo para análise de ato de concentração; V – procedimento administrativo para apuração de ato de concentração; VI – processo administrativo para sanções processuais incidentais); **Art. 9º, § 4º** ("O Tribunal poderá responder consultas sobre condutas em andamento, mediante pagamento de taxa e acompanhadas dos respectivos documentos"); **Art. 85, caput** (restringe o TCC aos "procedimentos administrativos mencionados nos incisos I, II e III do art. 48"). |
| **Excluir restrições, reprovação e ACC de peças da SG em AC** | Documentos emitidos pela SG em AC não carregam as opções `aprovacao_com_restricoes`, `reprovacao` nem `ACC` no campo `decisao_resultado`; a SG só pode produzir aprovação sem restrições ou impugnação ao Tribunal. | **Art. 54, I** (SG "conhecerá diretamente do pedido, proferindo decisão terminativa, quando o processo dispensar novas diligências ou nos casos de menor potencial ofensivo à concorrência"); **Art. 57, I e II** (concluída a instrução complementar, a SG "I – proferirá decisão aprovando o ato sem restrições; II – oferecerá impugnação perante o Tribunal, caso entenda que o ato deva ser rejeitado, aprovado com restrições ou que não existam elementos conclusivos"); **Art. 9º, V e X** e **Art. 61, caput e §§ 1º–2º** (atribuem exclusivamente ao Plenário do Tribunal aprovar integralmente, rejeitar, aprovar parcialmente com restrições e fixar ACC). |
| **Restringir `declarado_complexo` a despachos/decisões da SG em AC** | Retirar o campo `declarado_complexo` de petições de partes, ofícios, pareceres de terceiros, peças do Tribunal e qualquer processo não-AC. | **Art. 56, caput** ("A Superintendência-Geral poderá, por meio de decisão fundamentada, declarar a operação como complexa e determinar a realização de nova instrução complementar, especificando as diligências a serem produzidas"). |
| **Restringir `prorrogacao_prazo_ac` por origem do pedido/ato** | Distinguir prorrogação de até 60 dias (petição das requerentes) de prorrogação de até 90 dias (decisão do Tribunal provocada pela SG após complexidade), evitando buscar ambos em qualquer peça. | **Art. 88, § 9º, I e II** (o prazo de 240 dias do § 2º somente pode ser dilatado: "I – por até 60 (sessenta) dias, improrrogáveis, mediante requisição das partes envolvidas na operação; ou II – por até 90 (noventa) dias, mediante decisão fundamentada do Tribunal, em que sejam especificados as razões para a extensão, o prazo da prorrogação, que será não renovável, e as providências cuja realização seja necessária para o julgamento do processo"); **Art. 56, parágrafo único** ("Declarada a operação como complexa, poderá a Superintendência-Geral requerer ao Tribunal a prorrogação do prazo de que trata o § 2º do art. 88"). |
| **Excluir `decisao_resultado` condenatória/absolutória de peças da SG, ProCADE e DEE em PA** | Em PA, notas técnicas e despachos da SG (art. 74), pareceres da ProCADE e estudos do DEE alimentam mérito, teses e recomendação técnica, mas ficam fora do esquema de `decisao_resultado` final e de homologação de TCC. | **Art. 74** ("a Superintendência-Geral remeterá os autos do processo ao Presidente do Tribunal, opinando, em relatório circunstanciado, pelo seu arquivamento ou pela configuração da infração"); **Art. 9º, II e V** (compete ao Plenário do Tribunal "decidir sobre a existência de infração à ordem econômica e aplicar as penalidades previstas em lei" e "aprovar os termos do compromisso de cessação de prática"); **Art. 15, I** (ProCADE: "prestar consultoria e assessoramento jurídico ao Cade"); **Art. 17** (DEE: "elaborar estudos e pareceres econômicos"). |
| **Restringir `medida_preventiva` efetiva a atos da SG ou do Conselheiro-Relator** | Petições de partes que *pedem* medida preventiva entram como pedido/ato de parte, não como `medida_preventiva = Sim`; só despachos/decisões da SG ou do Conselheiro-Relator/Tribunal carregam o campo decisório. | **Art. 84** (atribui exclusivamente ao Conselheiro-Relator ou ao Superintendente-Geral a adoção de medida preventiva quando houver indício ou fundado receio de lesão irreparável ou risco de ineficácia do resultado final). |

#### 5.7.2 Leitura em duas etapas pelos atos-âncora legais

Em vez de ler todas as peças de um processo com o mesmo esquema e o mesmo nível de modelo, a leitura começa pelos **documentos que a lei torna obrigatórios ou recapitulativos** e usa o estado provado por eles para reduzir o escopo das demais peças:

1. **Via rápida em AC aprovado sem restrições na SG (Arts. 53, § 2º; 54, I; 57, I; 65):**
   - **Base legal:** o edital publicado após o protocolo ou emenda indica "o nome dos requerentes, a natureza da operação e os setores econômicos envolvidos" (**Art. 53, § 2º**). A aprovação sem restrições pela SG (**Art. 54, I** ou **Art. 57, I**) abre prazo de **15 dias** para recurso de terceiros/agência reguladora ou avocação pelo Tribunal (**Art. 65, I e II**).
   - **Otimização:** quando o caso já tem Edital, Parecer/Despacho de aprovação sem restrições da SG e Certidão de Trânsito em Julgado (sem recurso, avocação nem distribuição ao Tribunal), dispensa-se a busca de campos da fase Tribunal (impugnação, ACC, restrições do art. 61, prorrogação do art. 88, § 9º, II) e o escalonamento de modelo (seção 5.5). A leitura plena concentra-se no Formulário de Notificação, Edital, Parecer SG, Despacho SG e Procurações; expedientes e ofícios intermediários ficam nos metadados ou esquema mínimo.
2. **Atos recapitulativos obrigatórios em PA (Arts. 69, 74, 75 e 79):**
   - **Base legal:** a nota técnica final do inquérito administrativo constitui a **peça inaugural** do PA (**Art. 69**: "cuja nota técnica final, aprovada nos termos das normas do Cade, constituirá peça inaugural"); encerrada a instrução, a SG remete os autos em **relatório circunstanciado** opinando pelo arquivamento ou configuração da infração (**Art. 74**); o Relator pode solicitar parecer da ProCADE em 20 dias (**Art. 75**); e a decisão condenatória do Tribunal especifica obrigatoriamente fatos, providências, prazos e multas (**Art. 79, I–V**).
   - **Otimização:** em PAs extensos, ler primeiro essa espinha dorsal (Nota Técnica inaugural/Despacho de Instauração, Relatório/NT do art. 74, Parecer ProCADE, Voto/Acórdão/Certidão do art. 79) consolida os campos de frontmatter, partes investigadas e desfecho em poucas chamadas; o restante do acervo (petições, ofícios, listas de presença, anexos) passa apenas pelo esquema curto de representação/consultorias (Tabela 1) e atos de cronologia (Tabela 3).
3. **Dispensa de Procedimento Preparatório (Art. 66, § 6º):**
   - **Base legal:** "A representação de Comissão do Congresso Nacional, ou de qualquer de suas Casas, bem como da Secretaria de Acompanhamento Econômico, das agências reguladoras e da Procuradoria Federal junto ao Cade, independe de procedimento preparatório, instaurando-se desde logo o inquérito administrativo ou processo administrativo" (**Art. 66, § 6º**).
   - **Otimização:** quando a autuação ou peça inicial provém desses legitimados, não se procura fase de PP nem conversão PP → IA.
4. **Bloco do DOU recortado pelo NUP (Arts. 53, § 2º e 79, parágrafo único):**
   - **Base legal:** a lei determina publicação oficial de editais de AC (**Art. 53, § 2º**) e decisões do Tribunal (**Art. 79, parágrafo único**, em até 5 dias úteis no DOU), que frequentemente chegam em páginas inteiras do Diário Oficial contendo atos de vários processos.
   - **Otimização:** recortar por regra apenas o bloco correspondente ao número do processo antes de enviar ao modelo (também previsto em [plano_incremental_e_relacoes.md](plano_incremental_e_relacoes.md#usos-ainda-em-aberto)).

#### 5.7.3 Conferência e resolução de `caso_campo_conflito` em SQL sem modelo

Antes de escalar divergências para um modelo maior (seção 5.5), o SQL aplica invariantes legais sobre `afirmacao` e `ato`. Cada invariante é uma função de rotulagem no sentido da supervisão fraca (Ratner et al., 2017). A view `invariante_desempenho` mede, por regra, a cobertura (quantas afirmações a regra alcança), a taxa de disparo e, no gabarito, quantos disparos eram erro de fato. Uma regra que dispara em acerto é corrigida, e não silenciada.

* **Precedência por competência (elimina falsos conflitos):**
  - Opinião da SG no **Art. 74** ("opinando... pelo seu arquivamento ou pela configuração da infração") não conflita com decisão do Plenário no **Art. 9º, II / Art. 79** — a regra `decisoria` em `regra_agregacao.csv` separa `recomendacao_sg` de `decisao_resultado`.
  - Aprovação sem restrições da SG (**Art. 54, I / Art. 57, I**) seguida de avocação ou recurso (**Art. 65**) e decisão diversa do Tribunal (**Art. 61**) é transição histórica válida em `caso_campo_historico`, nunca conflito.
  - Arquivamento de PP/IA pela SG (**Art. 66, § 4º; Art. 67, caput**) seguido de avocação pelo Tribunal e transformação em PA pelo Conselheiro-Relator (**Art. 67, §§ 1º e 2º, II**) é transição válida, não conflito.
  - Proposta de TCC não suspende o PA (**Art. 85, § 6º**); a suspensão só ocorre durante o cumprimento do compromisso homologado, e o arquivamento em relação ao compromissário só ao término do cumprimento integral (**Art. 85, § 9º**). Assim, menção a proposta de TCC não altera `situacao` para suspenso/arquivado.
* **Rejeição automática de extrações juridicamente inválidas (gatilho barato de erro do Haiku):**
  - `aprovacao_com_restricoes` ou `reprovacao` atribuída a peça da SG → viola **Art. 57, I–II** e **Art. 61**;
  - `decisao_condenatoria` ou multa do art. 37 em PP ou IA → viola **Art. 48, I–III** e **Art. 66** (fase inquisitorial);
  - `declarado_complexo = Sim` fora de AC ou sem ato fundamentado da SG → viola **Art. 56**;
  - `TCC` em AC ou `ACC` em PA → viola **Art. 85, caput** vs. **Art. 9º, V e X**;
  - Emenda de petição inicial de AC registrada mais de uma vez como determinação da SG → alerta contra **Art. 53, § 1º** ("determinará, uma única vez, que os requerentes a emendem").
* **Detecção determinística de lacunas de coleta ou sigilo:**
  - AC com distribuição/julgamento no Tribunal sem impugnação (**Art. 57, II**), recurso de terceiro/agência (**Art. 65, I**) ou avocação (**Art. 65, II**) nos autos coletados → marca peça de transição ausente ou restrita;
  - PA com decisão do Tribunal sem nota técnica inaugural (**Art. 69**) ou relatório da SG (**Art. 74**) → marca lacuna de coleta/sigilo antes de acionar LLM.

#### 5.7.4 Priorização da coleta no SEI pelos prazos legais

Como a coleta domina o tempo total do projeto ([custos_e_tempos.md](custos_e_tempos.md#onde-está-o-custo-de-cada-etapa): ~38 peças/hora no orçamento atual do SEI), os prazos da Lei nº 12.529/2011 permitem substituir o intervalo fixo de 30 dias ([plano_incremental_e_relacoes.md](plano_incremental_e_relacoes.md#passo-3-coleta-não-repetir-o-que-já-se-sabe)) por **janelas de alta e baixa prioridade** e **fila de download priorizada**:

| Situação observada nos autos | Marco legal (Lei nº 12.529/2011) | Efeito no agendamento da coleta |
|---|---|---|
| AC aprovado sem restrições pela SG, sem certidão de trânsito | **Art. 65, I e II** — prazo de **15 dias** da publicação para recurso de terceiros/agência ou avocação pelo Tribunal | Consulta frequente (ex.: a cada 2–3 dias) durante os 15 dias + margem de juntada; após trânsito confirmado, cai para revisão espaçada. |
| AC impugnado pela SG ao Tribunal | **Art. 58, caput e parágrafo único** — sorteio do Relator em **48 horas** e prazo de **30 dias** para manifestação do requerente | Prioridade alta nos 35–40 dias seguintes à impugnação para capturar distribuição e manifestação. |
| AC aberto aproximando-se dos tetos legais | **Art. 88, §§ 2º e 9º** — prazo de **240 dias** do protocolo ou emenda, dilatável por até **60 dias** (requisição das partes) ou até **90 dias** (decisão do Tribunal) | Prioridade alta perto das marcas de 240, 300 e 330 dias (sem presumir encerramento — ver seção 5.7.5). |
| PP aberto | **Art. 66, § 3º** — diligências no prazo máximo de **30 dias** | Cadência curta enquanto aberto (ciclo curto para arquivamento ou conversão em IA). |
| IA encerrado ou arquivado pela SG | **Art. 67, caput e §§ 1º–2º** — **10 dias úteis** do encerramento para instaurar PA ou arquivar; se avocado, **30 dias úteis** para o Relator confirmar arquivamento ou transformar em PA | Elevar prioridade logo após encerramento/arquivamento do IA. |
| PA com defesa pendente vs. instrução concluída | **Art. 70** (**30 dias** para defesa); **Art. 73** (**5 dias úteis** após instrução para notificar novas alegações em **5 dias úteis**); **Art. 74** (**15 dias úteis** para remessa ao Tribunal); **Arts. 75–77** (**20 dias** ProCADE; **15 dias úteis** alegações finais; **15 dias úteis** inclusão em pauta) | Cadência baixa durante a instrução probatória longa; prioridade máxima assim que surge despacho de conclusão da instrução (art. 73) ou inclusão em pauta (art. 77). |
| Ordem de download de peças na mesma sessão (limite de 100 MiB) | Peças de ato legal obrigatório (**Arts. 53 § 2º, 54, 56, 57, 61, 65, 67, 69, 74, 75, 79**) | Furar a fila na frente de anexos e planilhas grandes para montar a ficha útil do caso antes de concluir o download integral, mantendo o princípio "coletar tudo". |

#### 5.7.5 Limites: onde a Lei nº 12.529/2011 não autoriza cortar caminho

Para evitar viés na medição econômica ([guia_redacao_economista.md](guia_redacao_economista.md#dê-ao-economista-condições-de-julgar-a-análise)), cinco restrições bloqueiam atalhos indevidos:

1. **Sem aprovação tácita por decurso de prazo em AC:** o **Art. 64 foi vetado** no texto sancionado, e emendas reiniciam a contagem do prazo (**Art. 53, § 1º**; **Art. 88, § 2º**). O pipeline nunca pode inferir aprovação ou encerramento pelo calendário sem peça comprobatória.
2. **Prazos de PP e IA não provam arquivamento:** embora o **Art. 66, § 3º** (30 dias para PP) e o **Art. 66, § 9º** (180 dias para IA) fixem prazos legais, prorrogações sucessivas são rotineiras na prática do CADE. Os prazos servem apenas para priorizar coleta, jamais para encerrar estado.
3. **Rito sumário depende de norma infralegal:** o **Art. 54, I** apenas refere "casos de menor potencial ofensivo à concorrência, assim definidos em resolução do Cade". Os critérios objetivos de enquadramento no rito sumário e o procedimento de conversão vêm de Resoluções do CADE e do Regimento Interno (RICADE), que seguem governando as regras em [verificacoes_por_tipo.md](case-timeline-builder/verificacoes_por_tipo.md#ac).
4. **Representação jurídica e consultorias (Tabela 1) não sofrem poda por competência decisória:** advogados, escritórios e consultorias econômicas atuam em petições, procurações, listas de presença e anexos em qualquer etapa e espécie; a poda da seção 5.7.1 vale para campos de rito, fase e decisão, nunca para extração de atores e representação.
5. **Ausência de peça legal pode ser sigilo, não erro do extrator:** a lei prevê sigilo para inquéritos administrativos no interesse das investigações (**Art. 67, § 3º**) e para propostas de acordo de leniência (**Art. 86, § 9º**). Quando uma peça obrigatória não aparece nos autos públicos, o consolidado deve manter o estado distinto de *acesso restrito / lacuna de coleta*, sem imputar falha ao modelo nem presumir inexistência do ato.

### 5.8 Métricas por leitura, ordem e medição

**A lacuna de hoje.** O runner já grava, por resposta, `usage` (4 contagens de tokens), `cost_usd`, `model` e `effort` no `answers.jsonl`, e os totais no `.runner.json`. O `import-answers` leva para `case_ai_proposals` só `model_id`, `effort` e `prompt_version`. **Tokens, custo e tempo não chegam ao SQL**: nem à `execucao` do consolidado, nem ao painel. Também se perdem no `parse_cli_output` campos que o CLI devolve (medido em 16/12/2026):

| Campo do CLI | O que diz | Hoje |
|---|---|---|
| `modelUsage.<modelo>.canonicalModel` | o modelo **usado**, que pode diferir do pedido | perdido |
| `usage.input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens` | tokens | só no JSONL |
| `usage.cache_creation.ephemeral_5m_input_tokens` / `ephemeral_1h_input_tokens` | validade do cache gravado (preços diferentes, 5.2) | perdido |
| `usage.output_tokens_details.thinking_tokens` | raciocínio, dentro da saída | perdido |
| `total_cost_usd`, `modelUsage.<modelo>.costBasis` | custo equivalente e a base do preço (`list`) | só no JSONL |
| `duration_ms`, `duration_api_ms`, `ttft_ms` | tempo total, da API e até o primeiro token | perdido |
| `num_turns`, `stop_reason`, `terminal_reason`, `session_id` | forma da chamada e identificador | perdido |

**Onde as métricas entram**, na ordem do fluxo:

1. `model_call.py`: `parse_cli_output` devolve os campos da tabela acima e a saída crua (`cli.json`, 3.2).
2. `run.py`: grava `var/leituras/<sha256>/<versão>/` (3.2); o `.runner.json` continua como resumo da rodada.
3. Banco de processamento: tabela durável `leitura`, uma linha por chamada (ou por pedaço): a chave da 3.2, `modelo_pedido`, `modelo_usado`, os tokens da tabela acima, `tokens_texto_documento`, `pedacos`, `custo_usd`, `base_custo`, as durações, `turnos`, `esquema_ok`, `trechos_validos`, `trechos_pedidos`, `invariantes_violados`, `git_commit`, `executado_em`.
4. Consolidado: `leitura` entra derivada, como as demais. `execucao` ganha `schema_version` e `modelo_usado`. As tabelas da 3.3 apontam para `id_leitura`. Views:
   - `uso_por_documento`, `uso_por_processo` e `uso_por_familia` (art. 48): tokens, US$ e tempo;
   - `uso_por_execucao` (modelo × prompt × esquema × esforço): a comparação do piloto é um `GROUP BY` aqui;
   - `rendimento_por_campo`: afirmações propostas, válidas, rejeitadas por invariante, escalonadas e corrigidas por pessoa;
   - `invariante_desempenho` (5.7.3).
5. Painel: `tela_custo_ia` materializada no build, como as demais `tela_*`.

**Métricas derivadas**, cada uma com a pergunta que responde:

| Métrica | Fórmula | Pergunta |
|---|---|---|
| Acerto do cache | `cache_lido / (entrada + cache_criado + cache_lido)` | o prefixo estável funciona? (5.2) |
| Fração fixa | `tokens do prefixo / tokens de entrada` | o texto fixo ainda domina? |
| US$ e tokens por documento, por processo, por família | soma em `uso_por_*` | quanto custa a base de 100 ou 1.000 processos? |
| **US$ por afirmação válida** | `custo / afirmações que passam na conferência` | o barato rende? Com 65% de rendimento hoje, US$ por chamada engana |
| Rendimento | válidas, sem resposta, rejeitadas por esquema, por trecho e por invariante | onde o modelo falha |
| Escalonamento | `leituras escaladas / leituras` | quanto do custo vai para o modelo maior (5.5) |
| Teste-reteste | concordância entre duas leituras da mesma chave | o resultado é estável? (5.5) |
| Raciocínio | `thinking_tokens / saida` | o custo de cada braço da 5.4 |
| Acerto | precisão, revocação e F1 por campo contra o gabarito | trava as outras (5.9) |

**Ordem:**
1. Instrumentar, como acima, antes de qualquer otimização: sem `leitura` não há "antes".
2. Ganhos fáceis: triagem por tipo, prompt enxuto em cache, dicionários fora do prompt, trechos numerados, separação do esquema por família do art. 48 e poda por competência legal do órgão (seção 5.7.1) com conferência determinística em SQL (seção 5.7.3).
3. Piloto nos 6 processos, com cada alavanca ligada e desligada (incluindo a poda por espécie/órgão e a leitura em duas etapas da seção 5.7.2); métrica: tokens e US$ por documento e por processo, taxa de rejeição pelos invariantes da Lei nº 12.529/2011, mais o acerto contra o gabarito (5.9). Corte de custo que derruba o acerto não vale. Inclui os três braços da justificativa (5.4) e o tamanho do pedaço (3.1).
4. Escalonamento de modelo, priorização da coleta por prazos legais (seção 5.7.4) e Batch API por último.

Não há número de "antes e depois" sem o piloto: o tamanho do texto enviado depende da limpeza e da seleção de páginas, que não foram medidas. Objeções sobre o alcance de qualquer poda legal desta seção devem ser registradas em [O que falta verificar](case-timeline-builder/pending.md), e decisões que alterem o esquema ou a precedência em [Decisões](case-timeline-builder/decisions.md).

### 5.9 Gabarito e avaliação

O gabarito é o que permite dizer "mais preciso", e não só "mais conferível" (seção 1). Ele precisa de quatro coisas para isso:

- **Dois anotadores por documento**, com a concordância medida (κ de Cohen; α de Krippendorff quando houver mais de dois ou valores ausentes). Um campo em que as pessoas não concordam entre si não tem gabarito, e o acerto do modelo nele não se interpreta. A divergência é resolvida por um terceiro e registrada.
- **Acerto por campo**: precisão, revocação e F1, com intervalo por bootstrap, e nunca uma média única. Erro em `decisao_resultado` não vale o mesmo que erro em `descricao`.
- **Amostra estratificada e aleatória**: AC e PA, rito sumário e ordinário, com e sem Tribunal. A amostra de hoje não tem cartel nem conversão de rito real (seção 1). Sortear dentro dos estratos é condição da correção abaixo.
- **Tamanho honesto**: com ~20 processos, o intervalo de um F1 por campo é largo, e diferenças de poucos pontos entre alavancas do piloto não se distinguem (Card et al., 2020). O relatório do piloto mostra o intervalo, e uma alavanca só é adotada quando o intervalo exclui a perda de acerto. Senão, aumenta-se o gabarito.

**Uso econômico.** Quando uma variável lida pelo modelo entra numa estimativa (duração por rito, taxa de restrição por setor), o erro do modelo enviesa a estimativa mesmo com acerto alto, e o intervalo calculado só com os rótulos do modelo fica estreito demais. Com uma amostra sorteada que tenha rótulo humano, a *prediction-powered inference* (Angelopoulos et al., 2023) e a *design-based supervised learning* (Egami et al., 2023) corrigem o viés e dão intervalos válidos. O gabarito deixa de ser só validação e passa a fazer parte do desenho de cada análise. Isso vai para o [guia de redação do economista](guia_redacao_economista.md).

**Domínio jurídico.** Os modelos erram mais em tarefas jurídicas do que nos testes gerais (Guha et al., 2023), inclusive em ferramentas comerciais anunciadas como "sem alucinação" (Magesh et al., 2024). Isso sustenta duas regras do plano: trecho literal conferido em código (3.1) e nenhum campo aceito sem `id_leitura`.

## 6. Decisões em aberto

- Se o builder fica só como conferência ou sai de vez (recomendado: só conferência). Em 16/12/2026 ele continua a alimentar o painel, e `conferencia_regra_leitura` já o compara com a leitura.
- Se o acervo da pesquisa_cade é importado antes ou depois do motor novo (recomendado: antes, para o painel ter dados reais).
- Que modelo em cada etapa, depois do piloto.
- A tarifa do gpt-6-luna e do gpt-6.1-terra, para fechar a comparação em dólares.
- Se a `leitura` substitui o `answers.jsonl` do runner ou convive com ele durante a transição (recomendado: convive até o piloto). Em 16/12/2026 convivem como fluxos separados: a leitura por documento fica só na sua pasta, e o `answers.jsonl` segue com as perguntas por variável.
- Quem são os dois anotadores do gabarito e quantos processos cabem no tempo deles (5.9).
- Se o `motivo` fica no esquema depois do piloto (5.4).

## 7. O que foi construído (16/12/2026)

O detalhe de uso está em [leitura por documento](leitura_por_documento.md). Nenhum documento baixado foi lido: tudo foi testado com dados sintéticos e um CLI falso.

| Seção do plano | Situação | Onde |
|---|---|---|
| 3.1 Leitura por documento (esquema, trechos numerados, pedaços, `motivo`, contexto mínimo) | feito | `case_timeline_ai_filler/leitura/` (`esquema.py`, `pacote.py`, `prompt.py`) |
| 3.2 Versionamento (pasta por leitura, chave, `[leitura]`, só o novo é chamado) | feito, com `pacote.json` a mais e o `pack_id` no nome da pasta | `case_timeline_ai_runner/reading_files.py`, `run_toolkit/reading_settings.py` |
| 3.3 Consolidação em SQL (tabelas longas, `regra_agregacao.csv`, views) | feito | `case_consolidation/reading_schema.py`, `reading_views.py`, `load_readings.py` |
| 3.4 Tabelas da ficha do processo | feito; `representacao` e `ficha_vinculo` com uma linha por entidade (escritório é linha, nunca coluna) | `load_ficha_processo.py` |
| 3.5 Correção humana, dicionários no SQL, regras do builder como conferência | feito (`dict/correcoes.csv`, casamento por chave, `conferencia_regra_leitura`); síntese e `resumo_busca` pendentes | `load_readings.py`, `reading_views.py` |
| 3.6 `ficha.md` | feito | `case-consolidation fichas` |
| 3.7 Importar o acervo da pesquisa_cade | pendente (`metodo = 'importado'` já aceito) | |
| 3.8 Ordem: passos 1 e 3 | feitos; passo 2 (rodar) e passo 4 (`painel_*` nas views novas) esperam o piloto; passo 5 pendente | |
| 5.1 Triagem por tipo, esquema por nível, ler cada arquivo uma vez, só o novo | feito | `leitura/nivel_por_tipo.csv`, `reading_files.already_read` |
| 5.2 Prompt enxuto com prefixo estável, listas no `--json-schema`, dicionários fora do prompt, cache de 1 h medido à parte | feito; o ganho só se mede no piloto | `leitura/prompt.py`, `cli_metrics.py` |
| 5.3 Limpeza do texto e recorte do DOU | feito; vários documentos curtos por chamada, pendente | `leitura/limpeza.py` |
| 5.4 Trechos numerados, `motivo` opcional, listas vazias omitidas | feito; os três braços esperam o piloto | `[leitura] justificativa` |
| 5.5 Cascata de modelos, teste-reteste e Batch API | pendente (depende do piloto) | |
| 5.6 Chave sem o que não muda o resultado | feito | `leitura/pacote.py` |
| 5.7.1 Poda por família do art. 48 e por órgão | feito | `leitura/vocabulario.py` |
| 5.7.2 Leitura em duas etapas (âncoras, via rápida do AC, art. 66, § 6º, DOU) | feito | `leitura/escopo.py`, `--etapa` |
| 5.7.3 Invariantes legais em SQL e `invariante_desempenho` | feito; sem gabarito, os erros confirmados ficam nulos | `invariantes.csv`, `reading_views.py` |
| 5.7.4 Coleta priorizada pelos prazos legais | pendente | |
| 5.8 Métricas por leitura até o SQL e a tela | feito (`case_ai_readings`, `leitura`, `uso_por_*`, `rendimento_por_campo`, `tela_custo_ia`) | |
| 5.9 Gabarito e avaliação | pendente | |

## 8. Referências

- Angelopoulos, A. N.; Bates, S.; Fannjiang, C.; Jordan, M. I.; Zrnic, T. Prediction-powered inference. *Science*, 382(6671), 2023.
- Card, D.; Henderson, P.; Khandelwal, U.; Jia, R.; Mahowald, K.; Jurafsky, D. With little power comes great responsibility. *EMNLP*, 2020.
- Chen, L.; Zaharia, M.; Zou, J. FrugalGPT: how to use large language models while reducing cost and improving performance. arXiv:2305.05176, 2023.
- Cohen, J. A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 1960.
- Egami, N.; Hinck, M.; Stewart, B. M.; Wei, H. Using imperfect surrogates for downstream inference: design-based supervised learning for social science applications of large language models. *NeurIPS*, 2023.
- Guha, N. et al. LegalBench: a collaboratively built benchmark for measuring legal reasoning in large language models. *NeurIPS (Datasets and Benchmarks)*, 2023.
- Krippendorff, K. *Content Analysis: An Introduction to Its Methodology*. Sage (4. ed., 2018).
- Liu, N. F.; Lin, K.; Hewitt, J.; Paranjape, A.; Bevilacqua, M.; Petroni, F.; Liang, P. Lost in the middle: how language models use long contexts. *TACL*, 12, 2024.
- Magesh, V.; Surani, F.; Dahl, M.; Suzgun, M.; Manning, C. D.; Ho, D. E. Hallucination-free? Assessing the reliability of leading AI legal research tools. arXiv:2405.20362, 2024.
- Ratner, A.; Bach, S. H.; Ehrenberg, H.; Fries, J.; Wu, S.; Ré, C. Snorkel: rapid training data creation with weak supervision. *PVLDB*, 11(3), 2017.
- Tam, Z. R. et al. Let me speak freely? A study on the impact of format restrictions on performance of large language models. arXiv:2408.02442, 2024.
- Wang, X. et al. Self-consistency improves chain of thought reasoning in language models. *ICLR*, 2023.
- Wei, J. et al. Chain-of-thought prompting elicits reasoning in large language models. *NeurIPS*, 2022.
