[Documentação](README.md) › Tarefa pendente: OCR

# Tarefa pendente: OCR de páginas sem texto

Registrada em 10/12/2026 para outro modelo (ou pessoa) executar depois. **O OCR não foi implementado nem rodado.** Leia também [estagios_da_base.md](estagios_da_base.md) (estágio 2, texto) e [critica_do_projeto.md](critica_do_projeto.md) (seção 3, tabelas e imagens).

## Regra: tudo vem do projeto

O código tem de rodar em qualquer computador com `uv sync --locked --all-packages`. Nada se instala pelo gerenciador de pacotes do sistema, e nenhum programa fora do Python entra sem passar pelo teste [tests/test_external_programs.py](../tests/test_external_programs.py) e pela tabela de programas do [README](../README.md#instalação-e-testes). Por isso o OCR **não** usa `tesseract` (que precisaria ser instalado no sistema, assim como `pytesseract`, `tesserocr` e `ocrmypdf`).

## Dependências já declaradas (em `packages/case-timeline-builder/pyproject.toml`)

| Pacote | Para quê | Verificado em 10/12/2026 |
|---|---|---|
| `pypdfium2` (dependência normal) | transformar a página do PDF em imagem; também pode substituir o `pdftotext` | PDFium dentro da wheel; wheels para Linux, macOS e Windows no `uv.lock` |
| `rapidocr` + `onnxruntime` (extra `ocr`) | ler a imagem | wheels para os três sistemas; o modelo padrão (PP-OCRv6 small, "multi") vem **dentro da wheel** e lista `pt` entre as línguas; cerca de 300 MB com opencv e onnxruntime |

Instalar o extra: `uv sync --locked --all-packages --extra ocr`. Só a importação foi conferida; nenhuma imagem foi lida.

**Cuidado com download escondido:** o `rapidocr` baixa da internet (modelscope) qualquer modelo que não seja o embutido. O código deve apontar os caminhos dos modelos que vêm na wheel (`rapidocr/models/*.onnx`) e falhar com mensagem clara se faltarem, nunca baixar na primeira execução.

## O que já se sabe da base real (medido em 10/12/2026)

- `case_timeline_documents.text_status`: 524 `ok`, 23 `formato_nao_suportado` (zip, rar, planilha, áudio), 1.024 `nao_lido` (fora do escopo de leitura por perfil). **Nenhum** `sem_camada_de_texto` hoje.
- Ou seja, o OCR não destrava documentos inteiros já coletados. Ele serve a: (1) **páginas** digitalizadas dentro de PDFs que têm texto em outras páginas; (2) documentos futuros escaneados; (3) imagens dentro dos zip e rar, quando forem abertos (tarefa à parte, ver a crítica).
- Dos 191 PDFs lidos, 5 têm página em branco no meio. Até 10/12/2026 essas páginas eram descartadas e a numeração das seguintes ficava deslocada; agora ficam vazias, com o número certo (`pages_of` em `extraction/document_text.py`). São exatamente as páginas candidatas a OCR.
- A primeira medida, antes de qualquer código: quantas páginas `ok` têm menos de ~50 caracteres. Isso diz o tamanho real do ganho.
- **Medido em 14/12/2026** (10 processos, 723 documentos `ok`): 70 de 3.813 páginas (1,8%) têm menos de 50 caracteres, em 15 documentos, todos PDF. 49 delas estão num único anexo de 80 páginas do PA de cartel de 2016 (08700.004455/2016-94, documento 0225880); as outras 21 estão espalhadas em anexos, procurações e petições de 2021 a 2026. Há ainda 2 documentos inteiros `sem_camada_de_texto`. Por tipo: anexo 60, procuração 8, petição 2. Nenhuma é decisão, voto ou certidão: hoje o OCR não destrava desfecho nem rito. Vale quando chegarem os processos de 2014 a 2016 completos.

## Desenho proposto (respeitar o que já existe)

1. **Onde:** `packages/case-timeline-builder/src/case_timeline_builder/extraction/document_text.py`. O texto fica em `var/data/textos/<sha256>.<hash do extrator>.json` (`extraction/text_store.py`), e o extrator (programa, versão, opções) é gravado em cada documento (`text_extractor`).
2. **Por página, não por documento:** cada página com texto abaixo de um limite é renderizada pelo `pypdfium2` (300 dpi) e lida pelo `rapidocr` com os modelos embutidos.
3. **Proveniência:** o extrator passa a nomear o OCR e as versões (ex.: `...; ocr: rapidocr 3.10.1 PP-OCRv6 small 300dpi`). Isso muda a chave do cache, o que é o comportamento certo: o texto é refeito uma vez.
4. **Marcar o que veio de OCR:** guardar quais páginas vieram de OCR (no JSON do cache e numa coluna nova de `case_timeline_documents`, por exemplo `ocr_pages`, com migração de esquema 16 → 17 em `ensure_timeline_tables`: aceitar a 16, acrescentar a coluna com `ALTER TABLE` e gravar 17, com teste; hoje ali só há a recusa de outra versão).
5. **Conferência e alertas:** um valor lido de página de OCR aparece como sinal na conferência automática (`checks/context_checks.py`) ou como código novo em `alerta_tipo` (`texto_de_ocr`, severidade baixa), para os agentes de auditoria.
6. **Sem o extra instalado:** o build não pode falhar nem fingir. Se `rapidocr` não importar, a página continua vazia e o extrator não menciona OCR.
7. **Custo:** OCR é lento (segundos por página). Só páginas vazias, só documentos de tipos lidos pelo perfil, e o cache por sha256 garante que roda uma vez. Medir o tempo antes e depois e anotar em [estagios_da_base.md](estagios_da_base.md).

## Testes a escrever (test-first, padrão do projeto: `unittest`, `tools/check.sh`)

- Página com texto não passa por OCR; página vazia passa.
- O extrator gravado nomeia o OCR só quando ele foi usado; sem o extra, nada muda.
- Nenhum download: com a rede indisponível, o OCR roda com os modelos da wheel.
- Migração 16 → 17 mantém as linhas.
- Teste com OCR real é pulado quando o extra não está instalado (`skipUnless(importlib.util.find_spec("rapidocr"))`) e usa uma imagem pequena gerada no próprio teste, nunca um documento da base.

## Tarefa vizinha: trocar o `pdftotext` pelo `pypdfium2`

O `pdftotext` é hoje o único programa do sistema que a leitura de texto chama (`cade-text`, `document_text.py`) (dívida registrada no [README](../README.md#instalação-e-testes)). Trocar muda o texto de todos os PDFs: as tabelas de CNAE (Oi e Paggo, Seara) dependem do `-layout`. Antes de trocar, medir numa cópia: os eventos das regras de texto (comparar com a linha de base), as observações, os CNAEs com dono e as participações. Só trocar se nada se perder.

## Regras do projeto que valem aqui

- Não commitar sem o dono pedir; não mexer em `fix_missing_closing_parenthesis_syntaxerror.html`.
- Antes de rodar o build na base real `var/data/cade.sqlite3`: cópia de segurança em `var/backups/` e ensaio numa cópia (config com caminhos **absolutos**: `[paths]` é relativo ao arquivo de configuração).
- Nenhum texto de documento vai a serviço externo; OCR local não envia nada.
