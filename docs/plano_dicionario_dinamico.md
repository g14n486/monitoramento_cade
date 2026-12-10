[Documentação](README.md) › Plano do dicionário dinâmico

# Plano: dicionário de escritórios e consultorias na base, com histórico

Estado em 10/12/2026: **proposta, nada implementado.** A seção 7 lista as decisões que dependem do dono do projeto.

## 1. O que se quer

Hoje o dicionário de terceiros são dois CSV editados à mão (`dict/escritorios_de_direito.csv` e `dict/consultorias_economicas.csv`), com 3 entidades no total. A busca por algoritmo só enxerga quem está neles ([crítica do projeto](critica_do_projeto.md)). O objetivo é que o dicionário melhore com o uso:

- **A IA sugere** novas entidades, apelidos, domínios e pessoas, e também mudanças, por exemplo uma pessoa que trocou de escritório. Cada sugestão vem do texto das peças.
- **A base guarda o dicionário que vale** e é ele que a busca usa. Cada mudança fica registrada: quem fez, quando, por quê e com que prova.
- **O CSV continua sendo o ponto de acesso humano.** O que uma pessoa muda nele entra na base, e o que a base ganha aparece nele.
- **O histórico funciona como medida da evolução do conhecimento** sobre o mercado de advocacia e consultoria na defesa da concorrência.

Escopo: só os dois dicionários de terceiros. Os dicionários de termos (`termos_de_rito.csv`, `termos_de_fases.csv`, `termos_de_analise.csv`), `setores_cnae.csv` e `prazos_legais.csv` são **método**: mudá-los muda a regra. Eles continuam como arquivos versionados no git.

## 2. O que existe hoje (medido na base real)

| Peça | Situação |
|---|---|
| Fonte do dicionário | os CSV; o `build` lê os arquivos a cada execução (`domain/dictionaries.py`) |
| Cópia na base | `case_timeline_entities`, **reescrita a cada build** por `write_entities`; uma entidade só sai quando nenhuma participação aponta para ela |
| Proveniência do build | `case_timeline_builds.dictionaries_hash`: diz que o dicionário mudou, não o quê |
| Como a participação foi achada | `case_timeline_participations.matched_by` (`nome`, `apelido`, `pessoa`, `dominio`, `instrumento`) e `matched_text`. **Não guarda qual linha do dicionário casou nem de onde ela veio** |
| Volume | 1.122 participações; 472 casaram por apelido (388 só pela sigla "LCA"), 207 por pessoa, 61 por domínio e 324 por procuração ou substabelecimento |
| Chave | o nome: "um nome vale uma única linha, em um único arquivo" ([dict/README.md](../dict/README.md)) |
| Pessoa ↔ entidade | célula `pessoas` com lista separada por `\|`, **sem datas** |

## 3. Desenho proposto

### 3.1 A base é a fonte; o CSV é uma vista editável

Sincronizar nos dois sentidos com duas fontes de verdade gera conflito sem solução. Por isso a **base é a fonte**, e o CSV é exportado dela e importado de volta **por comando explícito**, nunca vigiando o arquivo:

```
pessoa edita CSV ──► dict import ──► eventos (origem: pessoa) ──┐
                                                               ├──► dicionário vigente ──► build (busca)
IA sugere ──► import-answers ──► promote --reviewer ──► eventos ┘                │
                                                                                 └──► dict export ──► CSV
```

- O `build` roda `dict import` antes de começar. Assim, "se eu adicionar outra pessoa, ela é levada em consideração" vale sem passo extra.
- Depois de qualquer mudança vinda da base (IA promovida, renomeação), `dict export` reescreve o CSV no **mesmo formato de hoje**, com o mesmo cabeçalho e a mesma ordem de linhas. Quem edita não percebe diferença.

### 3.2 Tabelas duráveis (processamento, fora do alcance do build)

