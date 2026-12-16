[Documentação](README.md) › Estágios da base

# Estágios da base: preencher sem gargalo

Cada estágio grava o que produziu junto com a chave que diz quando aquilo ficou velho. Só o que ficou velho é refeito. Os números abaixo foram medidos em 10/12/2026 na base real (6 processos, 1.571 documentos).

## Os estágios

| Estágio | Onde fica | O que grava | Chave de "ficou velho" | Custo medido | Hoje |
|---|---|---|---|---|---|
| 1. Coleta | `cade.sqlite3` (tabelas do coletor) e `var/data/sei/` | página do processo, lista de documentos, arquivos | `file_sha256` do arquivo; a página do processo por data de captura | depende do portal (bloqueado pelo desafio de acesso) | só acrescenta; 369 arquivos do PA ficaram sem download quando a coleta foi interrompida |
| 2. Texto | `var/data/textos/<sha256>.<extrator>.json` | páginas de texto e o extrator que as leu | `sha256` do arquivo **e** identidade do extrator (programa, versão, opções) | 16 s para extrair tudo de novo; 0 s depois | trocar `pdftotext` ou a leitura de HTML refaz só o texto, e cada documento diz qual extrator o leu |
| 3. Processamento por regra | `cade.sqlite3`, tabelas `case_timeline_*` | eventos, observações, participações, partes, resumo | `logic_hash` (regras e variáveis) + `dictionaries_hash` + commit do código | 7,5 a 8 s para os 6 casos (cerca de 1,3 s por caso) | refaz só o caso cujas entradas mudaram (`case_timeline_case_inputs`); `build --full` refaz todos |
| 4. IA | `cade.sqlite3`, `case_ai_proposals` | uma resposta por pacote **e por produtor** | `pack_id` (documento, pergunta, prompt e lógica do construtor) + produtor (modelo, esforço, runner, commit) | 313 respostas: 11 min e US$ 0,30 equivalente (Haiku) | dois modelos respondendo o mesmo pacote ficam lado a lado (versão 4) |
| 3b. Conferência automática | `cade.sqlite3`, `case_timeline_checks` | `apoia` ou `alerta` ao lado de cada item extraído | refeita com o caso, no mesmo build | dentro do build (texto já em memória) | nunca muda um valor; 18 alertas de CNAE na base real |
| 4b. Conferência pelo contexto | `cade.sqlite3`, `case_ai_proposals` (`variable = conferencia`) | veredito de modelo (`confirma`, `contesta`, `incerto`), e de pessoa ao promover | chave do item + `sha256` do documento (não a lógica inteira do construtor) | 149 pacotes, 1,6 milhão de caracteres (não rodado) | pacotes prontos; rodar é decisão do dono |
| 4c. Leitura por documento | `var/data/leituras/<sha256>/<versão>/` (pastas) e `cade.sqlite3`, `case_ai_readings` e listas | uma leitura por documento ou pedaço, com tudo o que o CLI mediu | chave da leitura (sha256, extrator, contexto, prompt, esquema, pedaço) + modelo + esforço; dicionário fora dela | não rodado: o custo sai do piloto ([leitura por documento](leitura_por_documento.md)) | uma pasta com resposta nunca volta ao modelo; as tabelas se refazem das pastas |
| 5. Consolidado | `../data/consolidado.sqlite3` (com as tabelas `tela_*` do painel) e `../data/retratos/` | fichas de documento e de caso, partes, relações, evidências (com o estado de conferência), execuções, leituras de conferência e alertas de auditoria | derivado inteiro; cada execução tem `id_execucao` | 0,35 s; 1,3 MB por versão | cada build guarda a versão anterior, para comparar métodos |

## Onde o gargalo estava, e o que mudou

