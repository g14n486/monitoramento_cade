"""Why a run is slow, small or wasteful, ranked by what it blocks first: rows that cannot be asked, then content cut, then text paid twice."""

STAGE_OF_REASON = {"sem_arquivo_baixado": "coleta", "origem_nao_e_documento": "builder"}
TEXT_STAGE = "leitura do texto"
ACTION_OF_REASON = {
    "sem_arquivo_baixado": "baixar os documentos destes processos (sei-collector); não é custo de IA",
    "origem_nao_e_documento": "a linha vem de um andamento, não de uma peça: não há o que ler",
}
NOT_A_BOTTLENECK = {"ja_lido_por_regra", "caso_ja_provado_por_regra"}  # a rule already answered it: tokens saved
REPEATED_SHARE_WORTH_REPORTING = 0.2
OVERHEAD_SHARE_WORTH_REPORTING = 0.3


def rank_bottlenecks(skipped_by_reason: dict[str, int], truncated_packs: int, repeated_share: float, overhead_share: float) -> list[dict[str, object]]:
    found: list[dict[str, object]] = []
    for reason, rows in sorted(skipped_by_reason.items(), key=lambda item: -item[1]):
        if reason in NOT_A_BOTTLENECK:
            continue
        found.append({"causa": reason, "etapa": STAGE_OF_REASON.get(reason, TEXT_STAGE), "linhas_afetadas": rows,
                      "acao": ACTION_OF_REASON.get(reason, "documento sem camada de texto utilizável: precisa de OCR, que o projeto ainda não tem")})
    if truncated_packs:
        found.append({"causa": "pacotes_truncados", "etapa": "filler", "linhas_afetadas": truncated_packs,
                      "acao": "o orçamento de páginas cortou conteúdo relevante: aumentar o orçamento ou refinar os termos do tema"})
    if repeated_share >= REPEATED_SHARE_WORTH_REPORTING:
        found.append({"causa": "texto_repetido_entre_pacotes", "etapa": "filler", "linhas_afetadas": 0,
                      "acao": f"{repeated_share:.0%} do texto vai mais de uma vez: perguntar várias variáveis por documento num só pacote, ou usar cache de prompt"})
    if overhead_share >= OVERHEAD_SHARE_WORTH_REPORTING:
        found.append({"causa": "sobrecarga_fixa_por_pacote", "etapa": "filler", "linhas_afetadas": 0,
                      "acao": f"{overhead_share:.0%} de cada pacote é instrução e esquema: agrupar perguntas do mesmo documento reduz esse custo"})
    return found
