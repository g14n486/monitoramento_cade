# Operar e recuperar o pipeline

[Índice](../../README.md) · [Configuração editável](../../config.toml) · [Persistência](../../packages/storage_contracts/README.md)

## Caminhos de cada instalação

O comando recebe `--config` e resolve caminhos relativos a partir do arquivo TOML. Aceitar caminhos absolutos do sistema em que o Python estiver rodando. Validar as quatro raízes, permissões e espaço antes do início. As raízes devem ser distintas e ficar fora umas das outras para que a limpeza nunca alcance o acervo. As quatro podem residir fora do checkout.

| Área | Conteúdo | Ciclo de vida |
| --- | --- | --- |
| `paths.data` | SQLite local em `catalog.sqlite3`, HTML de origem, originais por SHA-256, textos citáveis, decisões de revisão e versões exportadas. | Durável. Incluir catálogo e arquivos referenciados no mesmo corte de backup. Testar restauração pelo manifesto. |
| `paths.cache` | Intermediários reconstruíveis, como páginas renderizadas e leituras ainda sem referência publicada. Organizar por etapa e assinatura. | Expirar em 7 dias por padrão e reconstruir após perda. Chavear pelo hash da entrada, versão da etapa e parâmetros relevantes. |
| `paths.logs` | Um `.log` UTF-8 em JSON Lines por comando e tentativa, em `<run_id>/<command>-<attempt_id>.log`. | Reter por 30 dias por padrão. Escrever o resumo no terminal e manter cobertura e decisões no catálogo. |
| `paths.temp` | `<run_id>/<attempt_id>/` com downloads `.part`, arquivos de trabalho e extrações intermediárias. | Remover os arquivos da tentativa concluída. Expirar abandonados há 2 dias por padrão, checando se a tentativa segue ativa. |

Promover arquivos com renomeação no mesmo volume. Se `temp` estiver em outro volume, copiar e verificar para uma área transitória no sistema de arquivos de destino antes da renomeação. Registrar no catálogo apenas destinos já verificados. Limpar áreas transitórias sem referência após confirmar que nenhuma execução as usa.

## Diagnóstico por rodada

Registrar timestamp UTC, nível, `run_id`, `attempt_id`, comando e evento. Para coleta, incluir host, status HTTP, duração, decisão de cache, código de motivo e próximo horário permitido quando houver. Acrescentar número de processo, SEI, página ou versão quando esses valores identificarem a unidade afetada. O resumo conta observados, novos, reaproveitados, restritos e pendentes por motivo. O catálogo guarda a pausa do host, checkpoints, observações e a versão vigente.

Registrar URLs sanitizadas e excluir cookies, tokens, cabeçalhos de autenticação e corpos de resposta dos logs. Os originais públicos usados como evidência ficam em `data`. Respostas de bloqueio são diagnosticadas por status e motivo.

## Recuperação

| Sintoma | Ação prevista |
| --- | --- |
| Falha em página intermediária | Retomar `collect` com os mesmos argumentos. O catálogo identifica o primeiro trecho pendente. |
| `429` ou bloqueio | Aguardar o prazo registrado ou a liberação do operador, conforme a [política de acesso](case_discovery.md#acesso-automatizado). |
| Falta de arquivos no cache | Reexecutar `process` a partir dos originais confirmados. |
| Candidata com erro ou publicação interrompida | Corrigir a entrada e repetir `publish`. A versão vigente só muda quando os arquivos e as validações estiverem confirmados. |

Uma trava por instalação impede dois escritores de acessarem simultaneamente o catálogo SQLite local. Os comandos distinguem sucesso, pendência recuperável e erro de configuração por códigos de saída documentados na implementação.
