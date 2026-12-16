[Documentação](README.md) › Dicionário dinâmico

# Dicionário dinâmico: CSV como fonte, versões na base, sugestões da IA com decisão humana

> **Implementado em 10/12/2026.** O código saiu do `case-timeline-builder` para a biblioteca `cade-dictionaries` em 16/12/2026; os comandos (`case-timeline-builder dict`, `case-ai-packs suggest-terms`) continuam os mesmos.

Estado em 10/12/2026: **implementado** (comandos `dict` do `case-timeline-builder` e `suggest-terms` do `case-ai-packs`). Nada disso foi aplicado à base real nem rodado com modelo; a seção 6 diz o que isso exige.

## 1. O que se quer

O dicionário de terceiros (`dict/escritorios_de_direito.csv` e `dict/consultorias_economicas.csv`) deve melhorar com o uso, sem perder o controle humano:

- **A IA sugere** apelidos, domínios e entidades novas, sempre com a prova (processo, documento, página, trecho).
- **Uma pessoa decide** cada sugestão antes de ela valer na busca.
- **Cada versão fica guardada**, com quem, quando, por quê e o que mudou. O histórico mede a evolução do que o projeto sabe sobre o mercado.
- **O dicionário pode ser reconstruído** se os arquivos ou a base se perderem.

## 2. Desenho (o que foi implementado)

A primeira proposta punha a base como fonte, com sincronização nos dois sentidos. Ela foi trocada por um desenho mais simples, com **uma fonte só**:

| Peça | Onde | Papel |
|---|---|---|
| CSV em `dict/` | arquivos no git | **a única fonte**: o que a busca usa e o que a pessoa edita |
| `dict/sugestoes.csv` | arquivo no git, ao lado dos dicionários | sugestões esperando decisão, com prova, impacto e a decisão (`aceitar`/`rejeitar` → `aceita`/`rejeitada`) |
| `dictionary_versions`, `dictionary_version_files`, `dictionary_changes` | base, tabelas próprias (`dictionary_meta`, versão 1) | cada versão por comando: todos os arquivos em bytes com hash, a impressão digital do build e as mudanças por entidade, com origem `pessoa` ou `ia` |
| histórico do git | commits que tocaram `dict/` | o histórico durável; com um remoto, sobrevive à perda da máquina |

Fluxo:

```
IA responde dicionario_termo ─► suggest-terms ─► dict/sugestoes.csv ─► dict impact (quantas participações cada uma criaria)
                                                         │
                                pessoa escreve aceitar/rejeitar
                                                         ▼
                         dict apply (tudo ou nada, validado) ─► CSV ─► dict version ─► base   (+ git commit pela pessoa)
```

Por que assim:
- **Sem sincronização, não há conflito.** A base só recebe cópias por comando. Ela nunca escreve no CSV, exceto em `dict restore`, que só é feito quando a pessoa pede.
- **Nada da IA vale na busca antes de decisão humana** (era a decisão 1 da proposta, opção a).
- **Rejeitar é lembrado.** O arquivo de sugestões guarda toda decisão, e as remoções versionadas também contam: uma sugestão já feita, um termo presente e um termo removido não são sugeridos de novo.
- **A ligação com o build não muda o esquema.** `dictionary_versions.dictionaries_fingerprint` é o mesmo valor de `case_timeline_builds.dictionaries_hash`.

## 3. Recuperação

| Perdeu | Como recuperar |
|---|---|
| os CSV (apagados ou estragados) | `case-timeline-builder dict restore [--versao N]`: reescreve byte a byte e confere o hash; edições não versionadas só são sobrescritas com `--sobrescrever` |
| a base | `case-timeline-builder dict rebuild-history`: numa base sem versões, cada commit do git que tocou `dict/` vira uma versão (autor, data e mensagem do commit), do mais antigo ao mais novo |
| os dois | o git tem os CSV e as sugestões decididas; sem remoto, não há como recuperar |

`sugestoes.csv` entra nas versões e nos commits, então as decisões também são reconstruídas.

## 4. Comandos

Detalhes em [case-timeline-builder](case-timeline-builder/README.md#versões-do-dicionário-case-timeline-builder-dict) e [case-ai-packs](case-ai-packs/README.md#perguntas-por-lacunas---formato-lacunas-cloze); guia de quem preenche em [dict/README.md](../dict/README.md).

## 5. Críticas que continuam valendo

1. **Apelidos curtos são o maior risco de precisão.** Só a sigla "LCA" responde por 388 participações. A pergunta de descoberta propõe nomes **mais longos** que começam por um termo conhecido, nunca siglas. `dict impact` mostra o efeito antes de aceitar.
2. **O histórico não é o mercado.** Ele mede o que o projeto coletou e leu. A contagem cresce com a coleta sem que o mercado mude.
3. **Uma renomeação aparece como remoção e inclusão.** Fusões e cisões de escritórios não têm ação própria; o motivo fica na mensagem da versão.
4. **Pessoas não têm datas de vínculo.** Uma pessoa que trocou de escritório continua no antigo até alguém a mover. A pergunta de descoberta ainda não sugere pessoas.
5. **`sugestoes.csv` muda a versão do código.** `current_code_version` conta `dict/` como código: depois de `suggest-terms` ou `dict apply`, builds e respostas ficam `code_modified` até o commit.

## 6. Para usar na base real

- As tabelas `dictionary_*` são **novas**, não migram nada. São criadas só por `dict version`, `dict rebuild-history` ou `build --dictionary-version`; `status`, `versions` e `restore` não criam nada. Mesmo assim, faça backup de `var/data/cade.sqlite3` antes, como em toda escrita durável.
- Primeira versão: `uv run case-timeline-builder dict version --autor <nome> --mensagem "versão inicial"`.
- Rodar `dicionario_termo` com modelo sobre o texto das peças é decisão do dono do projeto, como as demais perguntas.
