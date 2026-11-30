import re

CNPJ_LENGTH = 14
CNPJ_FIRST_WEIGHTS = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
CNPJ_SECOND_WEIGHTS = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)


def normalize_cnpj(value: str | None) -> str | None:
    """Remove a formatação e valida o CNPJ; vazio vira None."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("CNPJ must be a string")
    if not value.strip():
        return None

    digits = re.sub(r"\D", "", value)
    if len(digits) != CNPJ_LENGTH or len(set(digits)) == 1 or not _has_valid_check_digits(digits):
        raise ValueError("Invalid CNPJ")

    return digits


def _has_valid_check_digits(cnpj: str) -> bool:
    first_digit = _check_digit(cnpj[:12], CNPJ_FIRST_WEIGHTS)
    second_digit = _check_digit(cnpj[:13], CNPJ_SECOND_WEIGHTS)
    return cnpj[12] == first_digit and cnpj[13] == second_digit


def _check_digit(base: str, weights: tuple[int, ...]) -> str:
    total = sum(int(digit) * weight for digit, weight in zip(base, weights, strict=True))
    remainder = total % 11
    return "0" if remainder < 2 else str(11 - remainder)
