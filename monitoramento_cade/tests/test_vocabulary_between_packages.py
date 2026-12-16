"""The consolidation may not import the builder, so it keeps copies of the builder's words. These tests say when a copy drifts.

docs/vocabulario.md lists the words; this file is what keeps the two packages saying the same ones.
"""

import re
import unittest

from case_consolidation import evidence_vocabulary as consolidation
from case_consolidation.consolidated_schema import CONSOLIDATED_DDL
from case_timeline_builder.domain import event_vocabulary as builder
from case_consolidation.reference_tables import read_document_categories, read_stages
from case_timeline_builder.analysis.case_summary import DEE_UNIT
from case_timeline_builder.domain.author_roles import AUTHOR_ROLES, SUPERINTENDENCE, TRIBUNAL
from case_timeline_builder.domain.source_records import SourceKind
from case_timeline_builder.events.text_rules import TEXT_EVENT_RULES
from case_timeline_builder.triggers import ALL_TRIGGERS
from sei_collector.portal.movement_analyzer import _CATEGORY_RULES
from case_consolidation.name_keys import name_key
from case_timeline_ai_filler.leitura.vocabulario import ALL_DECISIONS, CATEGORIES
from case_timeline_builder.extraction.parties.parties import party_key


def _allowed_values(column: str) -> tuple[str, ...]:
    match = re.search(rf"\b{column}\b[^,]*?CHECK \({column} IN \(([^)]*)\)\)", CONSOLIDATED_DDL)
    assert match, f"no CHECK on {column}"
    return tuple(re.findall(r"'([^']*)'", match[1]))


class VocabularyBetweenPackagesTests(unittest.TestCase):
    def test_rite_and_complexity_events_are_the_builders(self) -> None:
        self.assertEqual(consolidation.RITE_EVENT_TYPES, (builder.RITE_CHANGED, builder.RITE_ADOPTED, builder.RITE_REQUESTED))
        self.assertEqual(consolidation.COMPLEXITY_EVENT_TYPES, (builder.COMPLEXITY_DECLARED,))

    def test_each_decision_event_names_the_body_that_decides_in_the_builders_words(self) -> None:
        self.assertEqual(consolidation.DECIDER_OF_EVENT, {builder.SG_DECISION: SUPERINTENDENCE, builder.PLENARY_DECISION: TRIBUNAL})
        self.assertEqual(_allowed_values("decisor"), ("", SUPERINTENDENCE, TRIBUNAL))

    def test_the_outcomes_the_consolidated_base_accepts_are_the_builders_closed_list(self) -> None:
        self.assertEqual(_allowed_values("resultado"), ("", *builder.OUTCOMES))


class ReadingVocabularyTests(unittest.TestCase):
    """The reading by document speaks the consolidation's categories and keeps every outcome the builder writes."""

    def test_the_categories_a_reading_may_give_are_the_consolidations(self) -> None:
        self.assertEqual(set(CATEGORIES), set(read_document_categories().values()))

    def test_every_outcome_of_the_builder_can_be_read(self) -> None:
        self.assertEqual(set(builder.OUTCOMES) - set(ALL_DECISIONS), set())

    def test_the_consolidations_name_key_is_the_builders(self) -> None:
        for name in ("TIM S A", "Tim S.A.", "TIM S/A", "Ação Comércio Ltda.", "Clube SAF", "  Banca   Exemplo  ", "Ébano-Ímpar EIRELI", "ME", "Beta ME"):
            self.assertEqual(name_key(name), party_key(name), name)


class EditedTablesTests(unittest.TestCase):
    """The stages and the document categories are edited by hand: every name in them must be one the builder writes."""

    def test_every_event_a_stage_waits_for_is_one_the_builder_produces_or_the_registration(self) -> None:
        produced = ({fill.event_type for trigger in ALL_TRIGGERS for fill in trigger.events} | {rule.event_type for rule in TEXT_EVENT_RULES}
                    | {builder.CLASS_CHANGED, builder.RITE_CHANGED, consolidation.REGISTRATION})
        named = {proof.name for stage in read_stages() for proof in stage.proofs if proof.kind == "evento"}
        self.assertEqual(named - produced, set())

    def test_every_kind_of_document_named_is_one_the_builder_classifies(self) -> None:
        kinds = {trigger.document_kind for trigger in ALL_TRIGGERS if trigger.document_kind}
        in_stages = {proof.name for stage in read_stages() for proof in stage.proofs if proof.kind == "documento"}
        self.assertEqual(in_stages - kinds, set())
        self.assertEqual(set(read_document_categories()) - kinds, set())

    def test_every_kind_of_document_the_builder_classifies_has_a_category(self) -> None:
        kinds = {trigger.document_kind for trigger in ALL_TRIGGERS if trigger.document_kind}
        self.assertEqual(kinds - set(read_document_categories()), set())

    def test_bodies_and_authors_are_author_roles(self) -> None:
        named = {stage.body for stage in read_stages()} | {proof.author_role for stage in read_stages() for proof in stage.proofs if proof.author_role}
        self.assertEqual(named - set(AUTHOR_ROLES), set())

    def test_the_other_words_the_consolidation_copies_are_the_builders_and_the_collectors(self) -> None:
        self.assertEqual(consolidation.SG_INSTRUCTION_CLOSED, builder.PHASE_CLOSED)
        self.assertEqual(consolidation.DEE_UNIT, DEE_UNIT)
        self.assertEqual(consolidation.CASE_HEADER, SourceKind.CASE_HEADER.value)
        self.assertIn(consolidation.UNIT_TRANSFER, {category for category, _ in _CATEGORY_RULES})
