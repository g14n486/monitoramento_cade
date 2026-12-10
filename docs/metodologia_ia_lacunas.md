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
| Rótulo fechado, com saída explícita de "não há informação", e prova apontada por sentença | Verificação de fatos: classificar uma afirmação como sustentada, refutada ou sem informação suficiente, apontando as sentenças de prova (Thorne et al., 2018). Até entre os anotadores humanos do FEVER a concordância foi κ de Fleiss = 0,68, um teto realista para a tarefa | consolidada | `blanks.py` (`nao_afirma`), `validation.py` |
| Enunciado com lacunas | Procedimento cloze (Taylor, 1953); enunciados cloze como sonda de modelos de linguagem (Petroni et al., 2019). **Diferença:** aqui o modelo lê um trecho dado, não responde de memória | consolidada (o procedimento) | `cloze_pack.py` (`enunciado`) |
| Lista fechada de categorias, definidas por quem pergunta | Análise de conteúdo com livro de códigos e confiabilidade entre codificadores (Krippendorff, 2018; Artstein & Poesio, 2008); perguntas fechadas em questionários (Schuman & Presser, 1981) | consolidada | `questions/*.py` (opções, dicas e `decided_fields`) |
| Modelo como anotador de categorias definidas | Modelos de linguagem superaram anotadores de multidão na maioria das tarefas testadas, a cerca de um trigésimo do custo (Gilardi et al., 2023), e, em outra tarefa, também especialistas (Törnberg, 2023; versão ampliada em 2024) | forte, mas varia com a tarefa | todo o filler |
| Permitir a abstenção | Avaliações que só premiam acerto incentivam o chute e, com ele, a alucinação (Kalai et al., 2025). **Ressalva** na seção 4: há evidência de que uma opção do tipo "nenhuma das anteriores" piora acurácia e calibração (Kadavath et al., 2022) | forte para a abstenção; a forma de oferecê-la é a medir | `nao_afirma` em toda lacuna; `sem_resposta` não conta como erro na conferência |
| Contexto curto, só os trechos do item | O desempenho cai quando a informação relevante está no meio de contextos longos, em curva em "U" (Liu et al., 2024) | forte | `segments.py`, `item_packs.py` (página ±1, raio 2) |
| Uma pergunta pequena por item | Decompor tarefas melhora o desempenho (Zhou et al., 2023; Khot et al., 2023) | forte | uma variável por pergunta, um pacote por item |
| Saída restrita por esquema (`enum`) | Geração guiada por gramática garante a forma da saída com pouco custo (Willard & Louf, 2023) | consolidada (garante a **forma**, não o conteúdo) | `response_schema` em cada pacote; o runner o repassa |
| Prova verificável, por ID de trecho | Atribuição: exigir fonte citada permite conferir a afirmação e reduz a que não tem sustentação (Bohnet et al., 2022; Gao et al., 2023) | forte | `provas`; `anchors.py` exige que o trecho citado contenha o item |
| Regras, modelo e pessoa combinados | Supervisão fraca: várias fontes ruidosas de rótulo, combinadas e conferidas (Ratner et al., 2017) | consolidada | builder (regras) → filler (modelo) → `promote` (pessoa) |

## 3. Protocolos 1, 2 e 3: uma mudança por vez

O protocolo 1 é o original. Os protocolos 2 e 3 aplicam mudanças que a literatura indica, **uma camada por vez**, para que uma diferença medida entre dois protocolos vizinhos tenha uma única causa. Os três ficam lado a lado (`--protocolo 1|2|3`, padrão 1). A versão do pacote registra o protocolo (`3/p2` e `3/p3` para o rito; `1/p2` e `1/p3` para as perguntas por item), então as respostas ficam separadas na base e podem ser comparadas nos mesmos itens.

