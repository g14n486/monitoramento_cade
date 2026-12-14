"""Documentation generated from the registries, so it can never drift from the code that decides.

``triggers.md``, ``premises.md`` and ``variables.md`` are rendered from the trigger, premise and variable
registries. A test (and ``case-timeline-builder docs --check``) fails when the files in the repository differ.
"""

from itertools import groupby
from pathlib import Path

from case_timeline_builder.docs_check_levels import render_check_levels
from case_timeline_builder.events.text_rules import TEXT_EVENT_RULES
from case_timeline_builder.domain.case_profiles import PROFILES
from case_timeline_builder.extraction.values.extractors import EXTRACTORS
from case_timeline_builder.logic_fingerprint import logic_fingerprint
from case_timeline_builder.domain.premises import PREMISES, Coverage
from case_timeline_builder.extraction.search_scope import OBSERVATION_DOCUMENT_KINDS, PARTICIPATION_DOCUMENT_KINDS
from case_timeline_builder.domain.timeline_entry import FILLED, TO_FILL
from case_timeline_builder.domain.trigger import Trigger, TriggerStatus
from case_timeline_builder.triggers import ALL_TRIGGERS
from case_timeline_builder.domain.variables import VARIABLES

DOCS_DIR_DEFAULT = "docs/case-timeline-builder"
_HEADER = "<!-- Gerado por `case-timeline-builder docs` a partir dos registros. Não edite à mão. -->\n"
_BREADCRUMB = "[Documentação](../README.md) › [case-timeline-builder](README.md)"
_SECTION_TITLES = {"case_type": "Tipo cadastral do processo", "document_title": "Documentos pelo título do protocolo", "movement": "Andamentos"}


def generated_documents() -> dict[str, str]:
    return {"triggers.md": _render_triggers(), "premises.md": _render_premises(), "variables.md": _render_variables(), "events.md": _render_events(), "extraction.md": _render_extraction(),
            "verificacoes_por_tipo.md": render_check_levels(_opening("Verificações por tipo de caso"))}


def _opening(title: str) -> str:
    """The generated-file notice, the way back up the documentation tree, and the title."""
    return f"{_HEADER}\n{_BREADCRUMB} › {title}\n\n# {title}\n"


def write_docs(directory: Path) -> list[str]:
    directory.mkdir(parents=True, exist_ok=True)
    documents = generated_documents()
    for name, content in documents.items():
        (directory / name).write_text(content, encoding="utf-8")
    return sorted(documents)


def check_docs(directory: Path) -> list[str]:
    """Names of generated files that are missing or differ from the registries."""
    return sorted(name for name, content in generated_documents().items()
                  if not (directory / name).is_file() or (directory / name).read_text(encoding="utf-8") != content)


def _code(text: str) -> str:
    return "`" + text.replace("|", "\\|") + "`"


def _render_triggers() -> str:
    observed = sum(bool(trigger.real_samples) for trigger in ALL_TRIGGERS)
    lines = [
        _opening("Gatilhos"),
        f"{len(ALL_TRIGGERS)} gatilhos: {observed} **observados** (têm amostra real) e {len(ALL_TRIGGERS) - observed} **hipóteses** (só vêm da referência; cada linha que geram carrega `trigger_status = {TriggerStatus.HYPOTHESIS.value}`).",
        f"Impressão digital da lógica (gatilhos, regras de texto, leitura por perfil e variáveis): `{logic_fingerprint(ALL_TRIGGERS)}`.\n",
        "O padrão (regex) é escrito para o texto **normalizado** (minúsculas, sem acentos) e a linha guarda o trecho original que casou. "
        "Um gatilho de título nomeia o **tipo de documento**; os demais gravam valores direto dos metadados. "
        "Quando dois gatilhos casam o mesmo registro e decidem a mesma coisa, vale o que o outro lista em `supersedes`; o teste do registro rejeita sobreposição sem precedência declarada.\n",
    ]
    for prefix, group in groupby(ALL_TRIGGERS, key=lambda trigger: trigger.trigger_id.split(".")[0]):
        triggers = list(group)
        lines += [f"## {_SECTION_TITLES.get(prefix, prefix)}\n", "| Gatilho | Status | Tipo de documento | Preenche | Precedência | Premissas |", "|---|---|---|---|---|---|"]
        lines += [_table_row(trigger) for trigger in triggers]
        lines.append("")
        lines += [_trigger_detail(trigger) for trigger in triggers]
    return "\n".join(lines) + "\n"


