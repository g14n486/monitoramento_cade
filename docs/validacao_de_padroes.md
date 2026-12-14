[Documentação](README.md) › Validação de padrões de leitura

# Validação de padrões de leitura

Objetivo: aprender a ler **tipos** de processo e de peça, não um processo. Uma regra só entra se descreve um padrão que aparece em processos que não foram usados para escrevê-la. Esta página registra o protocolo e o primeiro teste (10/12/2026).

## Protocolo

1. **Separar por processo, não por documento.** Peças do mesmo processo se parecem (mesmo escritório, mesmo modelo). Separar por documento vaza o padrão do processo para o teste.
2. **Fixar a hipótese e os limiares antes de olhar o teste.** A hipótese é escrita como regra geral (layout, tipo de peça, formato), nunca como texto de um caso.
3. **O que se olha vira desenvolvimento.** Um documento de teste inspecionado para entender uma falha passa para o desenvolvimento. A regra corrigida só vale depois de passar em processos novos.
4. **Medir sem rótulo quando não há gabarito.** São verificações de consistência: dígito verificador, código existente na tabela oficial, um nome por grupo de tabela, dois sinais independentes que concordam. Elas não provam acerto, mas acusam quando um padrão deixa de valer.
5. **Medir com gabarito por tipo e por nível de evidência**, numa amostra estratificada por tipo de processo e ano ([metodologia_ia_lacunas.md](metodologia_ia_lacunas.md)).
6. **Exceção tem custo.** Uma regra para um único modelo de documento só entra se o modelo se repete (por exemplo, o Formulário de Notificação). Um caso isolado vai para a IA ou para revisão, não para uma regra.

## Primeiro teste

- **Desenvolvimento:** processos 1 (AC 08700.003978/2026-95) e 8 (AC 08700.000726/2021-08), os dois já inspecionados.
- **Teste:** os outros 8 (PP, AC sumário, IA, 2 PA, AC sumário, consulta, requerimento de TCC).
- **Texto:** todas as 1.415 peças baixadas (17 s).

| Hipótese (fixada antes) | Desenvolvimento | Teste | Conclusão |
|---|---|---|---|
| **H1** Cabeçalho ou rodapé: linha entre as 3 primeiras ou 3 últimas da página, repetida em ≥ 60% das páginas (dígitos ignorados) | 122 de 208 documentos com ≥ 4 páginas; 34% das ocorrências de termos do dicionário caem nessas linhas | 57 de 116 documentos | **Generaliza.** Metade dos documentos longos tem linha corrente. |
| **H1b** O timbrado identifica a organização autora | "LCA – Consultoria Econômica ##", "LEVY & SALOMÃO", "ADVOGADOS" | "Mattos Filho, Veiga Filho…", "MANESCO / RAMIRES / PEREZ", "Trench / Rossi", "MUDROVITSCH": **nenhum no dicionário** | **Generaliza e revela outro problema:** o dicionário (3 entidades) foi montado a partir do desenvolvimento. |
| **H2** Uma menção sem dono vira uma linha por parte (≥ 2×) | 666 linhas para 246 ocorrências (2,7×) | 2 menções no total | É propriedade do código, não dos dados; **não testável no teste**, porque o dicionário não cobre as entidades desses processos. |
| **H3** Em tabela de CNAE, as bordas da coluna à esquerda dos códigos formam grupos com no máximo um nome, e o nome fica no centro do grupo | 469 códigos, 78 grupos: 81% consistentes; nome no centro em 84% (dois sinais independentes concordam) | 1 documento (processo 6): 11% consistentes | **Não generaliza.** No teste, a tabela é uma por empresa, com o dono num título acima ("1) Seara… atividades exercidas pela Seara") e uma borda em cada linha. |
| **H4** Em petições, a OAB fica nas 2 últimas páginas (bloco de assinatura) | 22 petições: 100% das OAB nas 2 últimas páginas, que são 26% do documento | nenhuma petição com ≥ 3 páginas | Forte no desenvolvimento, **não testado**. Em procurações a OAB está no corpo (5% no fim): a zona depende do tipo de peça, como previsto. |

## O que o teste ensinou

- **Padrão de tabela é "rótulo estrutural mais próximo", não "borda".** O dono de um grupo de códigos é:
  - a célula mesclada que o abrange (layout do desenvolvimento);
  - ou o título ou legenda logo acima da tabela (layout do teste).

  Nos dois layouts a tabela responde à mesma pergunta do Formulário de Notificação ("II.8. Informe todas as atividades econômicas…"). A **seção do formulário** localiza a tabela qualquer que seja o layout.
- **Formatos de CNAE variam:** `4623-1/01`, `10.12-1-01`, `1066-0-00`, `4634-6-01`, `4364-6-02 –`. Hoje só os dois primeiros são aceitos. Aceitar variantes exige conferir na **tabela oficial do IBGE**: `4364-6-02` não existe (provável erro de digitação de `4634-6-02`), e a conferência pega isso sem regra própria.
- **O maior risco de sobreajuste está no dicionário, não nas regex.** Fontes de entidades que não dependem de lista prévia, todas estruturais:
  - timbrado (H1b);
  - bloco de assinatura com OAB (H4);
  - outorgados das procurações;
  - seção de representantes do formulário.

  Elas alimentam as sugestões do dicionário, que só entram com aprovação humana.
