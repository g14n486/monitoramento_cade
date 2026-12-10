"""The checks are organised from the general to the specific: every case, then the AC, then the AC in each rite stage."""

import importlib
import re
import unittest
from pathlib import Path

from case_timeline_builder.domain.case_profiles import PROFILES, UNKNOWN_PROFILE
from case_timeline_builder.docs_generator import DOCS_DIR_DEFAULT, generated_documents
from case_timeline_builder.domain.check_levels import CHECK_LEVELS, INFRASTRUCTURE_TESTS, levels_of
from case_timeline_builder.domain.event_vocabulary import RITE_STAGES
from case_timeline_builder.domain.variables import VARIABLES
from case_timeline_builder.events.text_rules import TEXT_EVENT_RULES

TESTS_DIR = Path(__file__).parent
DOCS = Path(__file__).resolve().parents[3] / DOCS_DIR_DEFAULT
RELATIVE_LINK = re.compile(r"\]\((?!https?:|#)([^)#]+)(?:#[^)]*)?\)")
EVERY_PROFILE = tuple(PROFILES)


def placed(rule_id: str) -> tuple[str, ...]:
    (rule,) = (r for r in TEXT_EVENT_RULES if r.rule_id == rule_id)
    return tuple(level.key for level in levels_of(rule.profiles, rule.rite_stages))


class CheckLevelTests(unittest.TestCase):
    def test_a_check_for_every_case_is_general(self) -> None:
        self.assertEqual(placed("transito_em_julgado.certidao"), ("geral",))

    def test_a_check_of_every_ac_whatever_its_rite_sits_at_the_ac_level(self) -> None:
        self.assertEqual(placed("rito_adotado.ementa"), ("ac",))

    def test_the_conversion_to_ordinary_is_not_searched_in_an_ac_already_ordinary(self) -> None:
        self.assertEqual(placed("rito_conversao.explicita"), ("ac_sem_rito", "ac_sumario"))

    def test_the_unknown_profile_reads_what_the_ac_reads_without_becoming_a_level_of_its_own(self) -> None:
        self.assertEqual(tuple(level.key for level in levels_of(("ac", UNKNOWN_PROFILE), RITE_STAGES)), ("ac",))

    def test_a_check_spanning_two_branches_appears_in_each(self) -> None:
        self.assertEqual(tuple(level.key for level in levels_of(("pp", "ia", "pa", "apac"), RITE_STAGES)), ("conduta", "outros"))

    def test_every_known_profile_belongs_to_exactly_one_branch_below_the_general_level(self) -> None:
        branches = [level for level in CHECK_LEVELS if level.parent == "geral"]
        for profile in set(EVERY_PROFILE) - {UNKNOWN_PROFILE}:
            self.assertEqual(len([b for b in branches if profile in b.profiles]), 1, profile)

    def test_every_rule_and_variable_has_a_level(self) -> None:
        for rule in TEXT_EVENT_RULES:
            self.assertTrue(levels_of(rule.profiles, rule.rite_stages), rule.rule_id)
        for variable in VARIABLES:
            self.assertTrue(levels_of(variable.applies_to, RITE_STAGES), variable.key)

    def test_every_level_points_at_test_modules_and_classes_that_exist(self) -> None:
        for level in CHECK_LEVELS:
            self.assertTrue(level.tests, level.key)
            for name in level.tests:
                module_name, _, class_name = name.partition(".")
                module = importlib.import_module(module_name)
                self.assertTrue(not class_name or hasattr(module, class_name), f"{level.key}: {name}")

    def test_every_test_file_is_placed_in_a_level_or_named_as_infrastructure(self) -> None:
        named = {name.partition(".")[0] for level in CHECK_LEVELS for name in level.tests} | set(INFRASTRUCTURE_TESTS)
        self.assertEqual(sorted(path.stem for path in TESTS_DIR.glob("test_*.py") if path.stem not in named), [])

    def test_every_relative_link_of_the_generated_pages_points_at_a_file_that_exists(self) -> None:
        for page, content in generated_documents().items():
            for target in RELATIVE_LINK.findall(content):
                self.assertTrue((DOCS / target).resolve().exists(), f"{page}: {target}")

    def test_every_level_but_the_general_has_a_known_parent(self) -> None:
        keys = {level.key for level in CHECK_LEVELS}
        self.assertEqual([level.key for level in CHECK_LEVELS if not level.parent], ["geral"])
        self.assertTrue(all(level.parent in keys for level in CHECK_LEVELS if level.parent))


if __name__ == "__main__":
    unittest.main()
