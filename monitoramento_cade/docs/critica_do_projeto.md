[Documentação](README.md) › Crítica do projeto

# Crítica do projeto, por camada

> **Registro de 10/12/2026, superado em parte.** O painel deixou de ser uma maquete: lê a base consolidada pelas tabelas `tela_*` (15/12/2026). O build é incremental, e o texto das peças e os dicionários viraram as bibliotecas `cade-text` e `cade-dictionaries` (16/12/2026). O estado atual está na [arquitetura](architecture.md) e nos [estágios da base](estagios_da_base.md).

Estado em 10/12/2026, medido na base real (6 processos: 3 atos de concentração, um PP, um IA, um PA; 1.571 documentos). Cada número abaixo foi consultado na base ou no código, não estimado. O que não pude verificar está dito como tal.

## 1. As perguntas feitas

| Pergunta | Hoje | O que falta |
|---|---|---|
| Um caso virou ordinário, sempre foi ou continuou sumário? | **Em parte.** Sabemos o rito em cada data em que um documento o afirma (`ficha_documento.rito` + `document_date`). Nos 3 ACs: 2019 pediu e teve sumário; 2026 pediu e teve ordinário; 2021 teve ordinário em 4 documentos, **sem pedido registrado** | Nenhuma conversão real foi coletada: a regra `rito_conversao.explicita` é hipótese testada só com amostra sintética. Não há view de histórico por caso. O evento `tipo_cadastral_na_coleta` é datado no dia da coleta (09/12/2026) e **não** é história; não pode aparecer numa linha do tempo |
| Entendemos o tipo de caso? | **Só o rótulo.** Classe (AC, PP, IA, PA), rito (do tipo cadastral) e, em 3 de 3 ACs, a natureza da operação (aquisição de controle, contrato associativo) | A natureza da operação está no resumo mas **não foi levada ao consolidado**. Não há horizontal/vertical/conglomerado, valor, resultado da decisão (293 linhas `resultado` a preencher; desde 14/12, o desfecho é lido do dispositivo, ver seção 6) nem a conduta de PP/IA/PA |
| Processar tabelas, imagens e texto? | **Só texto.** `pdftotext -layout` e HTML sem estrutura | Ver seção 3 |
| Passar o mouse em "FFU contratou a LCA" e ver o documento? | **Quase.** `participacao` tem entidade, relação, parte, documento, página e trecho (LCA × Futebol Forte União: 6 documentos) | O consolidado **não tem a URL** do documento (existe no processamento para 1.570 de 1.571). O painel atual é uma maquete (`GENERATED_CASES`, listas fixas), sem ligação com a base. E a relação provada é "LCA assinou parecer para a FFU", **não** "contratou": não há contrato lido |
| Todos os CNAEs de uma empresa num caso? | **Para 5 empresas em toda a base.** `processo_cnae` liga CNAE a empresa só quando o texto os põe juntos (134 de 555 CNAEs têm dono) | Nomes não canônicos (`Oi S.A`, `TIM S A`); só 28 de 153 partes têm raiz de CNPJ; sem extrator de cartão CNPJ; sem descrição de CNAE (o dicionário só tem seções e divisões) |
| Árvore ou linha do tempo de processos incorporados em outros? | **Não.** | 15 vínculos do portal (9 apartados restritos, 5 documentos movidos, 1 ligado) apontam para processos **não coletados**. Das 354 citações no texto, **0** citam um processo da base. Nenhum tipo de vínculo tem significado verificado ("incorporado" exige ler o despacho). O consolidado nem tem tabela de relação entre processos |
| Filtrar processos com mesmo setor, empresas, consultorias, escritórios ou advogados? | **Setor e entidades, sim; empresas e advogados, não.** | `processo_cnae` filtra por CNAE exato (sem seção ou divisão), `caso_participacao` por consultoria e escritório. **Não há tabela de partes no consolidado.** Advogados: 346 representações com nome e 326 com OAB existem no processamento, mas `participacao` os descartou |
| Clicar num processo ou documento e ir à página? | **Os dados existem, o consolidado os omite.** | URLs de processo (6 de 6) e documento (1.570 de 1.571) estão em `cases` e `case_protocols`. Não verifiquei se o link do SEI expira ou pede o desafio de acesso que bloqueou a coleta |

