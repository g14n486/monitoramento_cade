"""Extractors: patterns that pull a typed value out of free text. Data, with samples, like the triggers.

An extractor says only *what the value is* (a CNPJ, a CNAE, an OAB number…), never whose it is: attributing
a value to a company is a separate step that may fail, and the value is kept either way.
"""

import re
from case_timeline_builder.domain.trigger import TriggerStatus
from collections.abc import Callable
from dataclasses import dataclass

from case_timeline_builder.domain.dictionaries import normalize_cnae

_CNPJ_WEIGHTS = ((5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2), (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))


@dataclass(frozen=True, slots=True)
class Extractor:
    extractor_id: str
    kind: str
    pattern: re.Pattern[str]
    normalize: Callable[[re.Match[str]], str | None]
    rationale: str
    real_samples: tuple[str, ...] = ()
    synthetic_positives: tuple[str, ...] = ()
    negatives: tuple[str, ...] = ()

    @property
    def status(self) -> str:
        return (TriggerStatus.OBSERVED if self.real_samples else TriggerStatus.HYPOTHESIS).value


def _cnpj(match: re.Match[str]) -> str | None:
    digits = re.sub(r"\D", "", match[0])
    if len(set(digits)) == 1:
        return None
    for position, weights in enumerate(_CNPJ_WEIGHTS):
        total = sum(int(d) * w for d, w in zip(digits, weights, strict=False))
        if int(digits[12 + position]) != (0 if total % 11 < 2 else 11 - total % 11):
            return None
    return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"


def _cnae_variant(match: re.Match[str]) -> str:
    digits = re.sub(r"\D", "", match[0])
    return f"{digits[:4]}-{digits[4]}/{digits[5:]}"


def _oab(match: re.Match[str]) -> str:
    return f"{match['uf'].upper()}-{match['num'].replace('.', '')}"


