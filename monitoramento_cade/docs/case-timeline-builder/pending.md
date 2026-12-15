[Documentação](../README.md) › [case-timeline-builder](README.md) › O que ainda falta verificar

# O que ainda falta verificar

Estado (14/12/2026): base com 10 processos coletados e construídos (AC ordinário 2026 e 2021, AC sumário 2019 ×2, PP, IA, PA ×2, consulta interna, requerimento de TCC). Itens abaixo **não** estão provados.

## Casos coletados em parte
Os 4 processos de referência chegaram em 10/12/2026, mas a coleta parou no meio (desafio de acesso do SEI) e só foram construídos em 14/12/2026. Peças baixadas: PA de cartel 08700.004455/2016-94, 65 de 139; AC sumário 08700.001008/2019-26, 10 de 17; requerimento de TCC 08700.006166/2023-59, 54 de 82; consulta 08700.002393/2014-14, 1 de 1. Completar exige `collect --pending` no portal, decisão do dono do projeto.

- **Nenhum APAC real foi coletado.** O 08700.001008/2019-26, listado antes como APAC, está cadastrado como AC sumário. O perfil `apac` e o gatilho de tipo seguem só com amostra sintética.
- **A "consulta" coletada é uma consulta interna** ("Institucional: Consulta Interna", pergunta de uma unidade do CADE a outra). Ela não é consulta concorrencial e fica sem classe (perfil desconhecido). O perfil `consulta` segue hipótese.
- O requerimento de TCC ganhou a classe `TCC`, sem perfil próprio: é lido como tipo desconhecido, sem descartar nada.
- Medida preventiva e leniência continuam sem caso.

### O que o build fora da amostra mostrou (14/12/2026)
- O AC sumário novo saiu certo sem regra nova: rito pedido (3 peças), rito adotado, edital e trânsito em julgado.
- `julgado_pelo_tribunal`, dado pelo título da certidão de julgamento, estava errado em 2 de 3 certidões do PA de cartel, que registram pedido de vista ou adiamento. Agora a regra `resultado.plenario_sem_decisao` invalida o evento do título (`invalidated_by`, usado pela primeira vez).
- A consulta interna era classificada como consulta concorrencial, e o requerimento de TCC ficava sem classe. Os dois foram corrigidos.
- Os processos cujas peças foram lidas para escrever as regras de desfecho (5, incluindo trechos do PP 2021 e do PA 2022 vistos na busca de frases) passaram ao desenvolvimento (`validacao/padroes/divisao.csv`). **O conjunto de teste se esgotou**: sobra só a consulta interna, sem nenhuma peça lida. A próxima regra precisa de processos novos coletados.

## Rito
- **Nenhum AC sumário que virou ordinário foi coletado.** A regra `rito_conversao.explicita` é hipótese (só amostra sintética). A derivação por dois ritos adotados diferentes tem teste, mas nenhum caso real a exercitou.
- Desde 14/12/2026, cada versão distinta da página do caso fica em `var/cache/sei/cases/<processo>/historico/`, com a data da captura. A comparação do tipo cadastral entre versões ainda não foi escrita, e nada anterior a 09/12/2026 pode ser recuperado: o SEI não registra a troca de tipo nos andamentos. Uma conversão já ocorrida só se prova pelo texto do despacho.
- O rito adotado vem da ementa e de frases de parecer, despacho, nota técnica e voto; o edital não diz o rito. Outras formas de dizer (ex.: "Procedimento Sumário" só no cabeçalho de anexos) podem escapar.
- Pedido de rito feito em petição posterior das próprias requerentes (não no formulário) não é lido: petição não distingue a autoria (D-18).

