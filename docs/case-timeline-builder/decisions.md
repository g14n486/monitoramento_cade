[Documentação](../README.md) › [case-timeline-builder](README.md) › Decisões

# Decisões

## D-01 O produto é uma tabela de variáveis ao longo do tempo
Cada linha liga uma variável a um valor e a uma fonte datada. Não há retrato "pronto" nem estados de confiança: o que se sabe pelos metadados está `preenchido`; o que depende do texto de uma peça está `a_preencher`, apontando a peça. Premissas P-01 e P-26.

## D-02 Gatilhos são dados
Padrão, tipo de registro, tipo de documento ou preenchimentos, amostras reais, sintéticas e negativas, precedência e premissas ficam num registro (`triggers/`). O status é **derivado**: `observado` só com amostra real; sem ela, `hipotese`, e cada linha gerada carrega isso. Amostras sintéticas documentam a intenção e nunca promovem.

## D-03 Título nomeia o documento, não o efeito
Um gatilho de título só diz "isto é um despacho de instauração". Quem decide o valor é a leitura da peça (P-01). Por isso título gera linhas `a_preencher`, nunca valores.

## D-04 Sobreposição exige precedência declarada
Dois gatilhos que decidem a mesma coisa e casam o mesmo registro precisam de `supersedes`. O teste do registro percorre todas as amostras e falha se sobrar conflito. Gatilhos que decidem coisas diferentes (por exemplo, `document_moved_out` e `restricted_document_moved`) podem casar o mesmo andamento.

## D-05 Perfis separam os tipos de processo
A classe escolhe o perfil (`case_profiles.py`); cada variável declara a que perfis se aplica. Variável inaplicável não gera linhas (P-20). Perfil `desconhecido` existe para tipos sem gatilho: nada é descartado.

## D-06 Valores registrados sobrevivem ao build
O `build` substitui só `case_timeline_entries`. O valor lido de uma peça vai para `case_timeline_recorded_values`, com chave (processo, variável, `source_ref`), estável entre builds. Teste: `RebuildKeepsRecordedValuesTests`. `record` recusa linha inexistente, para que um erro de digitação não crie valor órfão.

## D-07 Tipo cadastral é o de agora
O SEI não registra mudança de tipo. Datar o rito cadastrado na autuação escreveria história falsa num caso convertido; por isso a linha tem a data da **coleta** e `date_basis = coleta`. O rito ao longo do tempo se monta com as peças que o definem ou o alteram.

## D-08 Restrito, cancelado e vínculo não se leem só da lista pública
A lista de protocolos não mostra peças restritas nem canceladas. Os andamentos mostram: registro restrito, apartado, juntada em apartado, documento movido, cancelamento. Esses sinais viram linhas de `acesso_restrito`, `processos_vinculados` e `documentos_cancelados`; o cancelamento invalida as linhas que vieram do documento (`invalidated_by`) sem apagá-las. Dados pessoais ficam fora: acesso externo guarda nome e **domínio** do e-mail, nunca o endereço.

## D-09 Dicionários são CSV fora do código
Entidades e pessoas ficam em arquivos editáveis por quem não é técnico, em `dict/` (caminho `paths.dict` do `config.toml`), um arquivo por tipo de terceiro (`escritorios_de_direito.csv`, `consultorias_economicas.csv`), com as pessoas conhecidas na própria linha da entidade. O carregador fica em `case_timeline_builder.domain.dictionaries`, porque outras etapas vão usá-lo. Empresas e CNAEs não têm dicionário: a base é a única fonte (partes do SEI e valores lidos dos documentos). Pasta ou arquivo ausente = dicionário vazio; erro de conteúdo para o build com arquivo e linha. O hash dos dicionários vai em `case_timeline_builds`. Os arquivos são versionados com dados públicos (nome, domínio, sócios); lista de clientes, se um dia entrar, deve ficar fora do git.

## D-10 Valor sem dono é coletado, não descartado
Um CNAE (ou CNPJ, OAB, valor) encontrado sem como provar a parte vira observação com `subject` vazio e os candidatos do menor trecho que cita alguma parte. Uma etapa posterior escolhe entre candidatos sem reler o documento. Só se afirma dono quando exatamente uma parte divide a linha ou o parágrafo.