- **Dez processos não bastam.** Tabela foi testada em 1 documento, petição em nenhum. Antes de fechar qualquer regra nova, é preciso uma amostra de teste maior e estratificada: tipos de processo × anos × escritórios.

## O comando (fase 0, 10/12/2026)

`case-timeline-builder patterns` repete esta medição ([README do builder](case-timeline-builder/README.md#validar-padrões-de-leitura-patterns)):
- só lê a base;
- a divisão fica em `validacao/padroes/divisao.csv`;
- as hipóteses e os limiares estão no código;
- o relatório traz o hash da divisão e o commit.

**Reprodução dos números acima.** O comando foi rodado com a divisão antiga (só os processos 1 e 8 em desenvolvimento) contra a base real, aberta só para leitura (md5 do arquivo igual antes e depois). Os números conferem, com uma correção:
- **H1:** 122/208 e 57/116; 132 de 388 ocorrências (34%) no desenvolvimento e 0 de 33 no teste. Iguais.
- **H4:** iguais.
- **H2:** são **246** ocorrências, não 244. A consulta exploratória juntava os campos sem separador, e chaves diferentes colidiam. A tabela acima já está corrigida.

Numa cópia reconstruída depois da coleta das 17h46 de 10/12, H4 muda um pouco (procurações de teste: 16 documentos em vez de 14), porque a base real ainda não tinha o build dessas peças novas. O relatório sempre mede a base como ela está.

**Divisão atual.** Seguindo a regra 3 do protocolo, dois processos de teste foram para o desenvolvimento:
- o 08700.005422/2019-12: a tabela de H3 foi inspecionada no diagnóstico;
- o 08700.004588/2020-47: uma página do DOU dele foi aberta.

O teste ficou com **6 processos e 345 peças**, apenas 36 delas com 4 páginas ou mais.

Medição na cópia reconstruída:

| | Desenvolvimento (4 processos, 1.070 peças) | Teste (6 processos, 345 peças) |
|---|---|---|
| H1 documentos longos com linha corrente | 161 de 288 | 18 de 36 |
| H1 termos do dicionário em linha corrente | 132 de 421 | nenhuma ocorrência de termo |
| H1b timbrados fora do dicionário (teste) | | Manesco Ramires Perez, Trench Rossi Watanabe e outros |
| H2 linhas de menção → ocorrências → relações | 668 → 248 → 5 | 0 |
| H4 petições: OAB nas 2 últimas páginas | 22 petições, 100% | 1 petição, sem OAB |

**H2 resolvida pela representação (fase 4a, 10/12/2026).** Uma menção sem dono provado passou a ser uma linha, com as partes candidatas ao lado. No desenvolvimento são 254 linhas para 248 ocorrências. A partir daí, `patterns` mostra H2 abaixo do limiar de 2×: isso é a correção feita, não a hipótese refutada. A conferência garantiu que nenhuma parte se perdeu nos 249 grupos de menção comparáveis.

O teste é pequeno demais para fechar H2, H3 e H4. Isso reforça a fase 7: uma amostra nova, escolhida antes de rodar as regras nela.

## Segundo teste (14/12/2026): os 4 processos de referência

Os 4 processos chegaram em parte em 10/12 (PA de cartel 2016, AC sumário 2019, requerimento de TCC 2023, consulta interna 2014) e foram construídos com as regras existentes, sem olhar o texto antes.

- **O que generalizou:** no AC sumário, rito pedido, rito adotado, edital e trânsito em julgado.
- **O que falhou:**
  - O título "Certidão de Julgamento" deu `julgado_pelo_tribunal` em sessões com pedido de vista (2 de 3 no PA).
  - A consulta interna foi tratada como consulta concorrencial.
  - O requerimento de TCC ficou sem classe.

As correções e as regras de desfecho foram escritas lendo certidões e despachos, e trechos do PP 2021 e do PA 2022 foram vistos na busca de frases. Por isso 5 processos passaram ao desenvolvimento (`validacao/padroes/divisao.csv`), e **o conjunto de teste se esgotou**: sobra a consulta interna, sem nenhuma peça lida. A próxima hipótese precisa de processos novos.

**Gabarito:** `uv run python tools/gabarito.py modelo var/data/consolidado.sqlite3 var/validacao/gabarito.csv` gera a planilha com o valor do sistema e o documento de cada fato. A pessoa preenche `valor_correto`, e `avaliar` mede o sistema contra ela. Refazer o modelo não apaga o que foi preenchido. Ver [critica_do_projeto.md](critica_do_projeto.md#6-andamento-14122026-os-quatro-problemas-estruturais).