1. **Normalizar texto para busca** consumia mais da metade do build (13 milhões de chamadas a uma função por caractere). Virou uma tabela de tradução em C (`str.translate`), com o mesmo resultado verificado em todos os 1,1 milhão de caracteres Unicode. O build caiu de 9,0 para 7,5 s. O resto do tempo está espalhado: nenhuma função passa de 2,7 s.
2. **Texto sem origem.** O cache era chaveado só pelo arquivo. Um extrator novo reaproveitaria texto antigo sem que ninguém soubesse. Agora o extrator faz parte da chave e fica gravado em cada documento (`text_extractor`), também no consolidado.
3. **Resposta de modelo sobrescrita.** A chave das propostas não tinha o produtor: responder com outro modelo apagava a resposta anterior, e comparar modelos era impossível. Agora o produtor está na chave (a migração foi ensaiada numa cópia da base real e aplicada em 10/12/2026).
4. **Consolidado sem histórico.** Reconstruir apagava a versão anterior. Agora ela é copiada para `../data/retratos/` antes de ser substituída.
5. **Partes procuradas de novo no mesmo texto** (dez/2026, 10 casos). As mesmas ~9 mil passagens eram varridas 31 mil vezes, uma regex por parte a cada vez (3,1 s). `parties_named_in` agora guarda a resposta por texto, as partes nomeadas em cada documento são calculadas uma vez para todas as entidades, e os gatilhos são agrupados por fonte sem refazer o hash de cada um a cada registro. O build caiu de 11,9 para 8,4 s, com as tabelas derivadas idênticas byte a byte (dump comparado antes e depois).
6. **Chave estrangeira sem índice.** Refazer um caso apaga os documentos e as partes dele; o `ON DELETE CASCADE` procurava os filhos varrendo a tabela-filha inteira, uma vez por linha apagada. Com 10 casos não se nota; com 1.000 seriam ~30 s por caso (8 ms com índice, medido numa base sintética do mesmo formato). Os índices estão em `storage/foreign_key_indexes.py`, e um teste falha se uma chave estrangeira nova ficar sem índice.

## OCR: tamanho medido (14/12/2026)

70 de 3.813 páginas lidas (1,8%) têm menos de 50 caracteres; 49 estão num só anexo de 2016. Nenhuma é decisão. Detalhes em [tarefa_ocr.md](tarefa_ocr.md).

## O que fazer quando a base crescer

- **Processamento por caso.** Já é incremental (10/12/2026): cada caso grava o hash das entradas (os `file_sha256`, a página do processo, `logic_hash`, `dictionaries_hash` e o commit) em `case_timeline_case_inputs`, e o build pula o caso cujo hash não mudou. Mudar uma regra, o dicionário ou o código refaz todos, de propósito; a ~0,85 s por caso, 500 casos levariam 7 min nesse caso. `build --full` refaz tudo.
- **Consolidado.** Fica inteiro enquanto levar segundos. Só vale torná-lo incremental se uma medição mostrar mais de um minuto.
- **IA.** Já é incremental dentro de uma execução: o runner retoma pelo arquivo de respostas, sem pedir de novo o que já foi respondido. Entre execuções, o `pack_id` só muda quando muda o documento, a pergunta, o prompt ou a lógica do construtor.
- **Coleta.** Separar as tabelas de controle da coleta num arquivo próprio (passo 5 de [plano_base_consolidada.md](plano_base_consolidada.md)) é o que permite movê-las para um Postgres num servidor de coleta sem levar o processamento junto.

## Cuidados que valem para todos os estágios

- Um estágio só lê o que o anterior gravou, pelo SQL ou por arquivo. Nenhum lê o código do outro (`tests/test_package_boundaries.py`).
- Uma versão de esquema nova vem com migração testada em cópia da base real e com cópia de segurança antes de aplicar. Depois que a base real passou por ela, a migração sai do código: uma base mais antiga é recusada antes de qualquer tabela ser criada, e a mensagem aponta o commit que ainda a migra (653ba80 para o builder até a 16 e o case-ai-packs até a 5).
- Configuração errada é erro, não resultado vazio: uma pasta de dicionários inexistente agora para o build. Antes, ela produzia um build sem nenhuma participação, que apagaria as linhas da base sem aviso.
