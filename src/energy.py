"""Core energy calculations for the smart energy monitor.

Pure functions with no hardware or network dependencies, so they can be
unit-tested in CI and reused by the simulation and dashboard code.
"""


def energy_kwh(power_w, hours):
    """Energy in kWh for a constant load of power_w over hours."""
    if power_w < 0 or hours < 0:
        raise ValueError("power_w and hours must be non-negative")
    return power_w * hours / 1000.0


def cost_eur(kwh, price_eur_per_kwh):
    """Cost in EUR for kwh at price_eur_per_kwh."""
    if kwh < 0 or price_eur_per_kwh < 0:
        raise ValueError("kwh and price must be non-negative")
    return kwh * price_eur_per_kwh


def power_factor(real_w, apparent_va):
    """Power factor (real / apparent); 0.0 when apparent power is zero."""
    if apparent_va == 0:
        return 0.0
    return real_w / apparent_va