EXTRACTORS: tuple[Extractor, ...] = (
    Extractor("cnpj", "cnpj", re.compile(r"(?<!\d)\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}(?!\d)"), _cnpj,
              "CNPJ com dígitos verificadores válidos; identifica a empresa sem depender do nome.",
              synthetic_positives=("CNPJ nº 11.222.333/0001-81", "11222333000181"), negatives=("CNPJ 11.222.333/0001-82", "00.000.000/0000-00")),
    Extractor("cnae_pontuado", "cnae", re.compile(r"(?<!\d)\d{4}-\d/\d{2}(?!\d)"), lambda m: normalize_cnae(m[0]),
              "CNAE subclasse (7 dígitos) no formato 4711-3/02; só o formato exato é aceito para não confundir com outros números.",
              synthetic_positives=("CNAE principal: 4711-3/02",), negatives=("processo 4711-33/02", "08700.003978/2026-95")),
    Extractor("cnae_com_pontos", "cnae", re.compile(r"(?<!\d)\d{2}\.\d{2}-\d-\d{2}(?!\d)"), lambda m: normalize_cnae(m[0]),
              "Mesmo CNAE escrito como 47.11-3-02.", synthetic_positives=("CNAE 47.11-3-02",)),
    Extractor("cnae_variante", "cnae",
              re.compile(r"(?<![\d.])(?:\d{4}-\d-\d{2}|\d{2}\.\d{2}-\d/\d{2}|\d{2}\.?\d{2}-[ ]{1,2}\d[/-]\d{2})(?![\d/-])"), _cnae_variant,
              "Grafias que misturam as duas formas exatas (1066-0-00, 61.10-8/01) ou têm espaço depois do hífen (3513- 1/00); "
              "nunca casa uma forma exata, para o mesmo código não ser lido duas vezes.",
              real_samples=("1066-0-00", "61.10-8/01", "3513- 1/00"), negatives=("4711-3/02", "47.11-3-02", "08700.003978/2026-95")),
    Extractor("setor_declarado", "setor_declarado",
              re.compile(r"Setor(?:es)?\s+econ[ôo]micos?\s+envolvidos?:[^()]{0,400}\(\s*CNAE\s*(?P<cnae>\d{4}-\d/\d{2}|\d{2}\.\d{2}-\d-\d{2})\s*\)", re.IGNORECASE),
              lambda m: normalize_cnae(m["cnae"]), "O setor que o edital declara para a operação (um só CNAE, em qualquer das duas grafias; o edital pode listar mais de um setor sob o mesmo CNAE), ao contrário dos CNAEs de todas as empresas do grupo no formulário.",
              real_samples=("Setor econômico envolvido: comércio atacadista de carnes bovinas e suínas e processados (CNAE 4634-6/01).",
                            "Setores econômicos envolvidos: comercialização de direitos de transmissão de eventos esportivos; e comercialização de direitos de publicidade, patrocínio e marketing de eventos esportivos (CNAE 93.19-1-01)."),
              synthetic_positives=("Setor econômico envolvido: varejo (CNAE 4711-3/02)",), negatives=("Setor econômico envolvido: varejo", "CNAE 4711-3/02")),
    Extractor("natureza_da_operacao", "natureza_da_operacao", re.compile(r"Natureza\s+da\s+opera[çc][ãa]o:\s*(?P<nature>[^.;()\n]{3,80})", re.IGNORECASE),
              lambda m: " ".join(m["nature"].lower().split()), "A natureza da operação que o edital declara (aquisição de controle, joint venture…), em minúsculas e sem pontuação final.",
              real_samples=("Natureza da operação: aquisição de controle. Setor econômico envolvido: comércio",), synthetic_positives=("Natureza da operação: Joint venture;",),
              negatives=("natureza da operação desconhecida",)),
    Extractor("oab_uf_antes", "oab", re.compile(r"oab\s*[/-]?\s*(?P<uf>[a-z]{2})\s*(?:n[º°o.]*\s*)?(?P<num>\d{1,3}(?:\.\d{3})*)", re.IGNORECASE), _oab,
              "Inscrição na OAB (OAB/SP 123.456); liga uma pessoa a um escritório quando aparece junto do nome.",
              synthetic_positives=("OAB/SP 123.456", "OAB-RJ nº 98765"), negatives=("OAB 123456",)),
    Extractor("oab_uf_depois", "oab", re.compile(r"oab\s*(?:n[º°o.]*\s*)?(?P<num>\d{1,3}(?:\.\d{3})*)\s*[/-]\s*(?P<uf>[a-z]{2})(?![a-z])", re.IGNORECASE), _oab,
              "Mesma inscrição escrita como OAB 123.456/SP.", synthetic_positives=("OAB 123.456/SP",)),
    Extractor("valor_em_reais", "valor_monetario", re.compile(r"R\$\s*\d{1,3}(?:\.\d{3})*(?:,\d{2})?(?:\s*(?:mil|milh[ãa]o|milh[õo]es|bilh[ãa]o|bilh[õo]es))?", re.IGNORECASE),
              lambda m: " ".join(m[0].split()), "Valor em reais (faturamento, valor da operação, multa); a natureza do valor está no contexto guardado.",
              synthetic_positives=("faturamento de R$ 1.234.567,89", "R$ 2 bilhões"), negatives=("R$",)),
    Extractor("processo_citado", "processo_citado", re.compile(r"(?<!\d)\d{5}\.\d{6}/\d{4}-\d{2}(?!\d)"), lambda m: m[0],
              "Número de outro processo SEI citado no texto.", synthetic_positives=("conforme o processo 08700.001354/2020-48",)),
    Extractor("documento_sei_citado", "documento_sei_citado", re.compile(r"sei\s*(?:n[º°o.]*\s*)?(?P<num>\d{6,8})(?!\d)", re.IGNORECASE), lambda m: m["num"],
              "Documento SEI citado pelo número (liga peças entre si).", synthetic_positives=("Doc. SEI nº 1745524",), negatives=("SEI 123",)),
)
