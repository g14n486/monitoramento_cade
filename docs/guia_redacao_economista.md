[Documentação](README.md) › Guia de redação para o economista

# Guia de redação: documentar o monitoramento do CADE para um economista

Este guia orienta quem escreve ou revisa a documentação, seja pessoa ou IA. Ele não descreve o sistema: o sistema está nas páginas que ele cita.

Escreva para um economista que conhece análise econômica e está chegando ao projeto. Ao terminar a leitura, ele deve conseguir explicar o que uma medida representa, verificar uma observação nos autos e mostrar como uma escolha de método pode alterar um resultado.

## Abra pela pergunta econômica, sem quebrar a árvore

O [índice](README.md) continua sendo a árvore na ordem do pipeline. A pergunta-guia entra na [metodologia](methodology.md) (objetivo e roteiro de uso): apresente uma pergunta que os dados permitem investigar e percorra o caminho da coleta até a resposta. Não crie um índice paralelo. Antes de escrever, veja o que a metodologia e a [crítica do projeto](critica_do_projeto.md) já dizem, e amplie essas páginas em vez de repeti-las.

Por exemplo, para estudar mudanças de rito em atos de concentração (ACs), é preciso identificar cada processo, ordenar seus atos no tempo e reconhecer quais peças sustentam uma conversão. Explique onde entra o Sistema Eletrônico de Informações (SEI) e defina os termos quando aparecerem. Um *gatilho*, por exemplo, é uma regra que reconhece um título, andamento ou tipo cadastral e pode indicar uma peça para leitura ou preencher um valor a partir dos metadados.