| Protocolo | Mudança em relação ao anterior | Problema que ataca | Base | Força |
|---|---|---|---|---|
| **2** | **Prova antes da resposta**: a instrução manda escolher os trechos primeiro, e o esquema lista `provas` antes de `answer` | O modelo gera em sequência; quem responde primeiro tende a justificar depois o que já escolheu | Raciocínio antes da resposta melhora tarefas de inferência (Wei et al., 2022); citar e então responder (Gao et al., 2023) | moderada |
| **2** | **Opções embaralhadas por item**, numa ordem fixa derivada do item, com `nao_afirma` sempre por último | Modelos preferem certas posições ou rótulos em múltipla escolha, independentemente do conteúdo | Zheng et al. (2024), com 20 modelos; Pezeshkpour & Hruschka (2024) | forte |
| **3** | **Leitura cega**: os fatos já supostos (`priors`) não são mostrados. No rito, saem o tipo no SEI hoje e o que foi provado antes; a instrução diz que `dados` só situa o documento | Ancoragem: uma hipótese mostrada puxa a resposta para ela. No rito, o caso crítico é a conversão, em que o documento contradiz o estado anterior | Ancoragem em julgamento humano (Tversky & Kahneman, 1974) e em modelos de linguagem (Jones & Steinhardt, 2022); codificação cega à hipótese (Krippendorff, 2018) | moderada para modelos |

Observações:
- **A prova primeiro depende de uma suposição.** Supõe-se que o modelo escreva as propriedades na ordem do esquema. A primeira execução autorizada deve conferir isso na saída bruta. A instrução pede essa ordem de qualquer forma. O ganho também diminui se o modelo já raciocina internamente (`effort` do runner).
- **Embaralhar e pedir a prova primeiro estão juntos no protocolo 2** porque embaralhar não muda o conteúdo da pergunta. Se a comparação 1 × 2 mostrar diferença, separá-las é um passo seguinte.
- **A leitura cega pode piorar** se o contexto anterior ajudava. Por isso ela é a última camada: a comparação 2 × 3 isola o efeito dela.
- **`nao_afirma` fica fixo no fim** porque é uma saída de natureza diferente. Mantê-lo sempre no mesmo lugar o torna fácil de achar. O custo é que um eventual viés pela última posição recai só sobre ele, e esse viés aparece nas medidas de abstenção.
- A pergunta `conferencia` já seguia o princípio da leitura cega: o pacote não mostra o que a regra concluiu, para que a leitura seja independente.

## 4. O que a teoria **não** garante

1. **A conferência em código verifica coerência, não verdade.** Ela confere a opção válida, o trecho existente e o item contido no trecho. Uma resposta coerente e errada passa.
2. **O recall depende do seletor de trechos.** Se a prova está num trecho que o código não selecionou (por exemplo, "a consultoria" sem o nome), ou se nenhum trecho foi achado e o pacote nem foi gerado, o fato se perde sem aviso. Por isso o gabarito é sorteado entre **todos os itens elegíveis**, inclusive os que ficaram sem pacote por falta de trecho ou de texto, e `score-gold` dá dois recalls (seção 5).
3. **A forma da abstenção é uma questão aberta.** Abster-se deve ser permitido (Kalai et al., 2025), mas Kadavath et al. (2022) observaram que trocar uma opção por "nenhuma das anteriores" piorou a acurácia e a calibração dos modelos deles. `nao_afirma` não substitui uma opção (é acrescentado), mas o risco é parecido. As medidas `abstencoes_indevidas` e `fatos_sem_base` dizem de que lado o modelo erra.
4. **As opções embutem uma teoria do domínio.** Categorias mal definidas forçam encaixes. A literatura de análise de conteúdo recomenda definições com exemplos de inclusão e exclusão por categoria. Hoje há só uma dica por lacuna. Os exemplos devem sair do gabarito (seção 5), não ser inventados.
5. **Concordância alta entre modelos não prova acerto.** Dois modelos podem compartilhar o mesmo erro.
6. **Os resultados citados são de outros dados.** Valem como hipótese de trabalho até a medição neste corpus.