| Tabela | Grão | Colunas principais |
|---|---|---|
| `dict_entidade` | entidade | `id_entidade` (estável, nunca reaproveitado), `tipo` (escritório, consultoria), `nome` vigente, `situacao` (`ativa`, `proposta`, `removida`) |
| `dict_termo` | apelido, domínio ou pessoa de uma entidade | `id_termo`, `id_entidade`, `tipo_termo`, `valor`, `situacao`, `origem` (`csv_inicial`, `pessoa`, `ia`), e para pessoa `desde`/`ate` (seção 3.4) |
| `dict_evento` | uma mudança, **só acrescentada, nunca alterada** | `id_evento`, quando, `acao` (`criar`, `renomear`, `acrescentar_termo`, `remover_termo`, `remover_entidade`, `rejeitar_proposta`), `origem`, `quem` (pessoa ou modelo exato + versão do prompt + commit), `motivo`, prova (`documento`, `pagina`, `trecho`) e `id_proposta` quando veio de `case_ai_proposals` |
| `dict_exportacao` | cada CSV gerado | arquivo, conteúdo, `sha256`, `ultimo_evento` incluído |

- `dict_entidade` e `dict_termo` são o **estado vigente**, sempre igual a reaplicar `dict_evento` do início. Um teste confere essa igualdade.
- `case_timeline_entities` vira uma **view** sobre `dict_entidade`/`dict_termo`. Sem isso haveria duas fontes de verdade dentro da própria base.
- `case_timeline_participations` ganha `id_termo`: qual linha do dicionário casou. É isso que permite (a) achar as participações criadas por um apelido removido e (b) medir a precisão por origem (CSV × IA).
- `case_timeline_builds` passa a guardar `dict_ultimo_evento`. Um build fica reprodutível: o dicionário que ele usou é a reaplicação dos eventos até esse ponto.

### 3.3 Sincronização com o CSV: diff de três vias

Uma linha que sumiu do CSV só quer dizer "uma pessoa removeu" se ela estava **na última exportação**. Por isso `dict import` compara três versões: a **última exportação** (guardada em `dict_exportacao`), o **CSV atual** e a **base atual**.

| CSV × última exportação | Base × última exportação | Resultado |
|---|---|---|
| igual | mudou | nada a importar; `export` atualiza o CSV |
| mudou | igual | a mudança vira evento com origem `pessoa` |
| mudou | mudou, em linhas diferentes | aplica as duas e exporta |
| mudou | mudou, **na mesma linha** | **para** e mostra o conflito, com as duas versões |

Riscos que o import precisa reconhecer e recusar, pedindo confirmação:
- **Arquivo antigo de volta.** Um `git checkout` ou um revert de `dict/` traz um CSV mais velho, e o diff leria isso como remoção em massa de tudo o que foi acrescentado depois. O import compara o hash do CSV com as exportações antigas e, se casar com uma delas, recusa.
- **Muitas remoções de uma vez**, acima de um limite (por exemplo, 5 linhas ou 20% da entidade). Recusa sem `--confirmar-remocoes`.
- **Renomeação.** Como a chave do CSV é o nome, trocar o nome numa linha parece "remover + criar". Na base o `id_entidade` não muda; a renomeação é feita por `dict rename "<antigo>" "<novo>"`. Um import que vê uma linha sumir e outra aparecer com os mesmos apelidos e pessoas sugere esse comando em vez de aplicar.

### 3.4 Duas linhas do tempo, que não se misturam

O pedido junta duas coisas diferentes:

1. **Quando era verdade no mercado.** Por exemplo, "Fulano trabalhou no escritório A de 2019 a 2022 e passou ao B em 2023". Vem das **datas dos documentos** que o provam, como procurações e assinaturas: `desde` = primeiro documento, `ate` = último documento visto antes da troca. Isso é necessário para atribuir certo: uma assinatura de Fulano em 2020 é do escritório A, não do B.
2. **Quando o projeto aprendeu.** É a data do evento em `dict_evento`. **Só esta é a "evolução do nosso conhecimento".**

A célula `pessoas` do CSV não comporta datas. Opções (decisão 4 da seção 7):
- (a) um terceiro arquivo, `dict/pessoas_e_vinculos.csv` (`pessoa;entidade;desde;ate;oab`), com a célula `pessoas` mantida como lista simples das pessoas vigentes;
- (b) datas só na base, preenchidas pela IA e por regra e visíveis por `dict show`, com o CSV sem mudança.

Recomendo (a): manter o vínculo datado é trabalho de quem conhece o mercado, então ele precisa estar no ponto de acesso humano.

### 3.5 Remover não é apagar

O pedido é que uma remoção humana "apague de ambos". Proponho um refinamento: **a linha sai do CSV e da busca, mas fica na base como `removida`**, com quem removeu e por quê. Dois motivos:
- sem a linha, o histórico perde justamente o erro corrigido, que é parte da evolução do conhecimento;
- sem o registro de que foi rejeitada, a IA vai sugerir de novo o mesmo apelido errado na próxima rodada. Um termo `removido` ou `rejeitado` não pode voltar como proposta, só por decisão humana explícita.

