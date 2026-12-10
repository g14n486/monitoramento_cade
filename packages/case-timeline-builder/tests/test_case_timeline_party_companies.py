import unittest

from case_timeline_builder.extraction.parties.party_companies import cnpj_root, company_roots
from case_timeline_builder.extraction.values.observations import Observation


def cnpj(value: str, subject: str = "Empresa A S.A.", kind: str = "cnpj") -> Observation:
    return Observation(kind, value, "protocol:1", "100", 1, subject, "mesma_linha", (), "caso", value, "", "cnpj", "hypothesis")


class CompanyRootTests(unittest.TestCase):
    def test_the_root_is_the_first_eight_digits_of_the_cnpj(self) -> None:
        self.assertEqual(cnpj_root("11.222.333/0001-81"), "11222333")

    def test_head_office_and_branch_are_the_same_company(self) -> None:
        roots = company_roots([cnpj("11.222.333/0001-81"), cnpj("11.222.333/0002-62")])
        self.assertEqual(roots, {"Empresa A S.A.": "11222333"})

    def test_a_party_with_two_different_roots_is_ambiguous_and_gets_none(self) -> None:
        self.assertEqual(company_roots([cnpj("11.222.333/0001-81"), cnpj("44.555.666/0001-00")]), {})

    def test_a_cnpj_nobody_could_attribute_to_a_party_is_not_used(self) -> None:
        self.assertEqual(company_roots([cnpj("11.222.333/0001-81", subject="")]), {})

    def test_other_kinds_of_observation_are_ignored(self) -> None:
        self.assertEqual(company_roots([cnpj("4711-3/02", kind="cnae")]), {})

    def test_each_party_keeps_its_own_root(self) -> None:
        roots = company_roots([cnpj("11.222.333/0001-81"), cnpj("44.555.666/0001-00", subject="Empresa B Ltda.")])
        self.assertEqual(roots, {"Empresa A S.A.": "11222333", "Empresa B Ltda.": "44555666"})


if __name__ == "__main__":
    unittest.main()
