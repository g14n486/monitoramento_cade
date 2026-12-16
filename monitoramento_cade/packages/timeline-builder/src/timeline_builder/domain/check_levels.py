"""The checks from the general to the specific: what every case is searched for, then every AC, then the AC in each rite stage.

A check declares where it reads with two lists, never with code: the case profiles (``perfis`` in a rule, ``applies_to`` in a
variable) and, inside the AC, the rite stages it still makes sense in (``rito_vigente``: a case already proved ordinary is
not searched for a conversion to ordinary). ``levels_of`` turns those two lists into the levels below, which is how the
generated ``verificacoes_por_tipo.md`` and the tests name them.
"""

from dataclasses import dataclass

from timeline_builder.domain.case_profiles import PROFILES, UNKNOWN_PROFILE
from timeline_builder.domain.event_vocabulary import RITE_NOT_PROVEN, RITE_STAGES, RITES

GENERAL = "geral"
AC_PROFILE = "ac"


@dataclass(frozen=True, slots=True)
class CheckLevel:
    key: str
    title: str
    description: str
    profiles: frozenset[str]
    rite_stages: frozenset[str]  # only below the AC level: the stage the case is in when the document is read
    tests: tuple[str, ...]  # test modules (or module.Class) that prove the checks of this level
    parent: str = ""


_EVERY_STAGE = frozenset(RITE_STAGES)
_SUMMARY, _ORDINARY = RITES

CHECK_LEVELS: tuple[CheckLevel, ...] = (
    CheckLevel(GENERAL, "Geral: todo caso", "Tipo cadastral, títulos e andamentos, partes, advogados, consultorias, valores extraídos e a "
               "conferência do contexto. Vale para qualquer tipo de caso, inclusive o de tipo desconhecido.",
               frozenset(PROFILES), _EVERY_STAGE,
               ("test_events.GeneralTextRuleTests", "test_events.ChronologyFromTitlesTests",
                "test_events.StateAsOfTests", "test_trigger_registry", "test_text_rule_catalog",
                "test_reading_scope", "test_extraction", "test_party_roles",
                "test_party_companies", "test_author_roles", "test_document_signatures", "test_stored_vocabulary", "test_decision_outcomes", "test_relations", "test_mention_candidates",
                "test_mentions", "test_citations",
                "test_citation_mentions", "test_topic_passages", "test_sectors",
                "test_entry_builder", "test_summary",
                "test_context_checks", "test_format_checks", "test_real_cases")),
    CheckLevel(AC_PROFILE, "Ato de concentração (AC)", "Rito pedido pelas requerentes e adotado pela SG ou pelo Tribunal, complexidade. "
               "Um caso de tipo desconhecido também passa por estas verificações: nada é descartado.",
               frozenset({AC_PROFILE}), _EVERY_STAGE, ("test_events.RiteRulePrecisionTests", "test_events.RiteChangeTests"),
               parent=GENERAL),
    CheckLevel("ac_sem_rito", "AC sem rito provado", "Nenhum documento anterior adotou ou converteu o rito. O tipo cadastral não conta: é lido "
               "na coleta, depois de qualquer conversão, e esconderia a conversão.",
               frozenset({AC_PROFILE}), frozenset({RITE_NOT_PROVEN}), ("test_rite_stages",), parent=AC_PROFILE),
    CheckLevel("ac_sumario", "AC sumário", "Um documento anterior adotou o rito sumário: ainda pode virar ordinário.",
               frozenset({AC_PROFILE}), frozenset({_SUMMARY}), ("test_rite_stages",), parent=AC_PROFILE),
    CheckLevel("ac_ordinario", "AC ordinário", "Um documento anterior adotou o rito ordinário ou converteu para ele: a conversão para "
               "ordinário não é mais procurada.",
               frozenset({AC_PROFILE}), frozenset({_ORDINARY}), ("test_rite_stages",), parent=AC_PROFILE),
    CheckLevel("conduta", "Conduta (PP, IA, PA)", "Representadas e a classe em cada fase (PP → IA → PA).",
               frozenset({"pp", "ia", "pa"}), _EVERY_STAGE, ("test_events.ConductTextRuleTests", "test_events.ProfileCoverageTests"),
               parent=GENERAL),
    CheckLevel("outros", "APAC e consulta", "Nenhuma regra própria ainda. A APAC também tem representadas, como a conduta; a consulta, só as gerais.",
               frozenset({"apac", "consulta"}), _EVERY_STAGE, ("test_events.ProfileCoverageTests",), parent=GENERAL),
)

# Tests of what the case type does not change: storage, schema migrations, generated docs, exports, provenance and these levels.
INFRASTRUCTURE_TESTS = ("test_storage", "test_schema_checks", "test_schema_v13",
                        "test_schema_v14", "test_provenance", "test_docs",
                        "test_check_levels", "test_dictionary_versions",
                        "test_dictionary_suggestions", "test_pattern_validation", "test_document_proof", "test_proof_commands", "test_incremental_build")

_BRANCHES = tuple(level for level in CHECK_LEVELS if level.parent == GENERAL)
_AC_STAGES = tuple(level for level in CHECK_LEVELS if level.parent == AC_PROFILE)


def levels_of(profiles: tuple[str, ...], rite_stages: tuple[str, ...]) -> tuple[CheckLevel, ...]:
    """The most specific levels a check belongs to: general when it reads every known profile, else each branch it reads,
    and, inside the AC, each rite stage when it is limited to some of them. The unknown profile never places a check."""
    known = set(profiles) - {UNKNOWN_PROFILE}
    if known >= set(PROFILES) - {UNKNOWN_PROFILE}:
        return (CHECK_LEVELS[0],)
    levels: list[CheckLevel] = []
    for branch in (b for b in _BRANCHES if b.profiles & known):
        levels += _ac_stages_read(rite_stages) if branch.key == AC_PROFILE else [branch]
    return tuple(levels)


def _ac_stages_read(rite_stages: tuple[str, ...]) -> list[CheckLevel]:
    if set(rite_stages) >= _EVERY_STAGE:
        return [next(b for b in _BRANCHES if b.key == AC_PROFILE)]
    return [stage for stage in _AC_STAGES if stage.rite_stages & set(rite_stages)]
