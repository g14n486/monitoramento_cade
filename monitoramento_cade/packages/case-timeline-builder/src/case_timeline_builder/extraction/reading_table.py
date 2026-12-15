"""What to read in each kind of case: the table ``leitura_por_perfil.csv`` beside this module.

One row per case profile and purpose: ``identificacao_das_partes`` (the documents that identify the parties: CNPJ,
CNAE, values, cited processes) and one row per kind of third party (``consultoria_economica``,
``escritorio_de_direito``: where to look for it). Every profile must have every purpose, so no case is left reading
nothing because a row was forgotten.
"""

from dataclasses import dataclass
from pathlib import Path

from case_timeline_builder.domain.dictionaries import KIND_ECONOMIC_CONSULTANCY, KIND_LAW_FIRM
from case_timeline_builder.domain.editable_tables import EditableTableError, cell_values, read_rows, require

COLUMNS = ("perfil", "finalidade", "tipos_de_documento")
PARTY_IDENTIFICATION = "identificacao_das_partes"
THIRD_PARTY_KINDS = (KIND_ECONOMIC_CONSULTANCY, KIND_LAW_FIRM)
PURPOSES = (PARTY_IDENTIFICATION, *THIRD_PARTY_KINDS)


@dataclass(frozen=True, slots=True)
class ReadingTable:
    party_identification: dict[str, tuple[str, ...]]
    third_parties: dict[str, dict[str, tuple[str, ...]]]

    def fingerprint_lines(self) -> list[str]:
        return [repr(("leitura", profile, PARTY_IDENTIFICATION, kinds)) for profile, kinds in self.party_identification.items()] + [
            repr(("leitura", profile, kind, kinds)) for profile, by_kind in self.third_parties.items() for kind, kinds in by_kind.items()]


def load_reading_table(path: Path, profiles: tuple[str, ...]) -> ReadingTable:
    rows: dict[tuple[str, str], tuple[str, ...]] = {}
    for line, row in read_rows(path, COLUMNS):
        profile, purpose = row["perfil"].strip(), row["finalidade"].strip()
        require(profile in profiles, path, line, f"perfil '{profile}' desconhecido (use {', '.join(profiles)})")
        require(purpose in PURPOSES, path, line, f"finalidade '{purpose}' desconhecida (use {', '.join(PURPOSES)})")
        require((profile, purpose) not in rows, path, line, f"{profile} / {purpose} aparece mais de uma vez")
        rows[(profile, purpose)] = cell_values(row["tipos_de_documento"])
    _require_every_purpose(path, rows, profiles)
    return ReadingTable({p: rows[(p, PARTY_IDENTIFICATION)] for p in profiles}, {p: {k: rows[(p, k)] for k in THIRD_PARTY_KINDS} for p in profiles})


def _require_every_purpose(path: Path, rows: dict[tuple[str, str], tuple[str, ...]], profiles: tuple[str, ...]) -> None:
    missing = [f"{p} / {purpose}" for p in profiles for purpose in PURPOSES if (p, purpose) not in rows]
    if missing:
        raise EditableTableError(f"{path.name}: faltam linhas para {', '.join(missing)} (todo perfil diz o que ler para cada finalidade)")