## Classe e fases
- A cadeia PP→IA→PA veio de títulos `Despacho SG Instauração ...` em dois casos reais (IA e PA). Outras formas de título (ex.: instauração sem a classe) não são lidas.
- **Medida preventiva, leniência e denúncia de cartel** não têm gatilho.
- **Desfecho (14/12/2026):** lido do dispositivo, nunca do título. As regras `resultado.*` cobrem:
  - o despacho da SG: "Decido pela aprovação, sem restrições" e "Decido pela impugnação";
  - o campo "Decisão:" da certidão de julgamento: aprovação com ACC, condenação, TCC homologado e embargos julgados.

  Resultado: 9 decisões em 6 processos. Os limites:
  - **Aprovação com restrições sem ACC, reprovação, arquivamento de PP e IA e a decisão monocrática do Conselheiro** ainda não têm regra nem amostra.
  - A condenação é global: quem foi condenado e a multa ficam no trecho.
  - Numa certidão com vários processos na mesma sessão, o "Decisão:" pode ser de outro processo. Nas 8 certidões da base isso não acontece, e nenhuma conferência automática olha isso.
  - Se duas regras de desfecho casarem na mesma peça, a ficha fica com a menor em ordem alfabética. Na base, nenhuma peça tem dois resultados.
  - As 335 linhas `resultado` "a preencher" vêm de gatilhos de título: certidões genéricas, despacho decisório, voto, ACC e TCC. Os eventos de desfecho caem em outras peças (certidão de julgamento, despacho SG) e não preenchem essas linhas, assim como o rito lido por regra. O desfecho lido fica nos eventos e em `caso_resultado`.
- **Sugestão, não construída: uma fonte de desfecho independente do SEI (14/12/2026).** Hoje o desfecho é lido só das peças do próprio processo. Uma segunda fonte serviria de conferência: um desfecho que as duas fontes dão igual seria confirmado; um que divergisse viraria alerta. O que se apurou:
  - **Dados abertos do CADE** (dados.gov.br): a série de atos de concentração cobre só os julgados em 2016 e 2017. A API do portal respondeu 401 sem chave.
  - **Diário Oficial da União, pela busca e pela base mensal de in.gov.br:** o site responde a programas com uma página de verificação de robô. A regra do projeto é não contornar bloqueios, então isso não foi tentado.
  - **INLABS** (inlabs.in.gov.br): é o acesso oficial e gratuito ao XML do DOU. Exige uma conta do usuário e guarda só os últimos 4 meses.
  - **Por onde entraria, se construída:** um coletor próprio, separado do `sei-collector`, gravando numa tabela de fonte externa. Na consolidação, entraria como nova `origem` da `evidencia` do campo de desfecho, ao lado de `caso_resultado`, sem substituí-lo. Os 45 documentos `publicacao_dou` já coletados no SEI são cópias que o próprio CADE junta ao processo; por isso não contam como fonte independente.

## Leitura de texto
- Base de 14/12/2026: 25 documentos sem texto (formato não suportado, p. ex. zip), 2 sem camada de texto e 1.060 não lidos por não pertencerem aos tipos do perfil. PDF digitalizado fica sem OCR. Tamanho medido: 70 de 3.813 páginas lidas têm menos de 50 caracteres, em 15 documentos; 49 delas num único anexo de 2016 do PA de cartel (ver [tarefa_ocr.md](../tarefa_ocr.md)).
- Padrões vistos em um único caso (observado, mas não regra geral): `Edital`/`Parecer` do AC sumário, `Despacho SG Novas Alegações`, `Encerramento PA`, `Certidão de Ciência de Notificação`.

## Participações e partes
- Sem extrator de cartão CNPJ: CNAE sem dono provado fica como candidato. Medido em 14/12/2026: nenhuma peça da base se chama Cartão CNPJ. O CNPJ das partes vem do Formulário de Notificação, das procurações e das petições.
- `Parecer` de SG, jurídico (PFE) e econômico ainda caem em `parecer`. Desde a versão 15, a unidade que assinou cada peça (andamento "Assinado Documento …") separa os autores: `v_case_timeline_document_authorship` e as colunas `drafting_*` e `approving_*` da ficha. Na base, 101 peças registradas pela DIAP (apoio) foram assinadas pela SG. Peça protocolada pela parte não tem assinatura.
- Domínio da LCA (`lcaconsultores.com.br`) não confirmado em documento.

## Papéis dos interessados
- A legenda `Representantes/Representadas/Requerentes/Advogados` só foi vista em despachos de instauração e pareceres de dois ou três casos; outros tipos (APAC, consulta, TCC) e outras formas de legenda (ex.: "Denunciante:", "Representado:") não são lidos. Na IA 08700.004588/2020-47, 28 interessados seguem só com a hipótese.
- Nomes da mesma empresa escritos de formas diferentes ("Alelo S.A." e "ALELO INSTITUICAO DE PAGAMENTO SA") ainda são partes separadas.
- Advogados que aparecem como interessados são marcados `advogado` só quando a legenda os nomeia; um advogado que a legenda não cita fica com a hipótese do tipo de caso.

