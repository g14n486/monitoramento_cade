"""``verificacoes_por_tipo.md``: the checks from the general to the specific, rendered from the levels and the registries."""

from case_timeline_builder.checks.context_checks import OTHER_COMPANY_IN_EXCERPT, PROCESS_IN_EXCERPT
from case_timeline_builder.domain.check_levels import AC_PROFILE, CHECK_LEVELS, INFRASTRUCTURE_TESTS, CheckLevel, levels_of
from case_timeline_builder.domain.event_vocabulary import RITE_STAGES
from case_timeline_builder.domain.variables import VARIABLES
from case_timeline_builder.events.text_rules import TEXT_EVENT_RULES

_PACKAGE = "../../packages/case-timeline-builder"
_SOURCE = f"{_PACKAGE}/src/case_timeline_builder"
_RULES_CSV = f"[sinais_de_texto.csv]({_SOURCE}/events/sinais_de_texto.csv)"
_SAMPLES_CSV = f"[amostras_de_sinais.csv]({_SOURCE}/events/amostras_de_sinais.csv)"
_READING_CSV = f"[leitura_por_perfil.csv]({_SOURCE}/extraction/leitura_por_perfil.csv)"
_LEVELS_CODE = f"[domain/check_levels.py]({_SOURCE}/domain/check_levels.py)"
_GENERAL_ONLY = ("Gatilhos de título, andamento e tipo cadastral: [triggers.md](triggers.md) e [events.md](events.md)",
                 f"Valores extraídos e busca de participações: [extraction.md](extraction.md); o que cada perfil lê: {_READING_CSV}",
                 f"Conferência automática do contexto: `{PROCESS_IN_EXCERPT}` e `{OTHER_COMPANY_IN_EXCERPT}` ([README](README.md#conferência-automática-do-contexto-checkscontext_checkspy))")


def render_check_levels(opening: str) -> str:
    """``opening`` is the page's notice, breadcrumb and title, which the generator owns for every page."""
    lines = [opening,
             "Do geral para o específico: o que vale para todo caso, depois para todo AC, depois para o AC em cada estágio do rito. "
             "Cada nível herda o de cima; só se lista aqui o que o nível acrescenta. Um AC já provado ordinário não é procurado por "
             "uma conversão para ordinário.\n",
             f"Onde se declara: cada regra de texto diz `perfis` e `rito_vigente` em {_RULES_CSV} (amostras em {_SAMPLES_CSV}); cada "
             f"variável diz os perfis em [variables.md](variables.md); os níveis estão em {_LEVELS_CODE}. O estágio do rito vem dos documentos "
             "**anteriores** ao que se lê (adoção ou conversão), nunca do tipo cadastral, que é lido na coleta.\n",
             "## Índice\n", *_index(), "- [Infraestrutura (não depende do tipo de caso)](#infraestrutura)", ""]
    for level in CHECK_LEVELS:
        lines += _level_section(level)
    lines += ['<a id="infraestrutura"></a>', "## Infraestrutura (não depende do tipo de caso)\n",
              "Gravação, migrações de esquema, documentação gerada, exportação e proveniência.\n",
              "Provado por: " + ", ".join(_test_link(module) for module in INFRASTRUCTURE_TESTS) + "\n"]
    return "\n".join(lines) + "\n"


def _index(parent: str = "", depth: int = 0) -> list[str]:
    lines = []
    for level in (lv for lv in CHECK_LEVELS if lv.parent == parent):
        lines.append(f"{'  ' * depth}- [{level.title}](#{level.key})")
        lines += _index(level.key, depth + 1)
    return lines


def _level_section(level: CheckLevel) -> list[str]:
    parent = next((lv for lv in CHECK_LEVELS if lv.key == level.parent), None)
    lines = [f'<a id="{level.key}"></a>', f"## {level.title}\n", level.description + "\n"]
    if parent:
        lines.append(f"Herda tudo de [{parent.title}](#{parent.key}).\n")
    if level.key == CHECK_LEVELS[0].key:
        lines += [f"- {item}" for item in _GENERAL_ONLY] + [""]
    lines += _rules_table(level) + _skipped_rules(level) + _variables_line(level)
    lines.append("Provado por: " + ", ".join(_test_link(module) for module in level.tests) + "\n")
    return lines


def _placed_here(level: CheckLevel, profiles: tuple[str, ...], rite_stages: tuple[str, ...]) -> bool:
    return level in levels_of(profiles, rite_stages)


def _rules_table(level: CheckLevel) -> list[str]:
    rules = [r for r in TEXT_EVENT_RULES if _placed_here(level, r.profiles, r.rite_stages)]
    if not rules:
        return []
    lines = ["| Regra de texto | Evento | Lê em | Status | Por quê |", "|---|---|---|---|---|"]
    lines += [f"| [`{r.rule_id}`](events.md#eventos-lidos-do-texto-dos-documentos) | `{r.event_type}` | {', '.join(f'`{k}`' for k in r.document_kinds)} "
              f"| {r.status} | {r.rationale} |" for r in rules]
    return lines + [""]


def _skipped_rules(level: CheckLevel) -> list[str]:
    """In a rite stage: the AC rules that stop reading here, so it is visible what is no longer searched."""
    if not level.rite_stages or set(level.rite_stages) == set(RITE_STAGES):
        return []
    skipped = [r.rule_id for r in TEXT_EVENT_RULES if AC_PROFILE in r.profiles and not level.rite_stages & set(r.rite_stages)]
    return [f"Não procurado neste estágio: {', '.join(f'`{rule}`' for rule in skipped)}.\n"] if skipped else []


def _variables_line(level: CheckLevel) -> list[str]:
    variables = [v.key for v in VARIABLES if _placed_here(level, v.applies_to, RITE_STAGES)]
    return [f"Variáveis: {', '.join(f'[`{key}`](variables.md#variáveis)' for key in variables)}.\n"] if variables else []


def _test_link(module: str) -> str:
    file_name, _, test_class = module.partition(".")
    return f"[`{test_class or file_name}`]({_PACKAGE}/tests/{file_name}.py)"