Depois de uma remoção, o próximo build refaz as participações dos casos afetados, achados por `id_termo`. As participações antigas desaparecem das tabelas derivadas, como hoje.

### 3.6 As sugestões da IA usam o caminho que já existe

Não é preciso um fluxo novo. O `case-timeline-ai-filler` já tem variáveis que não gravam valor da linha do tempo (`conferencia`, `jurisprudencia`). Uma variável nova, `dicionario`, segue o mesmo caminho:

1. **O código acha os candidatos** em blocos de assinatura, timbres, domínios de e-mail desconhecidos, OABs sem dono (107 de 112), procurações cujo outorgado não está no dicionário e nomes perto de "Advogados" ou "Consultoria". Não se pergunta "quem são os escritórios deste processo?".
2. **O pacote é de lacunas fechadas**, no formato proposto para o rito (frases numeradas, prova pelo número da frase, sempre com "não diz"). Exemplos:
   - "**Pinheiro Neto Advogados** é ___ (escritório de advocacia / consultoria econômica / empresa parte / órgão público / outro)."
   - "O domínio **@xyz.com.br** na frase F4 é de ___ (entidades do dicionário / entidade nova: nome na frase F_ / não diz)."
   - "**Fulano (OAB/SP 123.456)** assina na frase F40 como integrante de ___ (entidades do dicionário / outra, nomeada na frase F_ / não diz)."
3. **`import-answers` confere** como hoje (lista fechada, frase existente), e mais:
   - o apelido proposto não colide com nome ou apelido de outra entidade nem com nome de parte do caso;
   - tem tamanho mínimo, porque um apelido de 2 ou 3 letras casa com texto demais;
   - não foi removido nem rejeitado antes.
4. **`promote --reviewer`** é o passo que escreve o evento em `dict_evento` e ativa o termo. Proveniência, `stale` e `modelos_divergem` já existem nesse caminho.

**Proposta ativa sozinha ou só depois de revisão?** (decisão 1). O pedido diz que a IA "atualiza o dicionário da base". Isso colide com uma regra escrita do filler ("não promove sozinho"). Há dois caminhos:
- (a) **Recomendado:** a sugestão entra como `proposta` e **não é usada na busca** até alguém promovê-la. A revisão é rápida: `dict review` lista as propostas com trecho e documento, e um comando aceita ou rejeita várias de uma vez.
- (b) Ativação automática com travas: prova literal em pelo menos N documentos de casos diferentes, dois modelos concordando, nenhuma colisão e tamanho mínimo. O resto fica como proposta.

Por que recomendo (a): um apelido ativo muda as participações do próximo build. As participações escolhem as páginas dos próximos pacotes, e os pacotes geram as próximas sugestões. Um erro que entra sozinho **se reforça a cada rodada**, e a busca vai ficando cada vez mais segura de algo errado. A opção (b) só vale depois que a fase 5 medir a precisão das sugestões.

### 3.7 O histórico como medida da evolução do conhecimento

- O consolidado ganha a tabela `dicionario_historico` (uma linha por evento) e a view `dicionario_por_data` (quantas entidades, pessoas e apelidos estavam vigentes em cada data, por origem).
- **Limite da medida:** o histórico mostra o que **o projeto coletou e leu**, não o mercado. A contagem cresce quando a coleta avança, sem que o mercado tenha mudado. Para falar do mercado, use a linha do tempo 1 da seção 3.4 (datas dos documentos) e só para os casos já coletados no período. Exemplo: "escritórios com atuação documentada em ACs de 2021".
- **Onde o histórico sobrevive:** `var/data` não está no git. Uma base perdida leva o histórico junto. Proposta: `dict export` também acrescenta os eventos novos a `dict/historico.jsonl` (só acrescentado, versionado no git). Assim o histórico pode ser reconstruído e revisado em pull request (decisão 5).

## 4. Fases

Cada fase é útil sozinha e só depende das anteriores.