## 2. Falhas por camada

### Coleta (`sei-collector`)
- **Amostra de 6 processos.** Três ACs, nenhum cartel, nenhum com conversão de rito. Os 4 casos de referência (PA de cartel, APAC, Consulta, TCC) não foram coletados: o SEI bloqueou por desafio de acesso. Todo perfil além de AC ordinário e sumário é hipótese.
- **374 documentos públicos e não cancelados sem arquivo baixado.** Não investiguei o motivo; é 24% dos documentos.
- **Um instantâneo por processo.** Não se guarda como a página do caso mudou entre coletas, então não dá para saber quando algo apareceu no portal. *(Resolvido em 14/12/2026: cada versão distinta fica em `historico/`; ver seção 6.)*
- Os testes de fronteira citam `dou_collector` e `cade_collector`, pacotes que não existem.

### Construção (`case-timeline-builder`)
- **Leitura de só 20% dos documentos** (307 de 1.571). O resto é descartado por tipo (e-mails 495, certidões 259, ofícios 142, questionários 57…) antes de ser lido. Um ofício ou questionário pode conter informação relevante e nunca é aberto.
- **Regras nascem de poucos casos.** O catálogo de gatilhos ([triggers.md](case-timeline-builder/triggers.md)) tem 146 linhas `observado` e 47 `hipotese`, todas calibradas nos mesmos 6 processos. O teste de casos reais só trava a saída atual; não mede acerto contra um gabarito humano.
- **Dicionário de entidades com 3 linhas** (LCA, Eduardo Pontual, Magalhães e Dias). Toda "participação" só existe para quem já está no CSV. Os outros escritórios e consultorias, e os advogados deles, são invisíveis. Não há descoberta de entidades.
- **Dono do CNAE:** 421 de 555 CNAEs lidos sem dono provado.
- **Resultado da decisão não é lido** (293 linhas `resultado` a preencher): falta justamente o desfecho (aprovado, com restrições, ACC). *(14/12/2026: lido do dispositivo para os formatos vistos; ver seção 6.)*
- **Empresas:** 153 partes, 28 com raiz de CNPJ; o mesmo grupo aparece com grafias diferentes.
- O mecanismo de invalidação (`invalidated_by`) existe mas nunca foi exercido. `logic_hash` não cobre o código (só regras e variáveis).

### Leitura de documentos
Ver seção 3.

### IA (`case-ai-packs` e `case-ai-runner`)
- **313 respostas do Haiku existem e não foram importadas** (`var/ai/todos.answers.jsonl`; a base tem só 5 propostas). Rendimento medido nesse arquivo: jurisprudência 171 de 235, representadas 30 de 31, rito 4 de 26, complexidade 0 de 21. Custo equivalente US$ 0,30. Esse arquivo foi gerado antes do carimbo de modelo e código, então importado agora entraria como `indefinido`.
- **Rito e complexidade quase não rendem** por pergunta de documento (por isso as 19 perguntas já provadas por regra deixaram de ser feitas).
- **Os dossiês de jurisprudência são 92% texto fixo.** O modelo lê a mesma instrução 235 vezes.
- **Não há gabarito.** Sem exemplos rotulados por pessoa, não se mede nem a regra nem o modelo. A conferência garante só que o trecho existe, não que prova a resposta.
- Subjetivo como "mercado relevante adotado pelo CADE" não tem variável: hoje só se sabe em que páginas o tema aparece.