## D-11 Participação se prova pelo documento
Cada participação aponta o documento SEI (ou andamento), a página e o trecho. Domínio de e-mail e andamento de acesso são `indicio` (P-25); nome no título ou no texto de peça relevante é `direto`. A parte beneficiada só é afirmada quando compartilha parágrafo, título ou documento; com duas partes há duas linhas.

## D-12 O texto é lido só onde faz sentido
`search_scope.py` diz, por perfil e por tipo de entidade, quais tipos de documento têm o texto lido; títulos e andamentos são sempre pesquisados. A leitura usa `pdftotext` (sem OCR); o que não tem camada de texto é registrado como tal e nunca conta como "não encontrado".

## D-13 Papel do interessado é hipótese do tipo de caso
`interested_parties.py` sugere o papel pelo perfil e marca `papel_base: hipotese…`; a leitura da instauração ou do formulário confirma depois.

## D-14 Fatos datados à parte das variáveis
A tabela de variáveis diz o valor de cada variável; a cronologia (`case_timeline_events`) diz **o que aconteceu e quando**, com o documento. Um fato nasce de um gatilho de título ou andamento (`EventFill`), de uma regra de texto (`TextEventRule`) ou é derivado de dois fatos provados. A mesma correspondência de título alimenta linha e fato, sem duplicar o gatilho. Mudança de classe e de rito não é inferida sem o valor anterior provado (P-30, P-31).

## D-15 Conduta dividida em PP, IA e PA
As fases de conduta têm documentos e desfechos diferentes, então cada classe tem o próprio perfil. Como o tipo cadastral só mostra a classe de hoje, a classe em cada data vem das instaurações datadas, não do perfil.

## D-16 Rito: pedido, adoção e conversão são fatos diferentes
O formulário diz o rito pedido; o parecer, o despacho ou o voto dizem o adotado; só um texto de conversão (ou dois valores adotados diferentes) prova a mudança. Pedido de terceiro (ex.: petição de associação) também é lido como pedido, e o trecho mostra quem pediu.

## D-17 Camadas das pastas e um só vocabulário de eventos
`domain < triggers < entries < extraction < events < analysis < storage < audit`: uma pasta só importa as anteriores (teste em `test_package_boundaries`). Os nomes dos eventos de que o estado depende (instauração, rito pedido/adotado/convertido, complexidade, arquivamento) estão em `model/event_vocabulary.py`; um teste confere que cada nome é produzido por um gatilho, uma regra ou uma derivação, então renomear em um lugar só quebra um teste em vez de calar o estado.

## D-18 Quem escreveu o trecho decide o que ele prova
A auditoria dos trechos reais mostrou dois erros de autoria: petição de terceiro interessado repetindo o pedido das requerentes (virava `rito_pedido`) e anexo que cita ementa de precedente (virava `rito_adotado`). `rito_pedido` lê só formulário e notificação; `rito_adotado` lê só peças da SG e do Tribunal, sem anexos. Nota Técnica e Parecer com ementa continuam valendo (a ementa descreve o rito do próprio caso).


## D-19 Todos os interessados ficam; o papel de cada um vem do rótulo da legenda
O cabeçalho do SEI mistura denunciante, representada e advogado sob "Interessados". Nenhum interessado é descartado (as pessoas e os nomes repetidos continuam partes). O papel vem da legenda de despachos, notas técnicas, pareceres e votos (`Representantes:` = denunciante, `Representadas:`, `Requerentes:`, `Advogados:`), só da página 1, com o documento e o trecho em `case_timeline_party_roles`; a legenda mais recente vale. Sem legenda que o nomeie, o papel segue como hipótese do tipo de caso. Nome com ou sem espaço depois do ponto ("BR. LTDA" e "BR.LTDA.") é a mesma parte na busca; mas "Alelo S.A." e "ALELO INSTITUICAO DE PAGAMENTO SA" continuam linhas separadas até haver um agrupamento no dicionário.
