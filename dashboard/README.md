# Painel do CADE

Painel para consultar processos do CADE, indicadores de mercado e documentos dos processos. Ele lê a **base consolidada**
que o `monitoramento_cade` gera (`consolidado.sqlite3`), onde ela está, sem cópia: um pequeno servidor node abre a base só
para leitura e responde às consultas da tela; o navegador recebe só o que mostra.

## Onde ficam as coisas

```
monitoramento/                       raiz do repositório git
├── monitoramento_cade/              coleta e consolidação: gera a base
│   └── config.toml                  configuração comum: [consolidacao] base e [painel] portas
├── dashboard/                       este painel: lê a base
└── data/                            fora do git
    ├── consolidado.sqlite3          a base consolidada, com as tabelas tela_* que o painel lê
    └── retratos/                    uma cópia de cada base substituída
```

O painel lê a configuração do coletor, `../monitoramento_cade/config.toml`, a mesma do coletor:

```toml
[consolidacao]
base = "../data/consolidado.sqlite3"   # relativo ao config.toml; o case-consolidation grava aqui

[painel]
porta = 4173       # npm start (produção)
porta_dev = 5173   # npm run dev
```

O caminho da base é um só para quem a grava e para quem a lê. Para outra base ou porta sem mudar o arquivo, use o ambiente:
`CONSOLIDADO=/caminho/consolidado.sqlite3 npm run dev` ou `PORT=8080 npm start`.

## Executar

Pré-requisitos: Node.js 22.13 ou mais novo (o `node:sqlite` vem com ele) e npm. Confira com `node --version`.

```bash
npm install
npm run dev
```

Abra **http://localhost:5173** (a `porta_dev`). Mantenha o terminal aberto; para encerrar, **Ctrl+C**. Não use Ctrl+Z: ele
congela o servidor, que continua ocupando a porta sem responder. Se a porta estiver ocupada, o Vite para com erro em vez de
abrir em outra porta: encerre o servidor esquecido (`fg` e Ctrl+C) ou mude `porta_dev`.

## Atualizar os dados

Na raiz do repositório, rode `tools/atualizar_painel.sh`: refaz o builder e a base consolidada (nunca coleta). A base é
trocada de uma vez; o painel percebe a troca e passa a ler a nova na consulta seguinte. Recarregue a página.

## Baixar a base para processar depois

O link **Baixar base consolidada**, no rodapé do menu lateral, entrega o `consolidado.sqlite3` inteiro (também em
`/api/base`). Na máquina onde a base está, basta abrir o arquivo de `[consolidacao] base` com Python, R, DBeaver, sqlite3 ou DuckDB.
O arquivo inteiro inclui as tabelas da consolidação, com logins e e-mails que a tela não mostra.

## Publicar

```bash
npm run build
npm start          # serve dist/ e a API na porta [painel] porta (PORT e CONSOLIDADO mudam porta e base)
```

O painel compilado precisa do servidor (`npm start`): a tela consulta `/api/*`. Não abra `dist/index.html` direto do disco.

### Docker

```bash
docker build -t painel-cade .
docker run --rm -p 4173:4173 -v "$PWD/../../data:/data:ro" painel-cade
```

A base é montada, não copiada para a imagem: uma base nova vale sem reconstruir o contêiner. A imagem não leva o
`config.toml`; ela lê a base de `CONSOLIDADO=/data/consolidado.sqlite3`.

## Resolver problemas comuns

| Problema | O que verificar |
| --- | --- |
| "Base consolidada indisponível" | A base não está onde `[consolidacao] base` (ou `CONSOLIDADO`) diz. Rode `tools/atualizar_painel.sh` na raiz do repositório. |
| "Configuração não encontrada" ou "não define [consolidacao] base" | O `../config.toml` falta ou está sem a seção. Defina `CONSOLIDADO` ou corrija o arquivo. |
| `node:sqlite` não encontrado | Node mais antigo que 22.13. Atualize o Node. |
| "Port 5173 is already in use" | Outro servidor está na porta, talvez um suspenso com Ctrl+Z. Encerre-o (`fg` e Ctrl+C) ou mude `[painel] porta_dev`. |

## Verificação e documentação

```bash
npm test                                            # testes com bases de exemplo em memória
CONSOLIDADO=../../data/consolidado.sqlite3 npm test # também todas as rotas sobre a base real
```

Veja também a [documentação operacional](docs/operation.md), as [premissas do projeto](docs/assumptions.md) e a
[arquitetura e convenções](docs/arquitetura.md).