## 5. Como validar

### Procedimento

1. **Exportar os protocolos** para os mesmos itens:
   ```bash
   for p in 1 2 3; do
     uv run case-timeline-ai-filler export-packs --variable rito --formato lacunas --protocolo $p --output var/ai/rito.p$p.jsonl
   done
   ```
2. **Responder com um ou dois modelos** (`case-timeline-ai-runner`) e importar. Isso depende da autorização do dono do projeto. Na primeira execução, confira na saída bruta se `provas` vem antes de `answer` nos protocolos 2 e 3.
3. **Concordância** entre modelos e protocolos, sem pessoa:
   ```bash
   uv run case-timeline-ai-filler agreement --variable rito
   ```
   As divergências listadas são os primeiros itens a conferir.
4. **Gabarito cego.** O `gold-template` sorteia uma amostra fixa entre todos os itens elegíveis: os pacotes e os itens sem pacote por falta de trecho ou de texto.
   ```bash
   uv run case-timeline-ai-filler gold-template --variable rito --formato lacunas --amostra 60 --semente 1 --output validacao/gabarito_rito.csv
   ```
   - Para cada linha, uma pessoa abre o documento (`fonte` = `protocol:N`, mais a chave do item) e responde só os campos que a pergunta decide, listados na coluna `campos`. Por exemplo `rito=ordinario`, ou `parte=Empresa A S.A.|papel=principal`, ou `sem_fato`. Maiúsculas, acentos e espaços não contam.
   - A resposta dos modelos **não aparece** no arquivo: quem vê a resposta tende a confirmá-la.
   - Se duas pessoas preencherem cópias, a concordância entre os dois gabaritos dá a confiabilidade humana, o teto do que se pode esperar do modelo.
   - **Guarde o gabarito no git** (por exemplo, numa pasta `validacao/`), e não em `var/`. Rótulos humanos são tão caros de refazer quanto as decisões do dicionário.
5. **Pontuar:**
   ```bash
   uv run case-timeline-ai-filler score-gold --variable rito --gabarito validacao/gabarito_rito.csv
   ```

### O que se compara

Só os campos que as escolhas do modelo decidem (`decided_fields` de cada pergunta). O resto da linha é fixado pelo item, como o código CNAE, a OAB ou a entidade, e só traria divergências de grafia.

| Pergunta | Campos comparados |
|---|---|
| `rito` | `rito` |
| `cnae_dono` | `parte`, `papel` |
| `consultoria_papel` | `papel`, `parte` |
| `escritorio_assinatura` | `parte`, `escritorio` |
| `dicionario_termo` | `campo` (`apelido` ou `dominio`) |

### Métricas

| Medida | O que diz | Leitura |
|---|---|---|
| `acuracia` e `acuracia_ic95` | proporção de respostas iguais ao gabarito nos itens que o produtor respondeu, com intervalo de Wilson a 95% (Wilson, 1927), adequado a amostras pequenas e taxas perto de 0 ou 1 | um intervalo largo indica amostra pequena demais para concluir |
| `precisao_dos_fatos` | dos fatos que o modelo deu, quantos estão certos | o que interessa para **usar** a resposta |
| `recall_dos_fatos` | dos fatos do gabarito **nos itens respondidos**, quantos o modelo deu certo | a qualidade da leitura |
| `recall_dos_fatos_no_gabarito` | o mesmo sobre **todo** o gabarito, inclusive itens sem pacote | o que interessa para **cobrir** o corpus; a diferença para o anterior é a perda causada pelo seletor de trechos |
| `fatos_sem_base` | fato dado onde o gabarito diz `sem_fato` | **o erro mais grave**: é a alucinação no sentido prático |
| `fatos_trocados` | fato dado, mas outro | erro de leitura ou de categoria |
| `abstencoes_indevidas` | `sem_fato` onde havia fato | custo da cautela; aponta trechos ruins ou opções mal definidas |
| `concordancia` e `kappa` (`agreement`) | acordo entre dois produtores; o kappa de Cohen desconta o acaso (Cohen, 1960) | a escala usual (acima de 0,8 "quase perfeito", de 0,6 a 0,8 "substancial") é de Landis & Koch (1977). Os próprios autores a apresentaram como opinião, sem demonstração; use-a só como referência (Artstein & Poesio, 2008) |
| `comparacoes_pareadas` (`score-gold`) | teste exato de McNemar entre dois produtores nos mesmos itens: só contam os itens em que apenas um acerta (McNemar, 1947). É o teste com erro do tipo I baixo quando cada sistema roda uma vez (Dietterich, 1998) | p < 0,05 indica diferença dificilmente atribuível ao acaso; com poucos itens discordantes, não se conclui nada |

