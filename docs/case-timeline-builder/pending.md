[Documentação](../README.md) › [case-timeline-builder](README.md) › O que ainda falta verificar

# O que ainda falta verificar

Estado: base com 6 processos coletados (AC ordinário 2026 e 2021, AC sumário 2019, PP, IA, PA). Itens abaixo **não** estão provados.

## Casos que não foram coletados
- 08700.004455/2016-94 (PA de cartel), 08700.001008/2019-26 (APAC), 08700.002393/2014-14 (Consulta) e 08700.006166/2023-59 (TCC apartado): a coleta parou por desafio de acesso do SEI. Os perfis `apac` e `consulta` e todo o fluxo de TCC e medida preventiva seguem como **hipótese**. Rode `tools/collect_reference_cases.sh` quando a fonte liberar.

## Rito
- **Nenhum AC sumário que virou ordinário foi coletado.** A regra `rito_conversao.explicita` é hipótese (só amostra sintética). A derivação por dois ritos adotados diferentes tem teste, mas nenhum caso real a exercitou.
- Há uma coleta por processo: a comparação do tipo cadastral entre coletas ainda não existe (a base não guarda coletas anteriores do tipo).
- O rito adotado vem da ementa e de frases de parecer, despacho, nota técnica e voto; o edital não diz o rito. Outras formas de dizer (ex.: "Procedimento Sumário" só no cabeçalho de anexos) podem escapar.
- Pedido de rito feito em petição posterior das próprias requerentes (não no formulário) não é lido: petição não distingue a autoria (D-18).

## Classe e fases
- A cadeia PP→IA→PA veio de títulos `Despacho SG Instauração ...` em dois casos reais (IA e PA). Outras formas de título (ex.: instauração sem a classe) não são lidas.
- **Medida preventiva, TCC homologado, leniência, denúncia de cartel e decisão da SG** não têm gatilho: nenhum caso coletado os traz com título próprio. `Despacho Decisório` e `Despacho SG` genéricos só dizem que o ato existe.
- O resultado do julgamento (aprovado, com restrições, condenação) exige a leitura do dispositivo; só `Encerramento PA - Condenação` traz o resultado no título.

## Leitura de texto
- 23 documentos estão sem texto (formato não suportado, p. ex. zip); 1241 documentos não tiveram o texto lido por não pertencerem aos tipos relevantes ao perfil. PDF digitalizado fica sem OCR.
- Padrões vistos em um único caso (observed, mas não regra geral): `Edital`/`Parecer` do AC sumário, `Despacho SG Novas Alegações`, `Encerramento PA`, `Certidão de Ciência de Notificação`.

## Participações e partes
- Sem extrator de cartão CNPJ: CNAE sem dono provado fica como candidato.
- `Parecer` de SG, jurídico (PFE) e econômico ainda caem em `parecer`; a autoria se decide pelo texto.
- Domínio da LCA (`lcaconsultores.com.br`) não confirmado em documento.

## Papéis dos interessados
- A legenda `Representantes/Representadas/Requerentes/Advogados` só foi vista em despachos de instauração e pareceres de dois ou três casos; outros tipos (APAC, consulta, TCC) e outras formas de legenda (ex.: "Denunciante:", "Representado:") não são lidos. Na IA 08700.004588/2020-47, 28 interessados seguem só com a hipótese.
- Nomes da mesma empresa escritos de formas diferentes ("Alelo S.A." e "ALELO INSTITUICAO DE PAGAMENTO SA") ainda são partes separadas.
- Advogados que aparecem como interessados são marcados `advogado` só quando a legenda os nomeia; um advogado que a legenda não cita fica com a hipótese do tipo de caso.