Descreva cada etapa em termos do que recebe, da escolha que faz e do que entrega à próxima. Para as regras, siga os níveis de [Verificações por tipo de caso](case-timeline-builder/verificacoes_por_tipo.md): primeiro o que vale para todo caso, depois para todo AC e, dentro do AC, cada estágio do rito: **sem rito provado**, sumário e ordinário. Os níveis vêm de `domain/check_levels.py`, não de pastas. O estágio vem dos documentos anteriores, nunca do tipo cadastral. Por isso o nível "sem rito provado" é o ponto de partida de qualquer pergunta sobre conversão. Remeta ao catálogo técnico quando o leitor quiser conferir o detalhe: [Arquitetura](architecture.md) · [Gatilhos](case-timeline-builder/triggers.md) · [Verificações do AC](case-timeline-builder/verificacoes_por_tipo.md#ac)

## Dê ao economista condições de julgar a análise

| O que documentar | Como tornar a escolha verificável |
|---|---|
| **Universo e cobertura** | Identifique a fonte, os tipos de processo, o período, a data de corte e os critérios de inclusão. Informe quantos casos ou documentos passaram por cada filtro quando houver contagem verificável. Se a cobertura for desconhecida, registre a lacuna. |
| **Unidade de análise** | Diga o que cada linha representa. Um processo pode ter várias peças e várias observações de rito. Explique como se conta um caso uma única vez, como se tratam autos vinculados e qual data define o período da análise. [Modelo de dados](data_model.md) |
| **Conceito e medida** | Defina a variável em linguagem econômica ou processual e mostre como é observada. Por exemplo, rito ordinário e declaração de complexidade são informações distintas (P-05). Explique que comparação seria comprometida se uma fosse usada como aproximação da outra. [Variáveis e perfis](case-timeline-builder/variables.md) |
| **Premissa e fundamento** | Para cada escolha interpretativa, indique seu identificador, a afirmação, a fonte que a sustenta, o alcance e um caso que justificaria revê-la. Vincule a premissa à etapa e à variável afetadas. [Premissas](case-timeline-builder/premises.md) · [Decisões](case-timeline-builder/decisions.md) |
| **Qualidade da evidência** | Separe o registro do SEI, a interpretação da peça e o resultado derivado. Identifique o que foi validado, em quais exemplos e com quais limites. O status *observado* indica que o gatilho tem amostra real; *hipótese*, que só vem da referência. Para estimar acurácia ou cobertura, seria necessária uma avaliação própria. [Amostras e fixtures](case-timeline-builder/fixtures.md) · [O que falta verificar](case-timeline-builder/pending.md) |
| **Ausências e vieses** | Distinga evento ausente, peça restrita, texto ilegível, leitura pendente e variável inaplicável. Explique quais dessas situações os dados permitem distinguir. Se um rito tiver mais peças inacessíveis, discuta como isso pode afetar uma comparação entre ritos. |
| **Sensibilidade da conclusão** | Indique qual escolha alternativa vale testar e qual resultado comparar. Em uma taxa de conversão, explicite o numerador, o denominador e o tratamento dos casos sem rito provado. Separe resultados calculados de análises ainda propostas. |

Confira as afirmações sobre o funcionamento atual nas regras, nos registros e nas amostras do projeto. Se a justificativa documental divergir do comportamento implementado, descreva a divergência e registre-a em [O que falta verificar](case-timeline-builder/pending.md). Use referências localizáveis. Identifique exemplos ilustrativos como tais e mantenha em aberto contagens, datas ou decisões que ninguém verificou.

## Mostre como criticar uma conclusão, do filtro à medida

Use uma pergunta por caso comentado. **"O cadastro mostra hoje um AC ordinário. Que evidência permite afirmar que ele começou como sumário e depois foi convertido?"** O roteiro abaixo é ilustrativo. Para publicar um caso real, acrescente o número do processo, o identificador da peça, a página ou o andamento e a data de coleta.

1. **Exponha a seleção.** Mostre o edital e os despachos selecionados, além de uma peça que ficou fora e o motivo. Convide o economista a conferir se um título genérico como "Despacho" poderia ocultar uma decisão relevante.
2. **Coloque a inferência ao lado da fonte.** Exiba o trecho, seu autor e o valor atribuído. Pergunte se quem escreveu pediu a conversão ou decidiu que ela ocorreria: pedido, adoção e conversão são fatos diferentes (D-16). Um título pode bastar para encaminhar a peça para leitura, não para provar o fato.
3. **Reconstrua a sequência.** Identifique o que comprova o rito inicial, o ato que documenta a mudança e a data que cada fonte sustenta. O rito cadastrado não prova o rito adotado (P-04). Se houver apenas o cadastro, a conclusão verificável é "ordinário na data da coleta", e o caso fica no nível "sem rito provado". [Verificações do AC](case-timeline-builder/verificacoes_por_tipo.md#ac_sem_rito)
4. **Mostre a consequência econômica.** Se o objetivo for medir a proporção de ACs inicialmente sumários que foram convertidos, o numerador conta processos com conversão documentada. O denominador precisa identificar os processos inicialmente sumários da coorte escolhida. Discuta como os casos sem rito provado alteram a interpretação da proporção e como o tempo de acompanhamento varia entre processos (um caso recente ainda pode ser convertido).

Aplique o mesmo método às demais premissas, inclusive às que já têm resposta, mostrando a resposta e a evidência. Por exemplo, o andamento "Conclusão do processo na unidade" é tratado como rotina de movimentação entre unidades, não como encerramento: isso foi verificado no portal ([A Pesquisa Pública do SEI na prática](sei_portal.md)), e os gatilhos de encerramento o excluem de propósito ([Gatilhos](case-timeline-builder/triggers.md)). A página deve explicar o que a escolha evita: se esse andamento contasse como encerramento, a duração dos processos sairia subestimada sempre que outra unidade atuasse depois. Depois convide o economista a perguntar que data de encerramento é defensável para calcular a duração.

## Diga onde registrar uma objeção

Em cada página que descreva uma escolha de método, indique onde registrar uma contribuição e onde consultar a resposta. Não descreva um fluxo de equipe que não exista. Enquanto não houver outro canal definido, a objeção vai para [O que falta verificar](case-timeline-builder/pending.md), e uma decisão tomada vira entrada em [Decisões](case-timeline-builder/decisions.md) ou ajuste em [Premissas](case-timeline-builder/premises.md).

Uma objeção útil traz a página e a regra em questão, a decisão observada, a evidência (trecho e peça) e o efeito esperado sobre a medida. Uma dúvida sobre o denominador pode ser registrada mesmo antes de existir um contraexemplo nos autos. Quando a objeção levar a uma mudança, mostre o resultado anterior e o novo no caso citado, confira um caso que deva continuar igual e diga se contagens já publicadas precisam de revisão.

Por exemplo, se o economista encontrar uma conversão numa peça intitulada apenas "Despacho", registre o trecho. Ao avaliar uma ampliação do filtro, inclua também um despacho de rotina, para medir o trabalho adicional que o filtro gera. Esse é um exemplo de revisão proposta, sem resultados medidos.

## Critério para entregar uma página

Peça a um economista recém-chegado que use a página para localizar uma evidência, reconstruir uma conclusão e explicar o que mudaria sob uma premissa alternativa. Em seguida, peça que aponte onde contestaria a escolha e onde encontraria a decisão tomada. O ponto em que ele precisar de uma explicação oral indica o trecho da documentação que merece revisão.
