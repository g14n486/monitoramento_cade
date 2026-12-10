[Documentação](README.md) › Coleta › A Pesquisa Pública do SEI

# A Pesquisa Pública do SEI/CADE na prática

Observações feitas em 09/12/2026 contra `https://sei.cade.gov.br`, com o intervalo de 3 s do `config.toml`. Verificado ao vivo com o próprio `sei-collector`: janela com 22 processos em 3 páginas (22 descobertos, 22 páginas de caso lidas, 0 erros) e 7 janelas diárias. Os trechos de HTML usados nos testes estão em `packages/sei-collector/tests/fixtures/sei/` (anonimizados).

## Pesquisa

- A página `md_pesq_processo_pesquisar.php?acao_externa=protocolo_pesquisar…` traz o formulário; a busca é um `POST` para a mesma URL.
- **O servidor só filtra pelo campo oculto `partialfields`**, que o JavaScript do portal (`solr/js/sistema.js`, função `partialFields()`) monta a partir dos campos visíveis. Sem ele, qualquer tipo/período/número é ignorado e a resposta lista todos os protocolos (925.662 em dez/2026). Formato (ordem fixa):

  ```text
  prot_pesq:*<dígitos do nº>* AND id_tipo_proc:<código> AND sta_prot:P AND dta_ger:[AAAA-MM-DDT00:00:00Z TO AAAA-MM-DDT00:00:00Z]
  ```

  `sei_collector/search_query.py` reproduz isso; os campos visíveis (`selTipoProcedimentoPesquisa`, `txtDataInicio`, `txtDataFim`, `txtProtocoloPesquisa`) também são preenchidos. Verificado: tipo Sumário + 26/11–08/12/2026 → 22 processos; número exato → "1 resultado".
- Contador `Exibindo a - b de N` (ou `N resultado(s)`). Nenhum resultado: `div.sem-resultado`. O parser exige que o contador bata com as linhas lidas e que o total não mude durante a paginação.
- **Paginação é um POST do formulário inteiro.** Os links "Próxima"/números são `javascript:pagina.ir('…&inicio=<offset>…')`; `pagina.ir` (`sistema.js`) grava a URL em `form.action`, roda `onSubmitForm()` (que recalcula `partialfields` e incrementa `click`) e envia o formulário. O HTML devolvido não repete o filtro (`partialfields` vem vazio), então o coletor **reenvia o mesmo POST para a URL da próxima página**. Isso também torna os checkpoints independentes de sessão: retomar uma janela só exige a URL guardada.
- Cada resultado ocupa três linhas: título (`tr.pesquisaTituloRegistro`: tipo, "n°", número com link do processo, documento que casou), trecho (`resSnippet`) e metadados (`pesquisaMetatag`: unidade — o `alt` do `a.ancoraSigla` é o nome por extenso — e `Inclusão: DD/MM/AAAA`). **A linha de metadados não é a seguinte ao título**; o parser percorre até o próximo título.
- O formulário tem um contador `click`; o JavaScript do portal o incrementa a cada envio (inclusive de páginas) e, depois de 5, exige marcar o reCAPTCHA no navegador. O coletor envia `click` incrementado a cada POST da execução (como o navegador faria) e **não** o zera para escapar do limite. Verificado ao vivo: 15 janelas seguidas (vazias) e 7 janelas com resultados (`click` até 7) foram atendidas sem token. O que acontece com centenas de envios não foi observado, e **não há amostra de como seria a página de desafio** nos resultados: se o portal passar a exigir reCAPTCHA, a janela falha no parser (HTML salvo em `failed_pages/`) em vez de pausar a execução. Para reduzir envios, aumente `collection.window_days` (cada janela e cada página custam um envio).

## Página do caso (`md_pesq_processo_exibir.php?<token>`)

- Os links carregam um token opaco que pode expirar: 404/410 ou página de outro processo disparam uma nova busca por número para obter o link atual.
- `table#tblCabecalho`: Processo, Tipo, Data de Registro, Interessados (separados por `<br>`). O id SEI do processo aparece em `idProcedimento=<n>` no botão "Incluir no PUSH".
- `table#tblDocumentos`, legenda "Lista de Protocolos (N registros)": colunas checkbox, nº SEI (link `window.open('md_pesq_documento_consulta_externa.php?<token>')`), tipo, data do documento, data de registro, unidade (`alt` = nome), ações. Linhas cujo nº tem formato de processo são processos relacionados. O parser confere N com as linhas lidas.
- `table#tblHistorico`, legenda "Lista de Andamentos (N registros)": data/hora, unidade, descrição; cada linha é precedida por um comentário `<!-- 23867851 -->` com o **id do andamento**, usado como chave natural. Ordem do portal: mais recente primeiro.
- Todas as páginas do caso embutem um campo `txtcaptcha` (diálogo "Gerar PDF"). Por isso `http_client` só considera a página um desafio quando há marcação de captcha **e** nenhum conteúdo esperado (formulário, contador, tabelas do caso).
- Codificação: `Content-Type: text/html; charset=iso-8859-1`. O charset declarado é usado na decodificação.

## Documentos

`md_pesq_documento_consulta_externa.php?<token>` devolveu `application/pdf;` (com `;` final) e `Content-Disposition: inline; filename=…`. O coletor valida o conteúdo (`%PDF-`, ZIP ou HTML) antes de gravar e nunca grava HTML de erro com nome de PDF.

## Frases dos andamentos usadas pelas regras (`movement_analyzer.py`)

| Regra | Frase | Situação |
|---|---|---|
| acesso externo concedido | `Disponibilizado acesso externo para <nome> (<e-mail>) até …` | **verificada** |
| documento registrado / assinado / publicado | `Registro de documento externo público\|restrito <n> (<tipo>)`, `Assinado Documento <n> …`, `Publicação do documento <n> …` | **verificada** |
| apartado restrito | `Gerado apartado de acesso restrito … sob o nº <processo>` | **verificada** |
| documento movido | `Documento <n> (<tipo>) movido para o processo <processo>` | **verificada** |
| movimentação entre unidades | `Processo remetido/recebido…`, `Conclusão do processo na unidade`, `Reabertura do processo na unidade` | **verificada** (rotina; não indicam encerramento) |
| documento cancelado | `Cancelado documento <n>` | **sem amostra** — segue a proposta |
| acesso externo cancelado | `Cancelada disponibilização … para <nome> (<e-mail>)` | **sem amostra** — segue a proposta |
| processo arquivado | `processo arquivado`, `arquivamento do processo`, `concluído e arquivado` | **sem amostra** — heurística; `case_status` só vira `archived` por essas frases |

Quando surgirem processos com cancelamentos ou arquivamentos, conferir as frases reais e ajustar as expressões (e acrescentar o caso aos testes).

## Limitações conhecidas

- Documentos restritos não aparecem com link; são marcados `restricted` quando a linha traz "restrit" no texto/`title`/`alt`. A forma exata de uma peça restrita *listada* ainda não foi observada (no processo de teste elas foram movidas para o apartado).
- Todo HTTP 403 suspende a fonte. Se links individuais de peças passarem a devolver 403 por expiração, convém tratá-los como falha da peça, não da fonte.
- Datas dos andamentos são horário local do portal, sem fuso (`AAAA-MM-DDTHH:MM:SS`).
