"""Who a document comes from, read from the unit that registered it in the SEI.

The unit says which side of the process wrote the piece: a filing through the protocol comes from outside (a party or
a third party: the unit alone cannot tell which), the Superintendência-Geral and its coordinations investigate, the
cabinets and the Plenary belong to the Tribunal, and so on. It is a first step toward knowing whose position a text
states; it never says what the text argues.
"""

EXTERNAL = "externo"
SUPERINTENDENCE = "superintendencia_geral"
TRIBUNAL = "tribunal"
ECONOMIC_STUDIES = "dee"
ATTORNEYS_OFFICE = "procuradoria"
ADMINISTRATIVE_SUPPORT = "apoio_administrativo"
OTHER_BODY = "outro_orgao"
UNKNOWN = "desconhecido"
AUTHOR_ROLES = (EXTERNAL, SUPERINTENDENCE, TRIBUNAL, ECONOMIC_STUDIES, ATTORNEYS_OFFICE, ADMINISTRATIVE_SUPPORT, OTHER_BODY, UNKNOWN)

# First match wins; the unit code is compared in upper case. Order matters: "UCD-PFE" is the attorneys' office, not a generic UCD.
# Units that sign decisions (found by reading who signs, version 15): the Presidency (PRES) and the Coordenação-Geral
# Processual (CGP, which signs the Certidão de Julgamento of the Plenary) belong to the Tribunal; the deputy
# superintendencies (SGA1, SGA2) and PRO-SG to the SG; CGCJ, CGEP and CGMA are coordinations of the PFE.
_BY_PREFIX = (
    ("PROT", EXTERNAL),
    ("DEE", ECONOMIC_STUDIES),
    ("PFE", ATTORNEYS_OFFICE), ("UCD-PFE", ATTORNEYS_OFFICE), ("ASSTEC-CGCJ", ATTORNEYS_OFFICE), ("CGCJ", ATTORNEYS_OFFICE), ("CGEP", ATTORNEYS_OFFICE),
    ("CGMA", ATTORNEYS_OFFICE),
    ("CGAA", SUPERINTENDENCE), ("UCD-CGAA", SUPERINTENDENCE), ("UCD-SG", SUPERINTENDENCE), ("GAB-SG", SUPERINTENDENCE), ("PRO-SG", SUPERINTENDENCE),
    ("SGA", SUPERINTENDENCE), ("SG", SUPERINTENDENCE),
    ("GAB", TRIBUNAL), ("PLENÁRIO", TRIBUNAL), ("PLENARIO", TRIBUNAL), ("ASSTEC-PRES", TRIBUNAL), ("UCD-PRES", TRIBUNAL), ("PRES", TRIBUNAL),
    ("CGP", TRIBUNAL),
    ("DIAP", ADMINISTRATIVE_SUPPORT), ("SECONT", ADMINISTRATIVE_SUPPORT), ("SEI", ADMINISTRATIVE_SUPPORT),
    ("MPF", OTHER_BODY),
)


def author_role(unit: str) -> str:
    code = unit.strip().upper()
    if not code:
        return UNKNOWN
    return next((role for prefix, role in _BY_PREFIX if code.startswith(prefix)), UNKNOWN)
