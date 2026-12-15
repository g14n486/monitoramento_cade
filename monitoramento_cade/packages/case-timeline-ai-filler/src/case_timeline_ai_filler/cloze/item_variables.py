"""The names of the questions about items a rule found: none of them fills a timeline variable, so confirming one only marks the proposal."""

CNAE_OWNER_VARIABLE = "cnae_dono"
CONSULTANCY_ROLE_VARIABLE = "consultoria_papel"
LAW_FIRM_SIGNATURE_VARIABLE = "escritorio_assinatura"
DICTIONARY_TERM_VARIABLE = "dicionario_termo"  # its answers become suggestions in dict/sugestoes.csv, never values
ITEM_VARIABLES = (CNAE_OWNER_VARIABLE, CONSULTANCY_ROLE_VARIABLE, LAW_FIRM_SIGNATURE_VARIABLE, DICTIONARY_TERM_VARIABLE)