### Tamanho da amostra

Intervalo de Wilson a 95%, calculado por `gold_scores.wilson_interval`:

| Itens no gabarito | acurácia 0,80 | acurácia 0,95 |
|---|---|---|
| 30 | 0,63 a 0,91 | 0,79 a 0,98 |
| 60 | 0,68 a 0,88 | 0,86 a 0,98 |
| 100 | 0,71 a 0,87 | 0,89 a 0,98 |
| 200 | 0,74 a 0,85 | 0,91 a 0,97 |

Com 60 itens, dá para separar "acerta 80%" de "acerta 95%", mas não 85% de 90%. Comparações entre protocolos pedem mais itens, porque só os itens discordantes contam no McNemar.

### Critérios de decisão sugeridos

Os limites abaixo são do projeto e devem ser fixados **antes** de olhar os resultados.

- **Adotar um protocolo novo** como padrão de uma pergunta se, contra o anterior, `fatos_sem_base` não aumentar e a acurácia não for significativamente menor (McNemar).
- **Usar uma pergunta em escala** (por exemplo, em todos os CNAEs sem dono) só se o limite inferior do IC 95% da `precisao_dos_fatos` estiver acima de um patamar escolhido (por exemplo, 0,9), e mantendo a confirmação humana.
- **Rever o seletor de trechos ou as opções** se `recall_dos_fatos_no_gabarito` ficar bem abaixo de `recall_dos_fatos` (o seletor perde fatos) ou se as `abstencoes_indevidas` forem altas.

## 6. Próximos passos que dependem da medição

- **Definições e exemplos por opção** (livro de códigos), tirados dos itens do gabarito em que modelo e pessoa divergiram.
- **Dois modelos com adjudicação:** onde concordam, confiança alta; onde divergem, revisão humana primeiro. Dobra o custo em tokens.
- **Classificador próprio** treinado com as respostas confirmadas, se o volume justificar: custo quase zero por item depois do treino.

## Referências

Conferidas em 10/12/2026 contra a ACL Anthology, o arXiv, os anais das conferências e os registros das editoras (PubMed, Springer, SAGE). Os livros de Krippendorff e de Schuman & Presser não foram conferidos online.

