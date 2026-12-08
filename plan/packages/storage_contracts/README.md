# Persistir estado e evidências

[Índice](../../README.md) · [Caminhos e operação](../../operations/pipeline_admin/README.md)

O membro `cade-core` implementa o acesso ao catálogo usado por `cade-pipeline` e `cade-enrichment`. Usar SQLite local com chaves estrangeiras habilitadas, transações curtas e um escritor por vez. O catálogo guarda identidades, relações, tentativas e caminhos relativos aos artefatos duráveis. Os arquivos guardam bytes do portal, texto, manifestos e exportações. Manter o esquema com migrações SQL numeradas aplicadas sob a trava da instalação.

| Registro | Identidade e conteúdo |
| --- | --- |
| Observação de coleta | Fonte, tipo, janela e chave externa. Guardar páginas confirmadas e estado de cobertura. |
| Processo e inventário | Número normalizado identifica o processo. Cada inventário registra instante, fonte, andamentos e estado de cobertura. |
| Peça e versão | Processo e SEI identificam a peça. A versão vincula conteúdo por SHA-256 e metadados relevantes. O acesso e as ausências ficam no inventário da observação. |
| Leitura | Hash do original e perfil de leitura identificam a entrada. A saída inclui hash do texto e localização por página, bloco ou membro. |
| Fato, evidência e pendência | Identificar processo, campo, versão da regra ou revisão, estado informacional e trecho literal da leitura. Vincular as versões efetivas de cada prova. |
| Entrega | Produto, versão e manifesto. O ponteiro por produto só referencia uma versão auditada. |

## Retomada

Consultar a chave lógica antes do I/O. Depois de validar e promover o arquivo, gravar a referência e o checkpoint em uma mesma transação. Uma interrupção antes do commit pode deixar um arquivo órfão, reutilizável pela assinatura quando for novamente validado. Um commit implica que o arquivo referenciado já foi promovido. Repetir a execução deve preservar as chaves existentes e confirmar apenas as pendências.

Assinar resultados reaproveitáveis com hash da entrada, contrato, versão do algoritmo e parâmetros semânticos. Uma regra nova reavalia os casos afetados. Mudanças de diretório ou de nível de log se aplicam à instalação e mantêm a identidade do resultado. O acervo, as leituras citadas e o catálogo integram o backup. O cache pode ser reconstruído a partir dos objetos duráveis.

Publicar arquivos em um diretório versionado. Conferir chaves, hashes e citações antes de trocar o ponteiro transacional. Manter a versão vigente disponível durante o preparo da candidata. [Contrato publicado](../../stages/dataset_publication/README.md)