### Consolidação (`case-consolidation`)
- **Refazer tudo apaga a versão anterior.** `consolidado.sqlite3` é reescrito inteiro. Você quer poder validar a metodologia do passado e trocar de modelo, mas hoje só dá para ver o resultado **atual** e o que o produziu; não dá para comparar dois métodos lado a lado.
- **Omissões que bloqueiam o painel:** URLs, partes, advogados, natureza da operação, relação entre processos, setor por seção ou divisão.
- `caso` é montado do processo principal; com vários processos por caso, as regras de agregação (rito, situação) ainda não foram pensadas. A regra de agrupamento é provisória (um processo por caso).
- A `situacao` fica `sem_prova` para os 2 ACs sem evento de encerramento; o AC de 2019 teve a última movimentação na unidade `ARQ`, mas nenhuma regra a lê.

### Painel
- O HTML é uma maquete: casos gerados, listas fixas, sem ligação com a base. Tem uma correção de sintaxe feita por fora, não versionada, que não consegui validar (sem `node`).
- O painel lê o consolidado pelo seu servidor (tabelas `tela_*`, desde 15/12/2026); tempestividade continua lacuna (faltam as suspensões de prazo).

### Transversal
- **Privacidade:** o texto dos documentos já foi enviado à Anthropic nas 313 respostas. Decisão de privacidade e custo registrada só no plano, sem política escrita.
- **Sem gabarito, sem CI.** Os testes de casos reais só rodam com a base local.
- **Nada da sessão está commitado**, e o índice do git está misturado.

## 3. Documentos: tabelas, imagens e texto

Hoje: PDF pela camada de texto (`pdftotext -layout`), HTML por remoção de etiquetas, zip e rar ignorados (24 e 2). Formatos: 605 PDFs, 565 HTML, 374 sem arquivo. Lidos: 191 PDFs e 116 HTML.

O que se perde: tabelas (participação de mercado, HHI, listas de partes) viram texto alinhado por espaços; no HTML viram linhas soltas; imagens e PDF digitalizado ficam sem texto (a base marca `sem_camada_de_texto`, sem OCR); arquivos compactados nunca são abertos.

Como melhorar, em camadas independentes:
1. **Classificar cada página** (texto, tabela, digitalizada, figura) e guardar essa classe com a página.
2. **Tabelas como dado:** extrair células com uma biblioteca de tabelas para PDF e com um parser HTML de verdade (hoje é expressão regular), guardando documento, página, tabela, linha e coluna. É o que viabiliza "participação de mercado de cada empresa".
3. **OCR local** (tesseract em português) só nas páginas digitalizadas, com confiança por página, marcado como `ocr` para que ninguém confunda com texto original.
4. **Figuras e gráficos**: só sob demanda e com autorização, porque exigiria enviar imagem a um modelo.
5. **Abrir zip e rar** como documentos-filhos com referência ao pai.
6. **Guardar a identidade do extrator** (programa, versão, opções) por página. Hoje o texto é cacheado por hash do arquivo sem dizer quem o extraiu, o que impede reprocessar só o que mudou e torna o RAG irreprodutível.
7. **Ler mais tipos** (ofícios, questionários), medindo antes o que escapa.

## 4. O que eu faria primeiro

Ordem pelo ganho sobre as suas perguntas, não pelo esforço:
1. Levar ao consolidado: URLs, partes (com raiz de CNPJ quando houver), advogados (nome e OAB), natureza da operação, seção e divisão do CNAE. Desbloqueia o painel com tooltip e link, os filtros e "todos os CNAEs de uma empresa".
2. Importar as 313 respostas (com a política de privacidade decidida) e criar um **conjunto de gabarito** com poucas dezenas de documentos rotulados por pessoa.
3. Uma view de **histórico do rito por caso** (só eventos de documento, nunca o do tipo cadastral).
4. Tabela `processo_relacao` (origem, destino, tipo, fonte, documento, página) e coleta dos processos ligados, com a sua autorização.
5. Estrutura de tabelas e OCR (seção 3).
6. Guardar execuções lado a lado no consolidado, para comparar métodos.

## 5. Andamento (10/12/2026, depois desta crítica)

Cada item foi feito com teste antes do código e conferido numa cópia da base real. O desenho dos estágios está em [estagios_da_base.md](estagios_da_base.md).