def _table_row(trigger: Trigger) -> str:
    return (f"| {_code(trigger.trigger_id)} | {trigger.status.value} | {_code(trigger.document_kind) if trigger.document_kind else '—'} "
            f"| {', '.join(_code(f.variable) for f in trigger.fills) or '—'} | {', '.join(_code(i) for i in trigger.supersedes) or '—'} | {', '.join(trigger.premises)} |")


def _trigger_detail(trigger: Trigger) -> str:
    lines = [f"### {trigger.trigger_id} (v{trigger.version}, {trigger.status.value})", f"- Padrão: {_code(trigger.pattern.pattern)}", f"- Por quê: {trigger.rationale}"]
    for fill in trigger.fills:
        parts = [f"{k}={v}" for k, v in fill.literals] + [f"{k}←{g}" for k, g in fill.captured] + ([f"{fill.unit_as}←unidade do andamento"] if fill.unit_as else [])
        lines.append(f"- Preenche {_code(fill.variable)}: " + ", ".join(parts))
    for title, samples in (("amostra real", trigger.real_samples), ("exemplo sintético", trigger.synthetic_positives), ("não deve casar", trigger.negatives)):
        lines += [f"- {title}: {_code(sample)}" for sample in samples]
    return "\n".join(lines) + "\n"


def _render_premises() -> str:
    cited_by_triggers = {p.premise_id: [t.trigger_id for t in ALL_TRIGGERS if p.premise_id in t.premises] for p in PREMISES}
    cited_by_variables = {p.premise_id: [v.key for v in VARIABLES if p.premise_id in v.premises] for p in PREMISES}
    lines = [_opening("Premissas"),
             "Cada premissa é uma afirmação interpretativa extraída da referência documental (seção indicada). Gatilhos e variáveis citam as premissas em que se apoiam; "
             "a cobertura diz como a premissa é honrada: por gatilhos, pelo catálogo de variáveis, por restrição de desenho ou ainda não (lacuna).\n",
             "| Premissa | Seção | Cobertura | Gatilhos | Variáveis |", "|---|---|---|---|---|"]
    for premise in PREMISES:
        triggers = ", ".join(_code(t) for t in cited_by_triggers[premise.premise_id]) or "—"
        variables = ", ".join(_code(v) for v in cited_by_variables[premise.premise_id]) or "—"
        lines.append(f"| **{premise.premise_id}** {premise.text} | {premise.reference_section} | {premise.coverage.value} | {triggers} | {variables} |")
    lines += ["", "## Lacunas conhecidas\n"] + [f"- **{p.premise_id}** ainda não é honrada: {p.text}" for p in PREMISES if p.coverage is Coverage.PENDING]
    return "\n".join(lines) + "\n"


def _render_variables() -> str:
    lines = [_opening("Variáveis e perfis"),
             "Cada variável é preenchida a partir de documentos específicos. Onde há **tipos de documento-fonte**, cada peça daquele tipo vira uma linha *a preencher* "
             f"(`{TO_FILL}`) apontando a peça; onde não há, os gatilhos já gravam o valor a partir dos metadados (`{FILLED}`). "
             "Uma variável só gera linhas para os perfis em que se aplica (P-20).\n",
             "## Perfis\n", "| Perfil | Descrição |", "|---|---|"]
    lines += [f"| `{p.name}` | {p.description} |" for p in PROFILES.values()]
    lines += ["", "## Variáveis\n", "| Variável | O que representa | Valor esperado | Perfis | Documentos-fonte (a preencher) | Premissas |", "|---|---|---|---|---|---|"]
    lines += [f"| {_code(v.key)} | {v.description} | {v.expected_value} | {', '.join(v.applies_to)} | {', '.join(_code(k) for k in v.source_document_kinds) or '—'} | {', '.join(v.premises)} |"
              for v in VARIABLES]
    return "\n".join(lines) + "\n"


