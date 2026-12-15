"""Triggers read from movements about who acts in the case: access grants, filings, publications, routine.

External users are recorded by name and e-mail *domain* only: the full address is personal data the
timeline does not need.
"""

from case_timeline_builder.domain.trigger import Trigger
from case_timeline_builder.triggers.factory import fill, movement_trigger

_PERSON = r"(?P<nome>.+?)"
_E_MAIL = r"\((?P<usuario>[^()\s@]+)@(?P<dominio>[^()\s]+)\)"
_ACCESS = "acessos_externos"

FILINGS_AND_ACCESS_TRIGGERS: tuple[Trigger, ...] = (
    movement_trigger("access_granted", rf"disponibilizado acesso externo para {_PERSON}\s*{_E_MAIL}", "Acesso concedido aos autos: indício de afiliação, nunca prova de cliente ou representação.",
                     ("P-25",), (fill(_ACCESS, {"evento": "concedido"}, {"nome": "nome", "dominio": "dominio"}),),
                     real=("Disponibilizado acesso externo para Pessoa Exemplo (pessoa.exemplo@exemplo.adv.br) até 11/01/2040 (5000 dias). Com visualização integral do processo",),
                     negatives=("Cancelada disponibilização de acesso externo para Pessoa Exemplo (pessoa.exemplo@exemplo.adv.br)",)),
    movement_trigger("access_revoked", rf"cancelad[ao] (?:a )?disponibilizacao(?: de acesso externo)? para {_PERSON}\s*{_E_MAIL}", "Encerra um acesso concedido antes.",
                     ("P-25",), (fill(_ACCESS, {"evento": "cancelado"}, {"nome": "nome", "dominio": "dominio"}),),
                     synthetic=("Cancelada disponibilização de acesso externo para Pessoa Exemplo (pessoa.exemplo@exemplo.adv.br)",)),
    movement_trigger("external_user_petition", r"^o usuario externo (?P<nome>.+?) efetivou peticionamento intercorrente",
                     "Identifica quem protocolou; o protocolante não é necessariamente o autor, o signatário nem a parte.", ("P-15",),
                     (fill("protocolantes_externos", captured={"nome": "nome"}),),
                     real=("O Usuário Externo Pessoa Exemplo efetivou Peticionamento Intercorrente, tendo gerado o recibo 1820924 (Recibo Eletrônico de Protocolo)",)),
    movement_trigger("official_publication", r"^publicacao do documento (?P<document_id>\d+) \((?P<titulo>[^)]*)\) no veiculo",
                     "Publicação oficial de uma peça (edital, despacho); o título identifica o ato publicado.", ("P-01",),
                     (fill("publicacoes_oficiais", captured={"documento": "document_id", "titulo": "titulo"}),),
                     real=("Publicação do documento 1777456 (Edital 487) no veículo Boletim de Serviço Eletrônico de 02/07/2026 17:13:31",)),
    movement_trigger("restricted_document_registered", r"^registro de documento externo restrito (?P<document_id>\d+)",
                     "Peça restrita juntada: não aparece na lista pública de protocolos.", ("P-13",),
                     (fill("acesso_restrito", {"sinal": "registro_restrito"}, {"documento": "document_id"}),),
                     real=("Registro de documento externo restrito 1745526 (Anexo Exemplo), Informações restritas",),
                     negatives=("Registro de documento externo público 1859894 (Petição Exemplo)",)),
    movement_trigger("document_registered", r"^registro de documento externo", "Juntada de peça; o título é lido pelo protocolo (evita contar duas vezes).", ("P-01",),
                     real=("Registro de documento externo público 1859894 (Petição Exemplo)",)),
    movement_trigger("unit_received", r"^processo recebido na unidade", "Rotina de tramitação entre unidades.", ("P-06",),
                     real=("Processo recebido na unidade",), negatives=("Processo remetido pela unidade CGAA2",)),
    movement_trigger("unit_sent", r"^processo remetido pela unidade", "Rotina de tramitação entre unidades.", ("P-06",),
                     real=("Processo remetido pela unidade CGAA2",), negatives=("Processo recebido na unidade",)),
    movement_trigger("document_signed", r"^assinado documento", "Assinatura de peça interna; identifica o signatário, que não é o protocolante.", ("P-15",),
                     real=("Assinado Documento 1862333 (Edital 938) por usuario.exemplo",)),
    movement_trigger("correspondence_sent", r"^envio de correspondencia eletronica", "E-mail enviado pelo órgão; o conteúdo só consta da peça.", ("P-01",),
                     real=("Envio de correspondência eletrônica 1756028 (E-mail)",)),
)