| Ponto | Situação | O que mudou |
|---|---|---|
| Histórico do rito | **Feito** | Views `caso_rito_historico` (cada documento que afirma um rito, com o rito anterior) e `caso_rito_trajetoria`: `mudou` (conversão, ou dois ritos adotados diferentes), `adotado_diferente_do_pedido` (pediu sumário e a primeira decisão já adotou ordinário, sem ato de conversão), `manteve` ou `sem_prova`. A ficha guarda de que rito a conversão partiu (`rito_de`), então um sumário convertido começa `sumario`. O tipo cadastral da coleta não entra. Na base real, os 3 ACs `manteve`; nenhuma conversão foi coletada, e a regra de conversão segue hipótese |
| Tipo de caso | **Em parte** | `natureza_operacao` no caso e no processo. Horizontal ou vertical, valor e resultado continuam sem regra |
| Tooltip com o documento | **Feito no dado** | `url` em `processo` e `ficha_documento`; a relação sai de um único join (`participacao` × `ficha_documento`) com documento, data, página, trecho e link. Uma página pode ter várias menções (LCA × FFU tem 3 na página 6 do mesmo documento): o tooltip deve agrupar por documento e página. Falta o painel ler o consolidado (passo 3 do plano) |
| CNAEs de uma empresa | **Feito na estrutura; a atribuição é fraca** | Tabela `parte` (papel, `party_key` sem grafia, raiz do CNPJ) e `processo_cnae` com divisão e seção. Mas a conferência mostrou o limite: os 48 vínculos de CNAE com a Oi vêm todos de uma tabela de CNAEs do grupo (páginas 30 e 31 de um documento), ligados por "mesmo parágrafo"; a tabela inclui outras empresas do grupo (Paggo Administradora). Lida como texto, uma tabela não diz a que linha cada CNAE pertence. Só a leitura de tabelas como dado (seção 3) resolve |
| Relação entre processos | **Feito no dado, sem árvore** | `processo_relacao` guarda os vínculos do portal e as citações do texto, com a palavra da fonte e `related_in_base`. Nenhum é chamado de incorporação. A árvore exige coletar os 15 processos ligados (rede, com a sua autorização) |
| Filtros por empresa, consultoria, escritório, advogado | **Feito** | `parte.party_key`, `caso_participacao` por entidade e por advogado (nome e OAB). Os 192 advogados de procuração sem escritório no dicionário agora entram |
| Clicar e ir à página | **Feito no dado** | Ver tooltip. Não verifiquei se o link abre sem o desafio de acesso |
| Encerramento dos ACs | **Feito para 2019** | Regra de texto nova: certidão de título genérico que certifica o trânsito em julgado. O AC de 2019 fecha em 20/12/2019. O de 2026 segue sem prova, corretamente (tem reuniões até novembro). Certidões passaram a ser lidas (217). Limite: a regra não confere se o número citado na certidão é o do próprio processo; uma certidão de juntada que cite o trânsito de outro processo fecharia o caso errado (não ocorre na base) |
| Papéis errados de partes | **Corrigido** | TIM, Oi e Claro apareciam como `advogado` ("Advogados: pela Claro, …"). Voltaram a `requerente` |
| Outorgantes inválidos nas procurações | **Corrigido** | "Pelo presente instrumento…", nomes de anexo e saudações de e-mail viravam parte. Agora a parte é lida depois da fórmula de abertura, com teste para cada formato real |
| Identidade do extrator | **Feito** | O cache de texto é chaveado pelo extrator (programa, versão, opções), e cada documento e cada ficha dizem qual extrator os leu |
| 313 respostas | **Importadas** (ensaio numa cópia, depois a base real, com cópia de segurança em `var/backups/cade_antes_v13_ai_v4_20261210.sqlite3`) | Entram com o modelo exato e "runner anterior ao registro da versão", sem esforço nem commit inventados. Rendimento: jurisprudência 170 de 235, representadas 30 de 31, rito 4 de 26, complexidade 0 de 21 |
| Comparar modelos e métodos | **Feito** | As propostas agora têm o produtor na chave (versão 4): dois modelos ficam lado a lado, a promoção pede `--model` quando há mais de um e recusa uma segunda confirmação do mesmo pacote. A view de jurisprudência passa a ter uma linha por modelo. Cada build do consolidado guarda a versão anterior em `consolidados_anteriores/` |
| Gargalo do build | **Medido e reduzido** | 9,0 → 7,5 s (normalização de texto). O resto está espalhado |
| Pasta de dicionários errada | **Corrigido** | Antes produzia um build sem participações, em silêncio; agora é erro |
| Testes de fronteira com pacotes inexistentes | **Corrigido** | |
| Zip e rar | **Desenhado, não feito** | Contêm PDFs, planilhas e um áudio, até 96 MB cada. Precisa de tabela de membros, limite de tamanho e leitor de planilha (dependência nova) |
| Tabelas e OCR | **Desenhado; tamanho medido** | Sem `tesseract`: o OCR usa `rapidocr` (extra `ocr`), ver [tarefa_ocr.md](tarefa_ocr.md). Em 14/12/2026: 70 de 3.813 páginas (1,8%) quase sem texto, nenhuma em decisão |
| 369 arquivos do PA sem download | **Bloqueado** | A coleta parou no meio (desafio de acesso do SEI) |
| Gabarito | **Seu** | Precisa de rótulos de pessoa |
| Agrupar processos em casos, setor único por caso, política de privacidade | **Seu** | Decisões pendentes, ver [plano_base_consolidada.md](plano_base_consolidada.md) |
| OAB truncada | **Sinalizado, não corrigido** | Duas OABs saem cortadas ("SP-2", "MG-2"); viraram o alerta `oab_incompleta`. O padrão do número precisa de mais formatos reais |
| Regras em tabela | **Feito** | As 7 regras de texto saíram do Python para `sinais_de_texto.csv` e `amostras_de_sinais.csv`, carregadas com validação (amostra real que não casa ou negativa que casa param o carregamento). A mudança sozinha deu o mesmo `logic_hash` e os mesmos 15 eventos; o hash só mudou no passo seguinte, de perfis |
| Busca adaptada ao tipo de caso | **Feito** | Cada regra diz em que perfis vale (rito e complexidade em AC e em caso de tipo desconhecido, onde nada é descartado; trânsito em julgado em todos), e o que cada perfil lê saiu das constantes para `leitura_por_perfil.csv`, que agora entra no `logic_hash`. Nenhum evento real mudou |
| Conferência pelo contexto | **Feita a automática; a por modelo, pronta e não rodada** | Automática no build (`case_timeline_checks`): os 4 eventos que citam processo citam o próprio (apoia); 18 de 134 CNAEs com dono têm outra empresa no trecho (alerta). Por modelo: 149 pacotes `conferencia` gerados localmente, sem envio |
| Numeração de páginas do PDF | **Corrigido** | Páginas em branco eram descartadas e as seguintes ficavam com o número errado (5 de 191 PDFs). Agora ficam vazias, no lugar. Na base real: 3 observações e 1 participação mudam de página, num só documento; nenhuma resposta do modelo é afetada |
| Participações de andamento acumulando | **Corrigido** | A menção lida num andamento não tem documento nem parte, então o rebuild não a apagava: cada build somava uma cópia (150 linhas para 6 menções). O rebuild agora apaga as participações do caso, e um teste confere que guardar o mesmo caso duas vezes deixa toda tabela igual |
| Programas fora do Python | **Cercado** | Só `git`, `claude` e `pdftotext` (dívida), com motivo no README; `tests/test_external_programs.py` falha se aparecer outro. OCR por `rapidocr` (extra `ocr`), sem `tesseract` |
| Sinalização para agentes de auditoria | **Feito** | `evidencia.conferencia` (nao_conferida, sem_alerta, com_alerta, confirmada, contestada, incerta) com `conferida_por`; `conferencia` guarda cada leitura; `alerta_auditoria` com 10 códigos documentados em `alerta_tipo` (o que conferir em cada um). Na base real (ensaio): 652 alertas |

