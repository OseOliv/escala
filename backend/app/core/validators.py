import re

CNPJ_LENGTH = 14
CNPJ_FIRST_WEIGHTS = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
CNPJ_SECOND_WEIGHTS = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)

CPF_LENGTH = 11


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


def normalize_cpf(value: str | None) -> str | None:
    """Remove a formatação e valida o CPF; vazio vira None."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("CPF must be a string")
    if not value.strip():
        return None

    digits = re.sub(r"\D", "", value)
    if (
        len(digits) != CPF_LENGTH
        or len(set(digits)) == 1
        or not _has_valid_cpf_check_digits(digits)
    ):
        raise ValueError("Invalid CPF")

    return digits


def mask_cpf(cpf: str | None) -> str | None:
    """Retorna o CPF mascarado no formato ***.***.***-XX (LGPD)."""
    if not cpf:
        return None

    digits = re.sub(r"\D", "", cpf)
    if len(digits) != CPF_LENGTH:
        return None

    return f"***.***.***-{digits[-2:]}"


def _has_valid_check_digits(cnpj: str) -> bool:
    first_digit = _check_digit(cnpj[:12], CNPJ_FIRST_WEIGHTS)
    second_digit = _check_digit(cnpj[:13], CNPJ_SECOND_WEIGHTS)
    return cnpj[12] == first_digit and cnpj[13] == second_digit


def _has_valid_cpf_check_digits(cpf: str) -> bool:
    first_digit = _check_digit(cpf[:9], tuple(range(10, 1, -1)))
    second_digit = _check_digit(cpf[:10], tuple(range(11, 1, -1)))
    return cpf[9] == first_digit and cpf[10] == second_digit


def _check_digit(base: str, weights: tuple[int, ...]) -> str:
    total = sum(int(digit) * weight for digit, weight in zip(base, weights, strict=True))
    remainder = total % 11
    return "0" if remainder < 2 else str(11 - remainder)
