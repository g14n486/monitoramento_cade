# Tarefa pendente: OCR de páginas sem texto

Registrada em 10/12/2026 para outro modelo (ou pessoa) executar depois. **Nada aqui foi implementado nem rodado.** Leia também [estagios_da_base.md](estagios_da_base.md) (estágio 2, texto) e [critica_do_projeto.md](critica_do_projeto.md) (seção 3, tabelas e imagens).

## Pré-requisito (feito pelo dono do projeto, precisa de senha)

```bash
sudo pacman -S --needed tesseract tesseract-data-por tesseract-data-eng
tesseract --version          # conferir: 5.x
tesseract --list-langs       # conferir: por e eng
```

`pdftoppm` (poppler 26.11.0) já está instalado e converte a página do PDF em imagem.

## O que já se sabe da base real (medido em 10/12/2026)

- `case_timeline_documents.text_status`: 524 `ok`, 23 `unsupported_format` (zip, rar, planilha, áudio), 1.024 `nao_lido` (fora do escopo de leitura por perfil). **Nenhum** `no_text_layer` hoje.
- Ou seja, o OCR não destrava documentos inteiros já coletados. Ele serve a: (1) **páginas** digitalizadas dentro de PDFs que têm texto em outras páginas (hoje viram página vazia, sem aviso); (2) documentos futuros escaneados; (3) imagens dentro dos zip e rar, quando forem abertos (tarefa à parte, ver a crítica).
- A primeira medida a fazer, antes de qualquer código: quantas páginas `ok` têm menos de ~50 caracteres. Isso diz o tamanho real do ganho.

## Desenho proposto (respeitar o que já existe)

1. **Onde:** `packages/case-timeline-builder/src/case_timeline_builder/extraction/document_text.py`. Hoje `pdftotext -layout` lê o PDF; o cache fica em `var/cache/text/<sha256>.<hash do extrator>.json`, e o extrator (programa, versão, opções) é gravado em cada documento (`text_extractor`).
2. **Por página, não por documento:** depois do `pdftotext`, cada página com texto abaixo de um limite é rasterizada (`pdftoppm -r 300 -f N -l N -png`) e lida com `tesseract <img> - -l por+eng --psm 1`.
3. **Proveniência:** o extrator passa a nomear as duas ferramentas e as versões (ex.: `pdftotext 26.11.0 -enc UTF-8 -layout; ocr: tesseract 5.5.5 por+eng psm1 300dpi`). Isso muda a chave do cache, o que é o comportamento certo: o texto é refeito uma vez.
4. **Marcar o que veio de OCR:** uma página lida por OCR não tem a mesma confiança. Guardar quais páginas vieram de OCR (no JSON do cache e numa coluna nova de `case_timeline_documents`, por exemplo `ocr_pages`, com migração de esquema 14 → 15 e teste de migração, no padrão de `_add_version_14_columns`).
5. **Conferência e alertas:** um valor lido de página de OCR deve aparecer como sinal na conferência automática (`checks/context_checks.py`) ou como código novo em `alerta_tipo` (`texto_de_ocr`, severidade baixa), para os agentes de auditoria.
6. **Sem OCR instalado:** o build não pode falhar nem fingir. Se `tesseract` não existir, a página continua vazia e o extrator não menciona OCR (mesma regra de hoje para `pdftotext`: identidade vem de `tesseract --version`, com `@cache`).
7. **Custo:** OCR é lento (segundos por página). Só páginas vazias, só documentos de tipos lidos pelo perfil, e o cache por sha256 garante que roda uma vez. Medir o tempo antes e depois e anotar em `estagios_da_base.md`.

## Testes a escrever (test-first, padrão do projeto: `unittest`, `tools/check.sh`)

- Página com texto não passa por OCR; página vazia passa.
- O extrator gravado nomeia o OCR só quando ele foi usado; sem `tesseract`, nada muda.
- Cache de outro extrator não é reaproveitado (já existe teste igual para o `pdftotext`).
- Migração 14 → 15 mantém as linhas.
- Teste com OCR real deve ser pulado (`skipUnless(shutil.which("tesseract"))`) e usar um PNG pequeno gerado no próprio teste, nunca um documento da base.

## Regras do projeto que valem aqui

- Não commitar sem o dono pedir; não mexer em `fix_missing_closing_parenthesis_syntaxerror.html`.
- Antes de rodar o build na base real `var/data/cade.sqlite3`: cópia de segurança em `var/backups/` e ensaio numa cópia (config com caminhos **absolutos**: `[paths]` é relativo ao arquivo de configuração).
- A base real ainda está na versão 13 do construtor e 4 da IA; o código está na 14 e na 5 (aplicar está pendente de autorização do dono).
- Nenhum texto de documento vai a serviço externo; OCR local não envia nada.