- Artstein, R.; Poesio, M. (2008). Inter-coder agreement for computational linguistics. *Computational Linguistics*, 34(4), 555–596. doi:10.1162/coli.07-034-R2.
- Bohnet, B.; Tran, V. Q.; Verga, P. et al. (2022). Attributed question answering: evaluation and modeling for attributed large language models. arXiv:2212.08037.
- Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 37–46. doi:10.1177/001316446002000104.
- Dietterich, T. G. (1998). Approximate statistical tests for comparing supervised classification learning algorithms. *Neural Computation*, 10(7), 1895–1923. doi:10.1162/089976698300017197.
- Gao, T.; Yen, H.; Yu, J.; Chen, D. (2023). Enabling large language models to generate text with citations. *EMNLP 2023*, 6465–6488. doi:10.18653/v1/2023.emnlp-main.398.
- Gilardi, F.; Alizadeh, M.; Kubli, M. (2023). ChatGPT outperforms crowd workers for text-annotation tasks. *PNAS*, 120(30), e2305016120. doi:10.1073/pnas.2305016120.
- Jones, E.; Steinhardt, J. (2022). Capturing failures of large language models via human cognitive biases. *NeurIPS 2022* (Advances in Neural Information Processing Systems 35). arXiv:2202.12299.
- Kadavath, S. et al. (2022). Language models (mostly) know what they know. arXiv:2207.05221.
- Kalai, A. T.; Nachum, O.; Vempala, S. S.; Zhang, E. (2025). Why language models hallucinate. arXiv:2509.04664.
- Khot, T. et al. (2023). Decomposed prompting: a modular approach for solving complex tasks. *ICLR 2023*. arXiv:2210.02406.
- Krippendorff, K. (2018). *Content analysis: an introduction to its methodology*. 4. ed. SAGE.
- Landis, J. R.; Koch, G. G. (1977). The measurement of observer agreement for categorical data. *Biometrics*, 33(1), 159–174.
- Liu, N. F.; Lin, K.; Hewitt, J.; Paranjape, A.; Bevilacqua, M.; Petroni, F.; Liang, P. (2024). Lost in the middle: how language models use long contexts. *TACL*, 12, 157–173. doi:10.1162/tacl_a_00638.
- McNemar, Q. (1947). Note on the sampling error of the difference between correlated proportions or percentages. *Psychometrika*, 12(2), 153–157. doi:10.1007/BF02295996.
- Petroni, F. et al. (2019). Language models as knowledge bases? *EMNLP-IJCNLP 2019*, 2463–2473. doi:10.18653/v1/D19-1250.
- Pezeshkpour, P.; Hruschka, E. (2024). Large language models sensitivity to the order of options in multiple-choice questions. *Findings of NAACL 2024*, 2006–2017. doi:10.18653/v1/2024.findings-naacl.130.
- Ratner, A.; Bach, S.; Ehrenberg, H.; Fries, J.; Wu, S.; Ré, C. (2017). Snorkel: rapid training data creation with weak supervision. *PVLDB*, 11(3), 269–282. doi:10.14778/3157794.3157797.
- Schuman, H.; Presser, S. (1981). *Questions and answers in attitude surveys*. Academic Press.
- Taylor, W. L. (1953). "Cloze procedure": a new tool for measuring readability. *Journalism Quarterly*, 30(4), 415–433. doi:10.1177/107769905303000401.
- Thorne, J.; Vlachos, A.; Christodoulopoulos, C.; Mittal, A. (2018). FEVER: a large-scale dataset for fact extraction and verification. *NAACL-HLT 2018*, 809–819. ACL Anthology N18-1074.
- Törnberg, P. (2023). ChatGPT-4 outperforms experts and crowd workers in annotating political Twitter messages with zero-shot learning. arXiv:2304.06588. Versão ampliada: Large language models outperform expert coders and supervised classifiers at annotating political social media messages. *Social Science Computer Review* (2024). doi:10.1177/08944393241286471.
- Tversky, A.; Kahneman, D. (1974). Judgment under uncertainty: heuristics and biases. *Science*, 185(4157), 1124–1131. doi:10.1126/science.185.4157.1124.
- Wei, J. et al. (2022). Chain-of-thought prompting elicits reasoning in large language models. *NeurIPS 2022*. arXiv:2201.11903.
- Willard, B. T.; Louf, R. (2023). Efficient guided generation for large language models. arXiv:2307.09702.
- Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *JASA*, 22(158), 209–212. doi:10.1080/01621459.1927.10502953.
- Zheng, C.; Zhou, H.; Meng, F.; Zhou, J.; Huang, M. (2024). Large language models are not robust multiple choice selectors. *ICLR 2024*. arXiv:2309.03882.
- Zhou, D. et al. (2023). Least-to-most prompting enables complex reasoning in large language models. *ICLR 2023*. arXiv:2205.10625.