| Fase | Entrega | Pronto quando |
|---|---|---|
| **1. Base como fonte, sem IA** | tabelas da seção 3.2; carga inicial a partir dos CSV de hoje (eventos `csv_inicial`); `dict import`, `dict export`, `dict rename`, `dict show`; `build` importa antes; `case_timeline_entities` vira view | exportar sem mudanças gera o **mesmo CSV byte a byte**; acrescentar uma pessoa no CSV muda as participações no build seguinte; testes para conflito, arquivo antigo de volta, remoção em massa e renomeação; build da base real com **as mesmas 1.122 participações** |
| **2. Qual termo casou e desde quando** | `id_termo` nas participações; `dict_ultimo_evento` no build; vínculo pessoa ↔ entidade com datas (seção 3.4); a atribuição de assinatura usa a data do documento | remover um apelido refaz só os casos afetados; uma assinatura antes de `desde` não é atribuída à entidade |
| **3. Sugestões da IA** | variável `dicionario` no filler (candidatos, pacotes de lacunas, checagens extras), `promote` gravando evento, `dict review` | um teste com pacote de exemplo cobre aceitar, rejeitar e a não volta do rejeitado; rodar o modelo na base real **só com autorização** |
| **4. Histórico no consolidado** | `dicionario_historico`, `dicionario_por_data`, `dict/historico.jsonl` | a contagem por data bate com a reaplicação dos eventos |
| **5. Medir antes de automatizar** | gabarito de umas 50 participações por origem (CSV × IA), rotuladas por pessoa | precisão por origem e por tipo de termo; só então reavaliar a decisão 1(b) |

Regras do projeto que valem para todas as fases:
- mudança em tabela durável só com **migração provada numa cópia e backup** da base antes, como nas versões 13 e 14;
- nenhum texto de documento vai a modelo sem autorização;
- testes sem rede em `tools/check.sh`.

## 5. Críticas ao pedido

1. **Sincronizar nos dois sentidos é a parte mais frágil.** Com sincronização automática e duas fontes, a primeira edição simultânea vira perda silenciosa. O desenho acima evita isso com uma fonte só, comandos explícitos e diff de três vias que para no conflito.
2. **IA atualizando a busca sem revisão cria um ciclo que se reforça** (seção 3.6). Os ganhos de cobertura são reais, mas o erro também se multiplica, e ninguém percebe sem medida.
3. **"Apagar" perde o que se quer medir** (seção 3.5).
4. **O histórico não é o mercado** (seção 3.7). Ele serve bem como medida do que o projeto sabe. Usá-lo como indicador do mercado sem separar as duas linhas do tempo mistura avanço da coleta com mudança real.
5. **Apelidos curtos são o maior risco de precisão.** A sigla "LCA" sozinha responde por 388 participações, inclusive de autoria de parecer. Antes de a IA acrescentar mais siglas, vale medir quantas dessas menções são de fato a consultoria (fase 5).
6. **Um nome como chave não aguenta fusões e cisões de escritórios.** O `id_entidade` resolve renomeações. Fusão ("A + B → AB") e cisão são eventos de mercado e merecem ação própria (`dict merge`), com as duas entidades antigas mantidas no histórico. Fica para depois da fase 2.
7. **Custo de reconstrução.** Hoje cada build relê o texto de todos os casos. Com o dicionário mudando com frequência, vale refazer só os casos afetados (por `id_termo` na remoção e por nova busca do termo na inclusão). A medida de custo vem da fase 1.

## 6. O que não muda

- O formato dos dois CSV, o cabeçalho e o separador `|`.
- O dicionário **aponta onde olhar**: a participação continua provada pelo documento (P-28).
- Empresas e CNAEs continuam sem dicionário.
- Dicionários de termos continuam arquivos no git.

## 7. Decisões do dono do projeto

1. **A sugestão da IA vale na busca antes de revisão?** (a) não, só depois de `promote` (recomendado); (b) sim, com travas automáticas.
2. **Remoção:** de acordo com sair do CSV e da busca, mas ficar na base como `removida`, com motivo?
3. **Onde fica a fonte durante a transição:** a fase 1 troca a fonte de uma vez (os CSV passam a ser exportados) ou roda um período em paralelo comparando os dois?
4. **Vínculo de pessoas com datas:** (a) terceiro CSV `pessoas_e_vinculos.csv` (recomendado) ou (b) só na base?
5. **Histórico no git:** acrescentar os eventos a `dict/historico.jsonl` versionado?

Para registrar uma objeção a este plano, use [O que falta verificar](case-timeline-builder/pending.md). A decisão tomada vira entrada em [Decisões](case-timeline-builder/decisions.md).