## 6. Andamento (14/12/2026): os quatro problemas estruturais

Revisão feita contra a base real, e não só contra a documentação. Duas premissas da revisão estavam erradas:
- **"Faltam arquétipos na coleta."** Os 4 processos de referência já estavam na base desde 10/12, coletados em parte, mas nunca tinham sido construídos.
- **"Congelar o Cartão CNPJ."** Não há nenhuma peça com esse título na base, então não havia o que congelar.

| Ponto | Situação | O que mudou |
|---|---|---|
| Sobrescrita da página do caso | **Feito** | Cada versão distinta fica em `var/cache/sei/cases/<processo>/historico/<sha256>.html`, com `capturas.tsv`; as 10 páginas atuais semearam o histórico. Limite: o passado não volta. O SEI não registra troca de tipo nos andamentos (procurado nos 4,7 mil), então uma conversão anterior só se prova pelo texto |
| Arquétipos e sobreajuste | **Construídos fora da amostra** | Os 4 casos foram construídos sem regra nova:<ul><li>O AC sumário saiu certo.</li><li>3 erros reais apareceram: certidão de julgamento sem decisão tratada como julgamento, consulta interna tratada como consulta concorrencial, TCC sem classe. Os 3 foram corrigidos com teste.</li><li>Não há APAC real: o 2019-26 é AC sumário.</li><li>Os processos lidos para escrever regras passaram ao desenvolvimento: o conjunto de teste se esgotou (sobra a consulta interna, sem peça lida).</li></ul> |
| Títulos genéricos e autoria | **Feito: assinaturas** | A unidade que **assina** cada peça agora é lida dos andamentos (esquema 15): `case_timeline_document_signatures`, `v_case_timeline_document_authorship` e, na ficha, `drafting_*` (1ª assinatura) e `approving_*` (última). 265 de 830 assinaturas vêm de unidade diferente da que registrou a peça; 101 peças "da DIAP" são da SG. Unidades que assinam decisões ganharam papel (PRES e CGP: tribunal; SGA*: SG; CGCJ, CGEP, CGMA: procuradoria) |
| Desfecho | **Feito para os formatos vistos** | Lido do dispositivo (regras `resultado.*`):<ul><li>"Decido pela aprovação, sem restrições" e "pela impugnação" (SG);</li><li>campo "Decisão:" da certidão de julgamento (ACC, condenação, TCC homologado, embargos);</li><li>sessão com pedido de vista invalida o "julgado" do título.</li></ul>`ficha_documento.resultado`/`decisor` e a view `caso_resultado` (mérito separado de embargos). Na base: 9 decisões em 6 processos. Falta regra para aprovação com restrições sem ACC, reprovação, arquivamento de PP e IA e decisão monocrática |
| Fonte externa de desfecho (DOU, dados abertos do CADE) | **Decisão sua** | Não construída: é fonte nova e rede. Serviria de gabarito independente para os ACs |
| Gabarito | **Pronto para preencher; o preenchimento é seu** | `tools/gabarito.py modelo` gerou `var/validacao/gabarito.csv`, fora do git porque tem nomes de advogados: 516 fatos (classe, rito, encerramento, desfecho, papel de 219 partes, 257 representações), cada um com o valor do sistema e o documento. A pessoa preenche `valor_correto` e `avaliar` mede certas, erradas, não achadas e falsos positivos. Nada preenchido por modelo conta |
| Unificação de empresas e advogados | **Não feito** | Depende do gabarito para medir. Fontes estruturais já identificadas: Formulário de Notificação, procurações e, agora, a lista de advogados e representados da certidão de julgamento |
| OCR | **Medido, não implementado** | 70 de 3.813 páginas (1,8%), 49 num só anexo de 2016; nenhuma em decisão. Implementar segue [tarefa_ocr.md](tarefa_ocr.md) quando os processos de 2014 a 2016 chegarem completos |
| Completar a coleta dos 4 processos | **Decisão sua** | Faltam 74 + 7 + 28 peças. Isso exige ir ao portal, que já bloqueou por volume |

