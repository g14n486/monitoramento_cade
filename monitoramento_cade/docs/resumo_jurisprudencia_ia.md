[Documentação](README.md) › [case-timeline-ai-filler](case-timeline-ai-filler/README.md) › Indícios de jurisprudência

# Resumo: indícios de jurisprudência e a etapa de IA com o modelo mais barato

Estado em 10/12/2026 (schema 11 da linha do tempo, 400 testes). Detalhes: [case-timeline-ai-filler/README.md](case-timeline-ai-filler/README.md), [dashboard_data_model.md](dashboard_data_model.md), [architecture.md](architecture.md).

## 1. A ideia: o programa prepara, o modelo só lê e classifica

Para saber se um processo citado funciona como jurisprudência, o modelo não deveria contar, procurar nem adivinhar. O código faz isso antes e entrega, para cada citação, um **dossiê** com três partes:

1. **Sinais calculados por regra**, que entram como contexto e não podem ser citados na resposta: quantas vezes o processo é citado, em quantos e quais documentos, quantas menções estão em nota de rodapé (e em nota de nota técnica), quantas em documentos de decisão, a classe dos dois processos e se coincidem (AC × AC, PA × IA…), se o portal os lista como relacionados, quantos casos da base citam o mesmo processo e a primeira data.
2. **Trechos literais**: a frase de cada menção, o texto da nota de rodapé e a frase do corpo que chama a nota. A ordem põe notas e documentos de decisão primeiro.
3. **Um molde fechado** para preencher:

| Campo | Valores |
|---|---|
| `funcao` | precedente_de_merito, precedente_procedimental, processo_conexo, referencia_factual, indeterminado |
| `materia` | mercado_relevante, efeitos_concorrenciais, remedios_e_acordos, procedimento_e_rito, terceiros_interessados, conduta_investigada, outra |
| `uso` | segue, distingue, apenas_menciona |

Mais o trecho literal e a página. A resposta é conferida em código: cada valor tem de estar na lista, e o trecho tem de estar no dossiê palavra por palavra. Só então vira proposta na base. Uma pessoa a confirma com `promote`.

## 2. O que foi construído

| Camada | Entrega |
|---|---|
| Builder (regras, sem IA) | `extraction/footnotes.py`: separa as notas de rodapé do SEI (chamada `[N]` no corpo, linhas `[N] texto` antes da assinatura). Uma lista numerada que o corpo não chama não passa por nota. |
| | `extraction/values/citation_mentions.py`: **cada** menção a outro processo, com corpo ou nota, a classe pelo rótulo que a antecede ("Ato de Concentração nº", "Processo Administrativo nº", APAC, IA, PP, TCC, Consulta, ou herdada numa enumeração "atos de concentração nº A; nº B") e o trecho literal |
| | notas técnicas, votos, pareceres e despachos decisórios passam a ser lidos em todo perfil de caso (é onde a autoridade cita precedentes) |
| | tabela `case_timeline_citation_mentions` e view `v_case_timeline_precedent_signals` (schema 11, migração da 10 sem apagar dados) |
| Filler (sem modelo) | `packs/citation_packs.py`: um dossiê por par (citante, citado), variável `jurisprudencia`, incluído em todo `export-packs`; view `v_case_ai_citation_assessments` (leitura do modelo ao lado dos sinais) |
| Runner (novo pacote) | `case-timeline-ai-runner`: chama `claude -p --model claude-haiku-5-5` pelo CLI do Claude Code, na assinatura de quem roda (sem chave de API), sem ferramentas, configurações, MCP nem sessão salva, com saída estruturada derivada do molde. Grava cada resposta assim que chega, com o uso **medido**, e retoma de onde parou. No primeiro erro (por exemplo, o limite diário) para e registra o motivo. |

Correção que o exemplo pedia: a tabela antiga `case_timeline_case_citations` contava "menções" por página, e quase todo documento do SEI é HTML de uma página só. Por isso dizia 1 onde havia várias citações. As contagens novas são por ocorrência.

## 3. O que a base mostra (6 processos)

- **727 menções** a outros processos em 235 pares (citante, citado). 28 estão em nota de rodapé, e 394 têm a classe dita pelo texto.
- Notas de rodapé: 11 das 17 notas técnicas com chamadas `[N]` tiveram as notas extraídas. Nas outras, a extração do texto perdeu as notas, e nada é inventado.
- Dos 235 pares:
  - 105 aparecem em documentos de decisão.
  - 27 aparecem em nota de rodapé, 26 deles em nota de nota técnica, o indício mais forte de jurisprudência.
  - 6 são relacionados pelo portal.
  - 103 são da mesma classe do caso que cita.
  - 11 são citados por mais de um caso da base.
- Classe do processo citado: AC 112, PA 31, IA 7, APAC 4, PP 2, Consulta 1 e desconhecida 78.

## 4. Pacotes enviados ao modelo

`export-packs` sem filtro: **313 pacotes**, ~348 mil tokens estimados de entrada.

| Variável | Pacotes | Tokens estimados |
|---|---|---|
| jurisprudencia | 235 | ~208 mil |
| representadas | 31 | ~91 mil |
| rito | 26 | ~27 mil |
| complexidade | 21 | ~22 mil |

Teste antes da rodada completa, com 4 pacotes:
- Gasto: ~2.800 tokens de entrada e ~600 de saída por pacote, ~US$ 0,0007 por pacote em preço de API equivalente.
- Os dossiês feitos só de listas de números vieram com `answer: null` e o motivo. É o comportamento correto: não há o que ler ali.
- Com `--effort low` a saída caiu ~20%, mas o modelo deixou de classificar um dossiê. O padrão ficou `medium`.

## 5. Resultado da execução completa

(preenchido ao fim da execução, abaixo)

## 6. Limites e próximos passos

- **Indício não é conclusão.** "Precedente" é proposta do modelo, conferida só quanto à forma e ao trecho. Uma pessoa confirma com `case-timeline-ai-filler promote … --reviewer`.
- A classe do processo citado fica desconhecida quando o texto não a rotula (78 pares). Com mais processos coletados, a classe virá da própria base.
- Documentos cujo texto perdeu as notas de rodapé (6 notas técnicas) não dão o sinal de rodapé.
- As respostas antigas em `var/ai/caso_005422_2019.*` são da versão 1 do prompt e ficaram desatualizadas.
- O texto dos documentos (públicos no SEI) foi enviado ao modelo da Anthropic pelo CLI do Claude Code, a pedido do usuário. Os e-mails têm o usuário ocultado.
