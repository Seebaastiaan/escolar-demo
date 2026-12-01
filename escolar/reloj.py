"""La fecha de hoy en un solo lugar (las bajas y los periodos dependen de ella)."""

from datetime import date


def hoy() -> date:
    return date.today()
