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
- O formulário tem um contador `click`; o JavaScript do portal o incrementa a cada envio (inclusive de páginas) e, depois de 5, exige marcar o reCAPTCHA no navegador. O coletor envia `click` incrementado a cada POST da execução (como o navegador faria) e **não** o zera para escapar do limite. Verificado ao vivo: 15 janelas seguidas (vazias) e 7 janelas com resultados (`click` até 7) foram atendidas sem token. O que acontece com centenas de envios não foi observado, e **não há amostra de como seria a página de desafio** nos resultados: se o portal passar a exigir reCAPTCHA, a janela falha no parser (HTML salvo em `failed_pages/`) em vez de pausar a execução. Para reduzir envios, aumente `collection.window_days` (cada janela e cada página custam um envio). O desafio de fato observado veio pelo volume de peças, não pela pesquisa: veja [Volume e bloqueio](#volume-e-bloqueio).

## Página do caso (`md_pesq_processo_exibir.php?<token>`)

- Os links carregam um token opaco que pode expirar: 404/410 ou página de outro processo disparam uma nova busca por número para obter o link atual.
- `table#tblCabecalho`: Processo, Tipo, Data de Registro, Interessados (separados por `<br>`). O id SEI do processo aparece em `idProcedimento=<n>` no botão "Incluir no PUSH".
- `table#tblDocumentos`, legenda "Lista de Protocolos (N registros)": colunas checkbox, nº SEI (link `window.open('md_pesq_documento_consulta_externa.php?<token>')`), tipo, data do documento, data de registro, unidade (`alt` = nome), ações. Linhas cujo nº tem formato de processo são processos relacionados. O parser confere N com as linhas lidas.
- `table#tblHistorico`, legenda "Lista de Andamentos (N registros)": data/hora, unidade, descrição; cada linha é precedida por um comentário `<!-- 23867851 -->` com o **id do andamento**, usado como chave natural. Ordem do portal: mais recente primeiro.
- Todas as páginas do caso embutem um campo `txtcaptcha` (diálogo "Gerar PDF"). Por isso `http_client` só considera a página um desafio quando há marcação de captcha **e** nenhum conteúdo esperado (formulário, contador, tabelas do caso).
- Codificação: `Content-Type: text/html; charset=iso-8859-1`. O charset declarado é usado na decodificação.

## Documentos

`md_pesq_documento_consulta_externa.php?<token>` devolveu `application/pdf;` (com `;` final) e `Content-Disposition: inline; filename=…`. O coletor valida o conteúdo (`%PDF-`, ZIP ou HTML) antes de gravar e nunca grava HTML de erro com nome de PDF.

## Volume e bloqueio

**O único desafio observado veio pelo volume de downloads de peças, não pela pesquisa.** Em 09/12/2026, cinco execuções de `collect` rodaram seguidas, das 19:39 às 20:51, num ritmo de cerca de 1 requisição a cada 3–4 s. Juntas baixaram cerca de 960 peças (2,3 GB). O SEI respondeu ao GET da peça seguinte (`md_pesq_documento_consulta_externa.php`) com uma página de desafio, e a fonte foi suspensa. Mais cedo, a coleta das 17:15 tinha baixado 235 peças em 12 min e parado por duas horas, sem desafio.

- **O limite parece valer por IP e somar várias execuções.** A última execução começou com cookies novos e foi barrada depois de só 29 peças. Trocar de sessão, portanto, não zera o contador do portal.
- **Os outros erros daquela noite não foram novos desafios.** As execuções seguintes pararam antes de enviar qualquer requisição, porque a suspensão fica gravada em `source_controls`.
- **O descanso de 30 min não bastou.** Em 10/12/2026, três execuções seguidas (14:51–15:03) fizeram 198 requisições (~138 MiB). A sessão descansou 30 min e voltou a coletar, e o portal bloqueou depois de só mais 60 requisições (13 MiB em 4 min). No total foram ~260 peças em ~50 min. O portal lembra o volume por mais tempo do que esse descanso. Por isso o orçamento caiu para 100 requisições ou 100 MiB, o descanso subiu para 90 min e o intervalo mínimo para 5 s.
- **A página de bloqueio é do filtro de rede do CADE, não um CAPTCHA.** O título é "Acesso Bloqueado - Cade" e o texto diz que o conteúdo está "em desacordo com as políticas institucionais de controle de acesso à Internet do Cade". Ela traz um **ID da Transação** para o suporte (suporte@cade.gov.br). Não há nada a resolver no cliente. Um trecho dela está em `packages/sei-collector/tests/fixtures/sei/block_page.html`. A mensagem de suspensão repete o ID e o e-mail. Toda página de desafio é gravada em `var/cache/sei/challenges/`, e a mensagem também diz quanto a sessão já tinha enviado ("após N requisições e X MiB em Y min desde o último descanso").

O que a coleta faz por causa disso:

| Medida | Onde | Efeito |
|---|---|---|
| Sessão com orçamento | `sources.sei.session_max_requests`, `session_max_mib` e `session_rest_minutes` em `config.toml`; `portal/traffic.py` | Ao gastar o orçamento, o cliente descansa pelo tempo configurado e depois continua sozinho. O estado fica em `var/cache/sei/traffic_session.json`, então execuções seguidas continuam a mesma sessão. Uma pausa do mesmo tamanho entre execuções também conta como descanso. Os valores atuais (100 requisições, 100 MiB, 90 min, 5 s entre requisições) vêm do bloqueio de 10/12/2026 e devem ser ajustados com os números do resumo. |
| Tipos de peça fora do download (desligado) | `collection.skip_document_types` em `config.toml`; `collection/document_scope.py` | **Desde 10/12/2026 a lista está vazia: coleta tudo.** Antes, tipos como E-mail, Ofício e Comprovante não eram baixados (819 das 1.570 peças), e a linha do tempo esperava por alguns deles (274 linhas de Ofício, Questionário e DOU). A amostra se limita na leitura dirigida a um tipo de informação, não na coleta. O mecanismo continua disponível se o orçamento do portal apertar. `tests/test_document_scope_against_reading.py` garante que nenhum desses tipos é lido pela linha do tempo. `collect --all-documents` baixa também esses. Um processo cujas únicas peças faltantes estão fora do escopo não entra em `--pending`. |
| Tráfego no resumo | linha `Tráfego` do resumo e chave `traffic` do JSON | Requisições por tipo (`formulario`, `pesquisa`, `ficha`, `peca`), MiB recebidos e descansos da execução. |
| Uma coleta por vez | trava `var/data/.cade.lock` | Uma segunda execução simultânea é recusada. Assim o intervalo mínimo vale para tudo o que sai da máquina. |

**O que a coleta não faz, de propósito:**
- zerar o `click` ou os cookies para escapar do limite;
- trocar de User-Agent ou de IP, ou usar proxies;
- resolver CAPTCHA.

Seria contornar uma proteção que o portal pôs de propósito. Pelos dados acima, também não reduziria o bloqueio.

**Depois de um desafio:**
1. Abra o portal num navegador, a partir da mesma rede. Se a pesquisa funcionar sem CAPTCHA, rode `sei-collector resume-source`.
2. Repita o comando: a execução continua do ponto onde parou.
3. Se o desafio voltar logo, reduza `session_max_requests` e `session_max_mib` em `config.toml`, ou aumente o descanso.
4. Para mais volume, o caminho é o próprio CADE: escreva a suporte@cade.gov.br com o ID da transação, a data e a hora e a finalidade da coleta, e peça um ritmo aceitável ou uma liberação. Para um acervo grande, também dá para pedir as peças pela LAI (Fala.BR).

Outros métodos de coleta não resolvem o bloqueio. Um navegador ou uma listagem salva à mão saem do mesmo IP e pedem as mesmas peças. O raspador histórico passava porque cada rodada pedia pouco.

## Quando buscar de novo uma janela de busca

A descoberta divide o período pedido em janelas (tipo de processo × período de autuação, `collection.window_days`). Antes de 10/12/2026, a marca de "janela concluída" valia só dentro de uma execução, e cada execução nova buscava todas as janelas de novo.

Agora, uma janela concluída **30 dias ou mais depois do seu fim** (`collection.search_window_settled_days`) está assentada: as execuções seguintes reaproveitam os processos que ela achou, sem pedir nada ao portal. O motivo: um processo autuado no período já apareceria naquela busca, e o que muda depois (andamentos, peças) chega pela página do processo, não pela busca. Uma janela recente continua sendo buscada a cada execução. `discover --revisit` e `collect --revisit` buscam de novo. Os testes rodam com um portal falso, sem rede.

## Quando consultar de novo a página de um processo

A página guardada é reaproveitada por `collection.case_page_refresh_days` dias, hoje **30**. `collect --revisit` consulta sempre. As peças já baixadas nunca são baixadas de novo; só a página do processo é consultada.

**Os dados que embasam o valor** (10/12/2026, 10 processos, só leitura da base):
- Nos 1.006 intervalos entre dias com andamento, o próximo andamento veio:
  - em até 1 dia em 39% dos casos;
  - em até 7 dias em 78%;
  - em até 30 dias em 95%;
  - depois de mais de 180 dias em 18 casos (o maior: 2.031 dias).
- Processos que voltaram a andar depois de parados: 50 vezes depois de mais de 30 dias, 7 vezes depois de mais de 1 ano.
- **Encerrado não quer dizer parado:**
  - o AC 08700.000726/2021-08 transitou em julgado em 22/03/2022 e teve andamento em 27/10/2026;
  - o PA 08700.009531/2022-04 foi encerrado em 30/06/2025 e teve andamento em 29/10/2026.

  Por isso nenhum processo deixa de ser consultado.

**O custo:** cada consulta é 1 requisição do orçamento da sessão (100 requisições ou 100 MiB, depois 90 min de descanso), dividido com o download de peças. Isso dá ~1.500 requisições por dia no máximo. Com 1.000 processos:
- consultar todos a cada 24 h gastaria ~1.000 por dia, dois terços do orçamento;
- a cada 30 dias, ~33 por dia.

**O que se perde com 30 dias:** um andamento novo é percebido em até 30 dias.

**Alternativa estudada e não adotada (ainda): intervalo pela atividade.** Faixas pelo tempo desde o último andamento:

| Último andamento | Intervalo |
|---|---|
| menos de 30 dias | 24 h |
| menos de 1 ano | 7 dias |
| mais de 1 ano | 30 dias |

Daria ~260 consultas por dia para 1.000 processos (estimativa com 20% ativos, 30% parados há menos de um ano e 50% há mais), com atraso de 1 dia nos ativos.

**Ainda não verificado:** se a busca da janela atual traz os processos que receberam peças novas. Se trouxer, ela serve de aviso de mudança, e o intervalo vira só uma rede de segurança. Verificar isso pede uma consulta real ao portal.

## Frases dos andamentos usadas pelas regras (`movement_analyzer.py`)

| Regra | Frase | Situação |
|---|---|---|
| acesso externo concedido | `Disponibilizado acesso externo para <nome> (<e-mail>) até …` | **verificada** |
| documento registrado / assinado / publicado | `Registro de documento externo público\|restrito <n> (<tipo>)`, `Assinado Documento <n> …`, `Publicação do documento <n> …` | **verificada** |
| apartado restrito | `Gerado apartado de acesso restrito … sob o nº <processo>` | **verificada** |
| documento movido | `Documento <n> (<tipo>) movido para o processo <processo>` | **verificada** |
| processo anexado / desanexado | `Processo <processo> anexado` e `Processo <processo> desanexado. <motivo>`, no processo que **recebe** (vale o último do par; vários no mesmo minuto) | **verificada** (IA 2020-47, PA 2022-04). A frase do lado do processo anexado não tem amostra. A página do recebedor lista o anexado como linha de processo na lista de protocolos (`linked`) |
| movimentação entre unidades | `Processo remetido/recebido…`, `Conclusão do processo na unidade`, `Reabertura do processo na unidade` | **verificada** (rotina; não indicam encerramento) |
| documento cancelado | `Cancelado documento <n>` | **sem amostra** — segue a proposta |
| acesso externo cancelado | `Cancelada disponibilização … para <nome> (<e-mail>)` | **sem amostra** — segue a proposta |
| processo arquivado | `processo arquivado`, `arquivamento do processo`, `concluído e arquivado` | **sem amostra** — heurística; `case_status` só vira `archived` por essas frases |

Quando surgirem processos com cancelamentos ou arquivamentos, conferir as frases reais e ajustar as expressões (e acrescentar o caso aos testes).

## Limitações conhecidas

- Documentos restritos não aparecem com link; são marcados `restricted` quando a linha traz "restrit" no texto/`title`/`alt`. A forma exata de uma peça restrita *listada* ainda não foi observada (no processo de teste elas foram movidas para o apartado).
- Todo HTTP 403 suspende a fonte. Se links individuais de peças passarem a devolver 403 por expiração, convém tratá-los como falha da peça, não da fonte.
- Datas dos andamentos são horário local do portal, sem fuso (`AAAA-MM-DDTHH:MM:SS`).