def _render_events() -> str:
    lines = [_opening("Cronologia de fatos (eventos)"),
             "Cada evento é um fato **datado** com o documento ou andamento que o prova (`case_timeline_events`). A data é a do documento ou do andamento (P-29); "
             "o tipo cadastral só entra como último recurso, datado da coleta. Consultas: `case-timeline-builder chronology [processo] [--type] [--attribute] [--as-of AAAA-MM-DD]` "
             "e as views `v_case_timeline_chronology`, `v_case_timeline_rite_history`, `v_case_timeline_class_history`.\n",
             "## Eventos lidos de títulos, andamentos e do tipo cadastral\n", "| Gatilho | Evento | Atributo | Valor | Status | Amostras reais |", "|---|---|---|---|---|---|"]
    for trigger in ALL_TRIGGERS:
        for declared in trigger.events:
            value = f"grupo `{declared.to_group}`" if declared.to_group else _code(declared.to_value or "—")
            samples = ", ".join(_code(x) for x in trigger.real_samples) or "nenhuma (hipótese)"
            lines.append(f"| {_code(trigger.trigger_id)} | {_code(declared.event_type)} | {_code(declared.attribute or '—')} | {value} | {trigger.status} | {samples} |")
    lines += ["", "## Eventos lidos do texto dos documentos\n", "Só nos casos dos perfis, no rito vigente (o que os documentos anteriores decidiram) e nos tipos de documento listados; a hierarquia está em [verificacoes_por_tipo.md](verificacoes_por_tipo.md); o primeiro achado por regra e documento vira o evento. As regras e as amostras ficam em "
              "`events/sinais_de_texto.csv` e `events/amostras_de_sinais.csv`; uma amostra real que a regra não casa, ou uma negativa que casa, impede o carregamento.\n",
              "| Regra | Evento | Atributo | Perfis | Rito vigente | Tipos de documento | Status | Por quê | Amostras |", "|---|---|---|---|---|---|---|---|---|"]
    for rule in TEXT_EVENT_RULES:
        samples = ", ".join(_code(x) for x in (*rule.real_samples, *rule.synthetic_positives))
        lines.append(f"| {_code(rule.rule_id)} | {_code(rule.event_type)} | {_code(rule.attribute)} | {', '.join(rule.profiles)} | {', '.join(rule.rite_stages)} | {', '.join(_code(k) for k in rule.document_kinds)} | {rule.status} | {rule.rationale} | {samples} |")
    lines += ["", "## Mudanças derivadas\n",
              "- `classe_convertida` (P-30): duas instaurações datadas com classes diferentes (PP, IA, PA); a mudança aponta o documento da instauração posterior e diz de qual classe veio.",
              "- `rito_convertido` (P-31): dois `rito_adotado` com valores diferentes, ou uma conversão explícita lida do texto. Nenhum caso coletado tem conversão ainda: a regra explícita é hipótese.",
              "- `--as-of`: vale o fato mais forte e não posterior à data. Rito: adoção ou conversão, depois pedido da parte, depois tipo cadastral; classe: instauração ou conversão, depois tipo cadastral."]
    return "\n".join(lines) + "\n"


def _render_extraction() -> str:
    lines = [_opening("Extração de valores e busca de participações"),
             "Os documentos baixados têm o texto lido (camada de texto do PDF, sem OCR e sem IA). Um valor extraído é **sempre guardado**, mesmo sem dono provado: "
             "fica com os candidatos (as partes citadas na mesma linha, parágrafo, documento ou, por último, as do processo).\n",
             "## Extratores\n", "| Extrator | Tipo de valor | Status | Por quê | Amostras |", "|---|---|---|---|---|"]
    for e in EXTRACTORS:
        samples = ", ".join(_code(x) for x in (*e.real_samples, *e.synthetic_positives))
        lines.append(f"| {_code(e.extractor_id)} | {_code(e.kind)} | {e.status} | {e.rationale} | {samples} |")
    lines += ["", "## Documentos lidos para identificar as partes (CNPJ, CNAE, valores…)\n", "| Perfil | Tipos de documento |", "|---|---|"]
    lines += [f"| `{profile}` | {', '.join(_code(k) for k in kinds)} |" for profile, kinds in OBSERVATION_DOCUMENT_KINDS.items()]
    lines += ["", "## Documentos lidos para achar consultorias e escritórios\n",
              "Títulos e andamentos são sempre pesquisados. O texto só é lido nos tipos abaixo, que mudam com o perfil do caso e com o tipo da entidade no dicionário.\n",
              "| Perfil | Tipo da entidade | Tipos de documento |", "|---|---|---|"]
    lines += [f"| `{profile}` | `{kind}` | {', '.join(_code(k) for k in kinds)} |"
              for profile, by_kind in PARTICIPATION_DOCUMENT_KINDS.items() for kind, kinds in by_kind.items()]
    return "\n".join(lines) + "\n"
