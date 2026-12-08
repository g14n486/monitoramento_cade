# Capturar peças

[Índice](../../README.md) · [Descoberta](case_discovery.md) · [Leitura de documentos](../document_reading/README.md)

A captura é a segunda parte de `cade-monitor collect`. Ler processos já descobertos e abrir o link público de cada processo no SEI, historicamente identificado pela ação `md_pesq_processo_exibir`. Se o link salvo deixar de funcionar, procurar o número exato no formulário público e guardar o novo link confirmado. Para as peças, seguir os links públicos expostos no inventário, incluindo a rota `md_pesq_documento_consulta_externa.php` quando oferecida. Resolver URLs relativas contra a página de origem.

| Onde | O que salvar |
| --- | --- |
| Página pública do processo | Número, URL, instante da consulta, protocolos, andamentos com data, unidade e texto, e inventário observado. |
| Linha da peça no inventário | Número SEI, título literal, data, unidade, URL pública disponível e indicação de acesso. |
| Resposta pública da peça | Bytes originais, formato detectado, tamanho, SHA-256 e referência à observação. Guardar formulário, parecer, despacho, voto, procuração, edital ou anexo com o tipo que a fonte informar. |

## Reutilização e frescor

Repetir a mesma observação retoma páginas e peças pendentes. Em observação nova, reutilizar inventários completos dentro de `inventory_max_age_hours` e conservar a data real do último inventário. Processos novos, inventários incompletos ou vencidos e revisitas explícitas entram na coleta. Comparar o inventário e baixar peças novas ou alteradas. Uma revisita dirigida pode pedir revalidação dos bytes mesmo sob o mesmo SEI e título. Uma mudança de conteúdo produz nova versão e reabre fatos que citavam a versão anterior.

Enviar cada download para um `.part` em área temporária, verificar tamanho, tipo e hash, promover o arquivo ao acervo e confirmar o vínculo no SQLite. Se a rodada cair após salvar a primeira peça, a retomada aproveita a peça confirmada e busca as demais. Restrições, ausência observada em inventário completo, falha de transferência e formato sem leitura têm estados próprios. Inventário incompleto mantém a ausência como indeterminada. [Persistência](../../packages/storage_contracts/README.md) · [Política de acesso](case_discovery.md#acesso-automatizado)
