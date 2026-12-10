[Documentação](README.md) › [case-timeline-ai-filler](case-timeline-ai-filler/README.md) › Perguntas por lacunas: embasamento e validação

# Perguntas por lacunas: embasamento teórico e como validar

Esta página explica **por que** as perguntas à IA têm o formato que têm, em que literatura cada escolha se apoia, o que ainda não está provado e **como medir** se o formato funciona neste corpus. Ela serve para quem precisa julgar ou defender o uso das respostas, por exemplo numa banca, num parecer ou numa revisão por pares.

A teoria **justifica** as escolhas, mas **não substitui a medição**. Os estudos citados usam outros textos, outras tarefas e outros modelos. A validade aqui só se afirma com o procedimento da seção 5.

## 1. O formato em uma frase

O código escreve tudo o que já sabe num enunciado com lacunas, como em "O cavalo tem ___ patas", e entrega só os trechos numerados do documento que tratam do item. O modelo escolhe uma opção de uma lista fechada para cada lacuna, sempre com a saída `nao_afirma`, e aponta os números dos trechos que provam a escolha. O código confere a resposta e a transforma na linha da base, ou em "sem fato" com o motivo. Uma pessoa confirma antes de o valor ser usado.

Código: `packages/case-timeline-ai-filler/src/case_timeline_ai_filler/cloze/`. Uso: [case-timeline-ai-filler](case-timeline-ai-filler/README.md#perguntas-por-lacunas---formato-lacunas-cloze).

## 2. Em que cada escolha se apoia

A coluna "Força" diz quanto a afirmação é consensual:
- **consolidada:** prática estabelecida há décadas ou replicada amplamente;
- **forte:** vários estudos convergentes com modelos de linguagem;
- **moderada:** resultados reais, mas dependentes do modelo e da tarefa, a confirmar aqui.

| Escolha do formato | Base | Força | Onde está no código |
|---|---|---|---|
| Rótulo fechado, com saída explícita de "não há informação", e prova apontada por sentença | Verificação de fatos: classificar uma afirmação como sustentada, refutada ou sem informação suficiente, apontando as sentenças de prova (Thorne et al., 2018) | consolidada | `blanks.py` (`nao_afirma`), `validation.py` |
| Enunciado com lacunas | Procedimento cloze (Taylor, 1953); enunciados cloze como sonda de modelos de linguagem (Petroni et al., 2019). **Diferença:** aqui o modelo lê um trecho dado, não responde de memória | consolidada (o procedimento) | `cloze_pack.py` (`enunciado`) |
| Lista fechada de categorias, definidas por quem pergunta | Análise de conteúdo com livro de códigos e confiabilidade entre codificadores (Krippendorff, 2018); perguntas fechadas em questionários (Schuman & Presser, 1981) | consolidada | `questions/*.py` (opções e dicas) |
| Modelo como anotador de categorias definidas | Modelos de linguagem atingem ou superam anotadores de multidão em classificação com instruções claras (Gilardi et al., 2023; Törnberg, 2023) | forte, mas varia com a tarefa | todo o filler |
| Permitir e não punir a abstenção | Modelos têm alguma noção do que não sabem (Kadavath et al., 2022); avaliações que só premiam acerto incentivam o chute e, com ele, a alucinação (Kalai et al., 2025) | forte | `nao_afirma` em toda lacuna; `sem_resposta` não conta como erro na conferência |
| Contexto curto, só os trechos do item | O desempenho cai quando a informação relevante está no meio de contextos longos (Liu et al., 2024) | forte | `segments.py`, `item_packs.py` (página ±1, raio 2) |
| Uma pergunta pequena por item | Decompor tarefas melhora o desempenho (Zhou et al., 2023; Khot et al., 2023) | forte | uma variável por pergunta, um pacote por item |
| Saída restrita por esquema (`enum`) | Geração guiada por gramática garante a forma da saída (Willard & Louf, 2023) | consolidada (garante a **forma**, não o conteúdo) | `response_schema` em cada pacote; o runner o repassa |
| Prova verificável, por ID de trecho | Atribuição: exigir fonte citada reduz afirmação sem sustentação e permite conferir (Bohnet et al., 2022; Gao et al., 2023) | forte | `provas`; `anchors.py` exige que o trecho citado contenha o item |
| Regras, modelo e pessoa combinados | Supervisão fraca: várias fontes ruidosas de rótulo, combinadas e conferidas (Ratner et al., 2017) | consolidada | builder (regras) → filler (modelo) → `promote` (pessoa) |

## 3. Protocolo 2: o que mudou e por quê

O protocolo 1 é o original. O protocolo 2 (`--protocolo 2`) muda três coisas que a literatura indica e fica **ao lado** do 1, para que os dois sejam comparados nos mesmos itens. A versão do pacote registra o protocolo (`3/p2` para o rito, `1/p2` para as perguntas por item), então as respostas dos dois ficam separadas na base.

| Mudança | Problema que ataca | Base | Força | Custo |
|---|---|---|---|---|
| **Prova antes da resposta.** O esquema pede `provas` e depois `answer`, e a instrução diz para escolher os trechos primeiro | O modelo gera em sequência: quem responde primeiro tende a justificar depois o que já escolheu | Raciocínio antes da resposta melhora tarefas de inferência (Wei et al., 2022); citar e então responder (Gao et al., 2023) | moderada: o ganho diminui se o modelo já raciocina internamente (`effort` do runner) | nenhum |
| **Opções embaralhadas por item**, numa ordem fixa derivada do item, com `nao_afirma` sempre por último | Modelos preferem certas posições ou rótulos em múltipla escolha, independentemente do conteúdo | Zheng et al. (2024); Pezeshkpour & Hruschka (2024) | forte | nenhum; o mesmo pacote sempre tem a mesma ordem |
| **Leitura cega:** os fatos já supostos (`priors`) não são mostrados. No rito, saem o tipo no SEI hoje e o que foi provado antes; a instrução diz que `dados` só situa o documento | Ancoragem: uma hipótese mostrada puxa a resposta para ela. No rito, o caso crítico é justamente a conversão, em que o documento contradiz o estado anterior | Ancoragem em julgamento humano (Tversky & Kahneman, 1974) e em modelos (Jones & Steinhardt, 2022); codificação cega à hipótese em análise de conteúdo (Krippendorff, 2018) | moderada para modelos | perde-se o contexto, se ele ajudava; só a medição dirá |

Por que `nao_afirma` fica fixo no fim: ele é uma saída de natureza diferente das outras opções. Mantê-lo sempre no mesmo lugar o deixa fácil de achar. O custo é que um eventual viés pela última posição recai só sobre ele, e esse viés aparece nas medidas de abstenção.

A pergunta `conferencia` já seguia o princípio da leitura cega: o pacote não mostra o que a regra concluiu, para que a leitura seja independente.

## 4. O que a teoria **não** garante

1. **A conferência em código verifica coerência, não verdade.** Ela confere a opção válida, o trecho existente e o item contido no trecho. Uma resposta coerente e errada passa.
2. **O recall depende do seletor de trechos.** Se a prova está num trecho que o código não selecionou (por exemplo, "a consultoria" sem o nome), a resposta certa é `nao_afirma` e o fato se perde sem aviso. Só o gabarito mede isso.
3. **As opções embutem uma teoria do domínio.** Categorias mal definidas forçam encaixes. A literatura de análise de conteúdo recomenda definições com exemplos de inclusão e exclusão por categoria. Hoje há só uma dica por lacuna. Os exemplos devem sair do gabarito (seção 5), não ser inventados.
4. **Concordância alta entre modelos não prova acerto.** Dois modelos podem compartilhar o mesmo erro.
5. **Os resultados citados são de outros dados.** Valem como hipótese de trabalho até a medição neste corpus.

## 5. Como validar

### Procedimento

1. **Exportar os dois protocolos** para os mesmos itens:
   ```bash
   uv run case-timeline-ai-filler export-packs --variable rito --formato lacunas --protocolo 1 --output var/ai/rito.p1.jsonl
   uv run case-timeline-ai-filler export-packs --variable rito --formato lacunas --protocolo 2 --output var/ai/rito.p2.jsonl
   ```
2. **Responder com um ou dois modelos** (`case-timeline-ai-runner`) e importar. Isso depende da autorização do dono do projeto.
3. **Concordância** entre modelos e protocolos, sem pessoa:
   ```bash
   uv run case-timeline-ai-filler agreement --variable rito
   ```
   As divergências listadas são os primeiros itens a conferir.
4. **Gabarito cego.** Gerar uma amostra fixa:
   ```bash
   uv run case-timeline-ai-filler gold-template --variable rito --amostra 60 --semente 1 --output var/ai/gabarito_rito.csv
   ```
   - Uma pessoa abre cada documento (`fonte` = `protocol:N`, mais a chave do item) e escreve `campo=valor` ou `sem_fato`.
   - O modelo **não aparece** no arquivo: quem vê a resposta tende a confirmá-la.
   - Se duas pessoas preencherem cópias, `agreement` sobre os dois gabaritos dá a confiabilidade humana, o teto do que se pode esperar do modelo.
5. **Pontuar:**
   ```bash
   uv run case-timeline-ai-filler score-gold --variable rito --gabarito var/ai/gabarito_rito.csv
   ```

### Métricas

| Medida | O que diz | Leitura |
|---|---|---|
| `acuracia` e `acuracia_ic95` | proporção de respostas iguais ao gabarito, com intervalo de Wilson a 95% (Wilson, 1927), adequado a amostras pequenas e taxas perto de 0 ou 1 | um intervalo largo indica amostra pequena demais para concluir |
| `precisao_dos_fatos` | dos fatos que o modelo deu, quantos estão certos | o que interessa para **usar** a resposta |
| `recall_dos_fatos` | dos fatos do gabarito, quantos o modelo deu certo | o que interessa para **cobrir** o corpus |
| `fatos_sem_base` | fato dado onde o gabarito diz `sem_fato` | **o erro mais grave**: é a alucinação no sentido prático |
| `fatos_trocados` | fato dado, mas outro | erro de leitura ou de categoria |
| `abstencoes_indevidas` | `sem_fato` onde havia fato | custo da cautela; aponta trechos que o seletor não pegou ou opções mal definidas |
| `concordancia` e `kappa` (`agreement`) | acordo entre dois produtores; o kappa de Cohen desconta o acaso (Cohen, 1960) | referência usual: acima de 0,8 é muito bom e de 0,6 a 0,8 é substancial (Landis & Koch, 1977). Essas faixas são convenção, não lei (Artstein & Poesio, 2008) |
| `comparacoes_pareadas` (`score-gold`) | teste exato de McNemar entre dois produtores nos mesmos itens: só contam os itens em que apenas um acerta (McNemar, 1947; Dietterich, 1998) | p < 0,05 indica diferença dificilmente atribuível ao acaso; com poucos itens discordantes, não se conclui nada |

### Tamanho da amostra

Largura do intervalo de Wilson a 95%, calculada por `gold_scores.wilson_interval`:

| Itens no gabarito | acurácia 0,80 | acurácia 0,95 |
|---|---|---|
| 30 | 0,63 a 0,91 | 0,79 a 0,98 |
| 60 | 0,68 a 0,88 | 0,86 a 0,98 |
| 100 | 0,71 a 0,87 | 0,89 a 0,98 |
| 200 | 0,74 a 0,85 | 0,91 a 0,97 |

Com 60 itens, dá para separar "acerta 80%" de "acerta 95%", mas não 85% de 90%. Comparações entre protocolos pedem mais itens, porque só os itens discordantes contam no McNemar.

### Critérios de decisão sugeridos

Os limites abaixo são do projeto e devem ser fixados **antes** de olhar os resultados.

- **Adotar o protocolo 2** como padrão de uma pergunta se `fatos_sem_base` não aumentar e a acurácia não for significativamente menor (McNemar).
- **Usar uma pergunta em escala** (por exemplo, em todos os CNAEs sem dono) só se o limite inferior do IC 95% da `precisao_dos_fatos` estiver acima de um patamar escolhido (por exemplo, 0,9), e mantendo a confirmação humana.
- **Rever o seletor de trechos ou as opções** se as `abstencoes_indevidas` forem altas.

## 6. Próximos passos que dependem da medição

- **Definições e exemplos por opção** (livro de códigos), tirados dos itens do gabarito em que modelo e pessoa divergiram.
- **Dois modelos com adjudicação:** onde concordam, confiança alta; onde divergem, revisão humana primeiro. Dobra o custo em tokens.
- **Classificador próprio** treinado com as respostas confirmadas, se o volume justificar: custo quase zero por item depois do treino.

## Referências

As referências foram reunidas de memória durante o desenvolvimento. **Confira autores, ano e veículo (DOI ou arXiv) antes de citá-las num trabalho formal.**

- Artstein, R.; Poesio, M. (2008). Inter-coder agreement for computational linguistics. *Computational Linguistics*, 34(4), 555–596.
- Bohnet, B. et al. (2022). Attributed question answering: evaluation and modeling for attributed large language models. arXiv:2212.08037.
- Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 37–46.
- Dietterich, T. G. (1998). Approximate statistical tests for comparing supervised classification learning algorithms. *Neural Computation*, 10(7), 1895–1923.
- Gao, T.; Yen, H.; Yu, J.; Chen, D. (2023). Enabling large language models to generate text with citations. *EMNLP 2023*.
- Gilardi, F.; Alizadeh, M.; Kubli, M. (2023). ChatGPT outperforms crowd workers for text-annotation tasks. *PNAS*, 120(30).
- Jones, E.; Steinhardt, J. (2022). Capturing failures of large language models via human cognitive biases. *NeurIPS 2022*.
- Kadavath, S. et al. (2022). Language models (mostly) know what they know. arXiv:2207.05221.
- Kalai, A. T.; Nachum, O.; Vempala, S. S.; Zhang, E. (2025). Why language models hallucinate. arXiv:2509.04664.
- Khot, T. et al. (2023). Decomposed prompting: a modular approach for solving complex tasks. *ICLR 2023*.
- Krippendorff, K. (2018). *Content analysis: an introduction to its methodology*. 4. ed. SAGE.
- Landis, J. R.; Koch, G. G. (1977). The measurement of observer agreement for categorical data. *Biometrics*, 33(1), 159–174.
- Liu, N. F. et al. (2024). Lost in the middle: how language models use long contexts. *TACL*, 12, 157–173.
- McNemar, Q. (1947). Note on the sampling error of the difference between correlated proportions or percentages. *Psychometrika*, 12(2), 153–157.
- Petroni, F. et al. (2019). Language models as knowledge bases? *EMNLP-IJCNLP 2019*.
- Pezeshkpour, P.; Hruschka, E. (2024). Large language models sensitivity to the order of options in multiple-choice questions. *Findings of NAACL 2024*.
- Ratner, A. et al. (2017). Snorkel: rapid training data creation with weak supervision. *PVLDB*, 11(3), 269–282.
- Schuman, H.; Presser, S. (1981). *Questions and answers in attitude surveys*. Academic Press.
- Taylor, W. L. (1953). "Cloze procedure": a new tool for measuring readability. *Journalism Quarterly*, 30(4), 415–433.
- Thorne, J.; Vlachos, A.; Christodoulopoulos, C.; Mittal, A. (2018). FEVER: a large-scale dataset for fact extraction and verification. *NAACL-HLT 2018*.
- Törnberg, P. (2023). ChatGPT-4 outperforms experts and crowd workers in annotating political Twitter messages with zero-shot learning. arXiv:2304.06588.
- Tversky, A.; Kahneman, D. (1974). Judgment under uncertainty: heuristics and biases. *Science*, 185(4157), 1124–1131.
- Wei, J. et al. (2022). Chain-of-thought prompting elicits reasoning in large language models. *NeurIPS 2022*.
- Willard, B. T.; Louf, R. (2023). Efficient guided generation for large language models. arXiv:2307.09702.
- Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *JASA*, 22(158), 209–212.
- Zheng, C.; Zhou, H.; Meng, F.; Zhou, J.; Huang, M. (2024). Large language models are not robust multiple choice selectors. *ICLR 2024*.
- Zhou, D. et al. (2023). Least-to-most prompting enables complex reasoning in large language models. *ICLR 2023*.
