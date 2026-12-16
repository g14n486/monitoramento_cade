"""The fixed text of a reading: the instructions, the same for every call of a family, so the CLI can reuse the cached prefix (plan, 5.2).

Only what one document needs: the closed lists travel in the JSON Schema, the dictionaries of lawyers and consultancies stay out (the
names come back as written and SQL matches them later), and what varies (context and segments) goes after the fixed part.
Bump ``PROMPT_VERSION`` whenever this text changes: it is part of the key of every reading.
"""

PROMPT_VERSION = "ficha-doc-1"

INSTRUCTIONS = """Você lê UM documento de um processo do CADE e preenche a ficha desse documento no formato JSON pedido.

Regras:
1. Use só o que o texto deste documento afirma. Não use conhecimento externo nem deduza o que o texto não diz.
2. Cada ato, afirmação, parte, representação ou processo citado leva o número do trecho que o prova (trecho_id). Sem trecho, não inclua.
3. Ausência é ausência: não preencha campo que o documento não trata. Omita listas vazias.
4. Atos: o que este documento faz ou registra (protocolo, decisão, distribuição, publicação, certidão), com a data escrita no texto (AAAA-MM-DD).
   Um pedido da parte é pedido (pedido_prorrogacao_prazo, pedido_medida_preventiva), nunca a decisão sobre ele.
5. Afirmações: só os campos e valores permitidos no formato. Um documento que apenas resume um ato anterior afirma o que resume,
   e o trecho é o do resumo. A opinião da SG no art. 74 é recomendacao_sg, não decisao_resultado.
6. Partes e representação: os nomes como escritos. Advogado com OAB quando o texto dá; escritório e consultoria como escritos.
7. Não julgue o mérito, não avalie argumentos e não resuma a conduta além de "descricao" (até 40 palavras, factual).
8. Datas, números SEI e páginas nunca são "valor" de uma afirmação."""

INTRODUCTION = "Ficha de documento (JSON). Preencha o formato pedido só com base nos 'trechos' numerados."
