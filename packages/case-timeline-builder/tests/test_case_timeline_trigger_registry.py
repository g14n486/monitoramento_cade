import re
import unittest
from collections import Counter
from dataclasses import replace

from case_timeline_builder.domain.case_profiles import CLASS_TO_PROFILE, PROFILES
from case_timeline_builder.logic_fingerprint import logic_fingerprint
from case_timeline_builder.domain.premises import PREMISE_IDS, PREMISES, Coverage
from case_timeline_builder.domain.source_records import SourceKind
from case_timeline_builder.domain.trigger import TriggerStatus
from case_timeline_builder.triggers import ALL_TRIGGERS
from case_timeline_builder.domain.variables import VARIABLES, VARIABLES_BY_KEY

ANY_E_MAIL = re.compile(r"\S+@\S+")
ANONYMIZED_E_MAIL = re.compile(r"@exemplo\.")


class TriggerRegistryTests(unittest.TestCase):
    def test_trigger_ids_are_unique(self) -> None:
        duplicated = [i for i, count in Counter(t.trigger_id for t in ALL_TRIGGERS).items() if count > 1]
        self.assertEqual(duplicated, [])

    def test_every_trigger_is_testable_because_it_has_a_positive_sample(self) -> None:
        self.assertEqual([t.trigger_id for t in ALL_TRIGGERS if not (t.real_samples or t.synthetic_positives)], [])

    def test_every_sample_matches_and_no_negative_sample_matches(self) -> None:
        for trigger in ALL_TRIGGERS:
            for sample in (*trigger.real_samples, *trigger.synthetic_positives):
                with self.subTest(trigger=trigger.trigger_id, sample=sample):
                    self.assertIsNotNone(trigger.match(sample))
            for sample in trigger.negatives:
                with self.subTest(trigger=trigger.trigger_id, negative=sample):
                    self.assertIsNone(trigger.match(sample))

    def test_real_samples_contain_no_personal_e_mail_address(self) -> None:
        leaks = [(t.trigger_id, a) for t in ALL_TRIGGERS for s in t.real_samples for a in ANY_E_MAIL.findall(s) if not ANONYMIZED_E_MAIL.search(a)]
        self.assertEqual(leaks, [])

    def test_a_trigger_is_observed_only_while_a_real_sample_supports_it(self) -> None:
        for trigger in ALL_TRIGGERS:
            expected = TriggerStatus.OBSERVED if trigger.real_samples else TriggerStatus.HYPOTHESIS
            with self.subTest(trigger=trigger.trigger_id):
                self.assertEqual(trigger.status, expected)
        self.assertEqual(replace(ALL_TRIGGERS[0], suspended=True).status, TriggerStatus.SUSPENDED)

    def test_every_trigger_cites_existing_premises_and_a_rationale(self) -> None:
        for trigger in ALL_TRIGGERS:
            with self.subTest(trigger=trigger.trigger_id):
                self.assertTrue(trigger.premises and set(trigger.premises) <= PREMISE_IDS)
                self.assertTrue(trigger.rationale.strip())

    def test_overlapping_triggers_always_declare_which_one_wins(self) -> None:
        for trigger in ALL_TRIGGERS:
            for sample in (*trigger.real_samples, *trigger.synthetic_positives):
                firing = [other for other in ALL_TRIGGERS if other.source is trigger.source and other.match(sample) and other.claims & trigger.claims]
                superseded = {i for other in firing for i in other.supersedes}
                unresolved = {other.trigger_id for other in firing if other.trigger_id not in superseded} - {trigger.trigger_id}
                with self.subTest(trigger=trigger.trigger_id, sample=sample):
                    self.assertEqual(unresolved, set())

    def test_superseded_triggers_exist(self) -> None:
        known = {t.trigger_id for t in ALL_TRIGGERS}
        self.assertEqual([(t.trigger_id, o) for t in ALL_TRIGGERS for o in t.supersedes if o not in known], [])

    def test_a_trigger_does_one_thing_it_names_a_document_kind_or_fills_variables(self) -> None:
        for trigger in ALL_TRIGGERS:
            if trigger.source is SourceKind.DOCUMENT_TITLE:
                self.assertTrue(trigger.document_kind, trigger.trigger_id)
                self.assertFalse(trigger.fills, trigger.trigger_id)
            else:
                self.assertFalse(trigger.document_kind, trigger.trigger_id)


class VariableCatalogTests(unittest.TestCase):
    def test_variable_keys_are_unique_and_self_describing(self) -> None:
        self.assertEqual(len(VARIABLES), len(VARIABLES_BY_KEY))
        self.assertTrue(all(v.description.strip() and v.expected_value.strip() for v in VARIABLES))

    def test_variables_only_name_known_profiles(self) -> None:
        self.assertEqual({p for v in VARIABLES for p in v.applies_to} - set(PROFILES), set())
        self.assertEqual(set(CLASS_TO_PROFILE.values()) - set(PROFILES), set())

    def test_every_source_document_kind_is_produced_by_some_trigger(self) -> None:
        produced = {t.document_kind for t in ALL_TRIGGERS if t.document_kind}
        missing = [(v.key, k) for v in VARIABLES for k in v.source_document_kinds if k not in produced]
        self.assertEqual(missing, [])

    def test_every_filled_variable_exists(self) -> None:
        unknown = [(t.trigger_id, f.variable) for t in ALL_TRIGGERS for f in t.fills if f.variable not in VARIABLES_BY_KEY]
        self.assertEqual(unknown, [])

    def test_every_variable_has_a_way_to_be_filled(self) -> None:
        filled = {f.variable for t in ALL_TRIGGERS for f in t.fills}
        self.assertEqual([v.key for v in VARIABLES if not v.source_document_kinds and not v.filled_from_case_data and v.key not in filled], [])


class PremiseRegistryTests(unittest.TestCase):
    def test_premise_ids_are_unique_and_cite_a_reference_section(self) -> None:
        self.assertEqual(len(PREMISE_IDS), len(PREMISES))
        self.assertTrue(all(p.reference_section.startswith(("§", "decisão do projeto")) for p in PREMISES))

    def test_a_premise_covered_by_triggers_or_variables_is_cited_by_one(self) -> None:
        cited = {p for t in ALL_TRIGGERS for p in t.premises} | {p for v in VARIABLES for p in v.premises}
        uncovered = [p.premise_id for p in PREMISES if p.coverage in (Coverage.TRIGGERS, Coverage.VARIABLES) and p.premise_id not in cited]
        self.assertEqual(uncovered, [])


class LogicFingerprintTests(unittest.TestCase):
    def test_the_fingerprint_changes_with_the_source_the_fills_and_the_logic_version(self) -> None:
        base = logic_fingerprint(ALL_TRIGGERS)
        other_source = (replace(ALL_TRIGGERS[0], source=SourceKind.MOVEMENT),) + ALL_TRIGGERS[1:]
        other_fills = (replace(ALL_TRIGGERS[0], fills=()),) + ALL_TRIGGERS[1:]
        self.assertNotEqual(base, logic_fingerprint(other_source))
        self.assertNotEqual(base, logic_fingerprint(other_fills))
        self.assertNotEqual(base, logic_fingerprint(ALL_TRIGGERS, logic_version="next"))

    def test_the_fingerprint_ignores_the_order_of_triggers(self) -> None:
        self.assertEqual(logic_fingerprint(ALL_TRIGGERS), logic_fingerprint(tuple(reversed(ALL_TRIGGERS))))


if __name__ == "__main__":
    unittest.main()
