import unittest

from cade_case_store.models import ParsedMovement
from sei_collector.portal.movement_analyzer import analyze_movements


def movement(order: int, description: str, occurred_at: str = "2026-12-01T10:00:00") -> ParsedMovement:
    return ParsedMovement(order, f"id-{order}", occurred_at, "SG", description)


def newest_first(*descriptions: str) -> tuple[ParsedMovement, ...]:
    return tuple(movement(order, text) for order, text in enumerate(descriptions))


class MovementAnalyzerTests(unittest.TestCase):
    def test_external_access_grant_names_the_recipient_and_the_e_mail_domain(self) -> None:
        analysis = analyze_movements(newest_first(
            "Disponibilizado acesso externo para Ana Paula Souza (Ana.Paula@Escritorio.adv.br) até 15/08/2040 (5000 dias).",
        ))
        access = analysis.external_accesses[0]
        self.assertEqual(
            (access.recipient_name, access.email, access.email_domain, access.access_status),
            ("Ana Paula Souza", "ana.paula@escritorio.adv.br", "escritorio.adv.br", "granted"),
        )
        self.assertEqual(analysis.movements[0].event_category, "external_access_granted")

    def test_revoked_access_is_recorded_as_revoked(self) -> None:
        analysis = analyze_movements(newest_first("Cancelada disponibilização de acesso externo para Ana (ana@x.adv.br)"))
        self.assertEqual(analysis.external_accesses[0].access_status, "revoked")

    def test_cancelled_document_ids_are_collected(self) -> None:
        analysis = analyze_movements(newest_first("Cancelado documento 1234567 por erro material"))
        self.assertEqual(analysis.cancelled_document_ids, frozenset({"1234567"}))
        self.assertEqual(analysis.movements[0].event_category, "document_cancelled")
        self.assertEqual(analysis.movements[0].referenced_document_id, "1234567")

    def test_restricted_appendix_outranks_document_moves_in_related_cases(self) -> None:
        analysis = analyze_movements(newest_first(
            "Documento 1861446 (DRE) movido para o processo 08700.011815/2026-86. Documento restrito.",
            "Gerado apartado de acesso restrito ao Cade e às Requerentes sob o nº 08700.011815/2026-86.",
        ))
        self.assertEqual(
            [(r.formatted_number, r.relation_type) for r in analysis.related_cases],
            [("08700.011815/2026-86", "restricted_appendix")],
        )

    def test_restricted_appendix_wordings_seen_in_the_portal_are_all_recognized(self) -> None:
        # Real wordings: "sob nº", "sob o n.º" and "sob o nº" (the collector once matched only the last).
        analysis = analyze_movements(newest_first(
            "Gerado apartado de acesso restrito ao Cade e às Requerentes sob nº 08700.004007/2026-62",
            "Gerado apartado de acesso restrito à Empresa Exemplo S.A sob o n.º 08700.008683/2026-13.",
        ))
        self.assertEqual(
            sorted((r.formatted_number, r.relation_type) for r in analysis.related_cases),
            [("08700.004007/2026-62", "restricted_appendix"), ("08700.008683/2026-13", "restricted_appendix")],
        )
        self.assertEqual([m.event_category for m in analysis.movements], ["restricted_appendix_created"] * 2)

    def test_document_references_are_extracted_for_registration_and_signature(self) -> None:
        analysis = analyze_movements(newest_first(
            "Registro de documento externo público 1862550 (Publicação no DOU)",
            "Assinado Documento 1862333 (Edital 938) por alden.sousa",
            "Processo recebido na unidade",
        ))
        self.assertEqual([m.referenced_document_id for m in analysis.movements], ["1862550", "1862333", ""])
        self.assertEqual(
            [m.event_category for m in analysis.movements],
            ["document_registered", "document_signed", "unit_transfer"],
        )

    def test_routine_unit_conclusion_does_not_archive_the_case(self) -> None:
        analysis = analyze_movements(newest_first("Conclusão do processo na unidade", "Reabertura do processo na unidade"))
        self.assertEqual(analysis.case_status, "active")

    def test_a_reopening_in_a_unit_is_named_for_the_unit_not_for_the_case(self) -> None:
        analysis = analyze_movements(newest_first("Reabertura do processo na unidade"))
        self.assertEqual(analysis.movements[0].event_category, "unit_reopened")

    def test_archived_case_reopened_later_is_active_again(self) -> None:
        archived = analyze_movements(newest_first("Processo arquivado", "Processo recebido na unidade"))
        reopened = analyze_movements(newest_first("Reabertura do processo na unidade", "Processo arquivado"))
        self.assertEqual((archived.case_status, reopened.case_status), ("archived", "active"))


class AnnexationTests(unittest.TestCase):
    """Real phrases, read in the receiving process (08700.004588/2020-47 and 08700.009531/2022-04): the last movement of a pair decides."""

    def test_a_process_annexed_and_never_detached_is_annexed(self) -> None:
        analysis = analyze_movements(newest_first("Processo 08700.006672/2020-03 anexado"))
        self.assertEqual([(r.formatted_number, r.relation_type) for r in analysis.related_cases], [("08700.006672/2020-03", "annexed")])

    def test_the_last_of_several_attachments_and_detachments_in_the_same_minute_wins(self) -> None:
        # newest first, as the portal lists them (08700.009531/2022-04, 12/01/2023 16:50-17:08)
        analysis = analyze_movements(newest_first(
            "Processo 08700.000271/2022-01 desanexado. erro técnico",
            "Processo 08700.000271/2022-01 anexado",
            "Processo 08700.000271/2022-01 desanexado. erro técnico",
            "Processo 08700.000271/2022-01 desanexado. restrição - erro técnico",
            "Processo 08700.000271/2022-01 anexado",
            "Processo 08700.000271/2022-01 anexado",
            "Processo 08700.000271/2022-01 desanexado. processo restrito",
            "Processo 08700.000271/2022-01 anexado"))
        self.assertEqual(analysis.related_cases, ())

    def test_an_annexation_is_kept_beside_another_link_to_the_same_process(self) -> None:
        """Annexation is a fact of its own, not a rank among links: an appendix that was later annexed keeps both rows."""
        analysis = analyze_movements(newest_first("Processo 08700.000727/2021-44 anexado",
                                                  "Gerado apartado restrito sob nº 08700.000727/2021-44"))
        self.assertEqual(sorted(r.relation_type for r in analysis.related_cases), ["annexed", "restricted_appendix"])

    def test_a_document_attached_by_mistake_is_not_an_annexation(self) -> None:
        analysis = analyze_movements(newest_first("Cancelado documento 0890995 (Questionário). Documento anexado erroneamente. Anexei outro em PDF"))
        self.assertEqual(analysis.related_cases, ())

    def test_annexation_movements_have_their_own_category(self) -> None:
        analysis = analyze_movements(newest_first("Processo 08700.000271/2022-01 desanexado. erro técnico", "Processo 08700.000271/2022-01 anexado"))
        self.assertEqual([m.event_category for m in analysis.movements], ["process_detached", "process_annexed"])


if __name__ == "__main__":
    unittest.main()
