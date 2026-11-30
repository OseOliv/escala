from app.schemas.legal import LegalReference

CF88_URL = "https://www.planalto.gov.br/ccivil_03/constituicao/constituicao.htm"
CLT_URL = "https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452.htm"
MTE_URL = "https://www.gov.br/trabalho-e-emprego/pt-br"

LEGAL_REFERENCES: tuple[LegalReference, ...] = (
    LegalReference(
        id="cf-88-art-7-xiii",
        title="Jornada normal de trabalho",
        article="CF/88, Art. 7º, XIII",
        summary=(
            "Duração do trabalho normal não superior a oito horas diárias e quarenta e quatro "
            "semanais, facultada a compensação de horários e a redução da jornada, mediante "
            "acordo ou convenção coletiva de trabalho."
        ),
        url=CF88_URL,
    ),
    LegalReference(
        id="cf-88-art-7-xv",
        title="Repouso semanal remunerado",
        article="CF/88, Art. 7º, XV",
        summary=(
            "Repouso semanal remunerado, preferencialmente aos domingos, assegurado a todo "
            "trabalhador urbano e rural."
        ),
        url=CF88_URL,
    ),
    LegalReference(
        id="clt-art-66",
        title="Intervalo entre jornadas (interjornada)",
        article="CLT, Art. 66",
        summary=(
            "Entre duas jornadas de trabalho deve haver um intervalo mínimo de onze horas "
            "consecutivas, salvo exceções previstas em lei ou norma coletiva."
        ),
        url=CLT_URL,
    ),
    LegalReference(
        id="clt-art-67",
        title="Descanso semanal remunerado",
        article="CLT, Art. 67",
        summary=(
            "É assegurado a todo empregado um descanso semanal de vinte e quatro horas "
            "consecutivas, que, salvo motivo de conveniência pública ou necessidade imperiosa "
            "do serviço, deverá coincidir com o domingo."
        ),
        url=CLT_URL,
    ),
    LegalReference(
        id="clt-art-71",
        title="Intervalos intrajornada",
        article="CLT, Art. 71",
        summary=(
            "Em jornadas superiores a seis horas é obrigatório intervalo de no mínimo uma hora; "
            "entre quatro e seis horas, de no mínimo quinze minutos. Os intervalos podem ser "
            "reduzidos por acordo ou convenção coletiva, observados os limites legais."
        ),
        url=CLT_URL,
    ),
    LegalReference(
        id="clt-art-59-a",
        title="Escala 12x36",
        article="CLT, Art. 59-A",
        summary=(
            "Permite a jornada de doze horas seguidas por trinta e seis horas de descanso, "
            "mediante acordo individual escrito, convenção coletiva ou acordo coletivo de "
            "trabalho, observados os intervalos e demais direitos trabalhistas."
        ),
        url=CLT_URL,
    ),
    LegalReference(
        id="mte-jornada",
        title="Orientações oficiais do MTE",
        article="Ministério do Trabalho e Emprego (MTE)",
        summary=(
            "Canal oficial do Ministério do Trabalho e Emprego com orientações sobre jornada "
            "de trabalho, intervalos, repouso e fiscalização das condições de trabalho."
        ),
        url=MTE_URL,
    ),
    LegalReference(
        id="escala-5x2-cct",
        title="Escala 5x2 e convenções coletivas",
        article="CF/88, Art. 7º, XIII e XXVI; CLT, Art. 611-A",
        summary=(
            "A escala 5x2 (cinco dias de trabalho e dois de descanso) é a organização semanal "
            "mais comum. Convenções e acordos coletivos (CCT/ACT) podem prever jornadas, "
            "compensações e intervalos específicos da categoria; confira sempre a norma "
            "coletiva aplicável antes de montar a escala."
        ),
        url=CLT_URL,
    ),
)
