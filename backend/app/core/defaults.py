from decimal import Decimal

from app.legal_references import CF88_URL, CLT_URL

DEFAULT_WORK_REGIMES: tuple[dict, ...] = (
    {
        "name": "5x2",
        "work_days": 5,
        "off_days": 2,
        "max_daily_hours": Decimal("8.00"),
        "max_weekly_hours": Decimal("40.00"),
        "min_intershift_hours": 11,
        "min_intrajornada_minutes_over_6h": 60,
        "min_intrajornada_minutes_4h_to_6h": 15,
        "min_dsr_hours": 24,
        "legal_source_url": CF88_URL,
        "notes": (
            "Cinco dias trabalhados e dois de descanso. Jornada de 8h diárias e 40h "
            "semanais, conforme CF/88 Art. 7º, XIII."
        ),
        "is_active": True,
    },
    {
        "name": "6x1",
        "work_days": 6,
        "off_days": 1,
        "max_daily_hours": Decimal("8.00"),
        "max_weekly_hours": Decimal("44.00"),
        "min_intershift_hours": 11,
        "min_intrajornada_minutes_over_6h": 60,
        "min_intrajornada_minutes_4h_to_6h": 15,
        "min_dsr_hours": 24,
        "legal_source_url": CLT_URL,
        "notes": (
            "Seis dias trabalhados e um de descanso. Jornada de 8h diárias e 44h semanais, "
            "observado o repouso semanal (CLT Art. 67)."
        ),
        "is_active": True,
    },
    {
        "name": "12x36",
        "work_days": 1,
        "off_days": 1,
        "max_daily_hours": Decimal("12.00"),
        "max_weekly_hours": Decimal("48.00"),
        "min_intershift_hours": 36,
        "min_intrajornada_minutes_over_6h": 60,
        "min_intrajornada_minutes_4h_to_6h": 15,
        "min_dsr_hours": 24,
        "legal_source_url": CLT_URL,
        "notes": (
            "Ciclo de 12 horas de trabalho seguidas por 36 horas de descanso (CLT Art. 59-A), "
            "com intervalo intrajornada. Alterna um dia de plantão e um de folga; em semanas "
            "com quatro plantões a jornada chega a 48h, teto semanal parametrizado."
        ),
        "is_active": True,
    },
)
