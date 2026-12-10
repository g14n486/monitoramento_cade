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
| **H2** Uma menção sem dono vira uma linha por parte (≥ 2×) | 666 linhas para 244 ocorrências (2,7×) | 2 menções no total | É propriedade do código, não dos dados; **não testável no teste**, porque o dicionário não cobre as entidades desses processos. |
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

Os scripts do teste foram exploratórios e não ficaram no repositório. O plano ([plano_incremental_e_relacoes.md](plano_incremental_e_relacoes.md)) os transforma num comando repetível.
