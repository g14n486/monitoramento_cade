[Documentação](../README.md) › [case-timeline-builder](README.md) › Amostras reais e fixtures

# Amostras reais e fixtures

- `real_samples` em cada gatilho (`packages/case-timeline-builder/src/case_timeline_builder/triggers/`): textos curtos vistos no portal, já anonimizados. São o que torna o gatilho `observado`.
- `packages/case-timeline-builder/tests/fixtures/case_timeline/ac_ordinario_real.json`: processo 08700.003978/2026-95 (AC ordinário) inteiro, com pessoas anonimizadas. Alimenta `RealCaseTests`.

## Casos reais travados

`packages/case-timeline-builder/tests/test_case_timeline_real_cases.py` confere, contra a base local, a cronologia dos seis processos coletados (PP→IA→PA, PP→IA, rito e complexidade do AC, AC sumário sem conversão, PP arquivado). Ele pula quando a base não existe e só vale depois de um `build` recente. Para travar um caso de forma portátil, exporte-o como fixture (abaixo).

## Fixture de outro processo

```bash
uv run sei-collector collect 08700.NNNNNN/AAAA-DD
uv run python tools/export_case_fixture.py config.toml 08700NNNNNNAAAADD packages/case-timeline-builder/tests/fixtures/case_timeline/<nome>.json
```

O exportador troca e-mails por `pessoa-N@exemplo.adv.br`, nomes de usuários externos por `Pessoa Exemplo N` e o login do signatário por `usuario.exemplo`. **Revise antes de commitar**: nomes de empresas em títulos e a lista de interessados são públicos; qualquer outra pessoa citada em texto livre deve ser trocada à mão.

## Promover um gatilho de hipótese a observado

1. Obtenha um processo em que o fenômeno ocorre.
2. Copie o texto do título ou andamento, anonimizado, para `real=(...)` do gatilho.
3. `tools/check.sh` confere que a amostra casa e que não há e-mail pessoal.
4. `uv run case-timeline-builder docs` regenera [triggers.md](triggers.md).

## Que processos coletar a seguir

| Processo | Promove |
|---|---|
| AC sumário | `case_type.ato_concentracao_sumario` |
| AC com conversão ou complexidade | `document_title.despacho_conversao`, `document_title.despacho_complexidade` |
| IA, PP e PA | `case_type.*` de conduta, `document_title.despacho_instauracao`, `representacao`, `denuncia`, `defesa` |
| anexação, desanexação, arquivamento, relacionamento | os `movement.*` hipotéticos |
| julgamento no Tribunal | `acordao`, `voto`, `ata`, `acordo_controle_concentracoes`, `termo_compromisso_cessacao` |
