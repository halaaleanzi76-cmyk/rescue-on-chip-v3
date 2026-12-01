"""Diameter- and haematocrit-dependent apparent viscosity of blood in tube flow (Fåhræus–Lindqvist).

Reference
---------
Pries AR, Neuhaus D, Gaehtgens P. "Blood viscosity in tube flow: dependence on diameter and
hematocrit." Am J Physiol Heart Circ Physiol 1992;263(6):H1770–H1778.
doi:10.1152/ajpheart.1992.263.6.H1770

In-vitro parameterisation (D = tube diameter in µm, H_D = discharge haematocrit, 0–1):

    η_0.45(D) = 220·exp(−1.3·D) + 3.2 − 2.44·exp(−0.06·D^0.645)
    C(D)      = (0.8 + exp(−0.075·D))·(−1 + 1/(1 + 1e−11·D^12)) + 1/(1 + 1e−11·D^12)
    η_rel     = 1 + (η_0.45 − 1)·[(1 − H_D)^C − 1] / [(1 − 0.45)^C − 1]

η_rel is the apparent viscosity relative to the suspending medium (plasma). It is a fit to
glass-tube data for D ≈ 3.3–1978 µm; it is NOT the in-vivo (endothelial surface layer) model of
Pries et al. 1994, and it describes steady flow of a red-cell suspension, not plasma-free
perfusates or culture medium.

Verification note: the C(D) exponent, the haematocrit combination and the
3.2 − 2.44·exp(−0.06·D^0.645) terms were checked against the published equations of the 1994
in-vivo extension, which reuses them unchanged. The leading 220·exp(−1.3·D) term (the in-vitro
term that the 1994 model replaces) is taken from the 1992 paper as cited above. For D ≥ 10 µm,
the smallest diameter this engine allows, it contributes less than 5e−4.

Input convention (do not double-count the red cells)
----------------------------------------------------
η_rel multiplies PLASMA (suspending-medium) viscosity. When this correction is on, the
engine's `viscosity_mpas` must therefore be plasma viscosity, about 0.9–1.6 mPa·s at 37 °C.
Whole-blood viscosity (about 3–4 mPa·s) already contains the cellular contribution that η_rel
supplies, so multiplying it again would count the red cells twice (3.5 × 2.05 ≈ 7.2 mPa·s at
50 µm). ExperimentInput rejects viscosities outside PLASMA_VISCOSITY_RANGE_MPAS when the
correction is enabled. With the correction off, the field keeps its original generic meaning
and range, so existing runs reproduce.

Decomposition used by the engine:
    η_rel(D, H) = η_rel(∞, H) · f_FL(D, H),   with f_FL → 1 as D → ∞.
η_rel(∞, H) is the bulk (large-tube) value; f_FL isolates the Fåhræus–Lindqvist diameter effect.
"""
from __future__ import annotations

import math

REFERENCE = (
    "Pries AR, Neuhaus D, Gaehtgens P. Am J Physiol 1992;263:H1770-H1778 "
    "(in-vitro relative apparent viscosity vs tube diameter and discharge haematocrit)"
)
FIT_DIAMETER_RANGE_UM = (3.3, 1978.0)
# Accepted plasma viscosity when the correction is on (human plasma ≈ 1.1–1.35 mPa·s at 37 °C,
# with margin for temperature and protein content). Well below whole blood (≈ 3–4 mPa·s).
PLASMA_VISCOSITY_RANGE_MPAS = (0.9, 1.6)


def _eta_045(d_um: float) -> float:
    return 220.0 * math.exp(-1.3 * d_um) + 3.2 - 2.44 * math.exp(-0.06 * d_um**0.645)


def _shape_c(d_um: float) -> float:
    s = 1.0 / (1.0 + 1e-11 * d_um**12)
    return (0.8 + math.exp(-0.075 * d_um)) * (-1.0 + s) + s


def _hct_term(h: float, c: float) -> float:
    return ((1.0 - h) ** c - 1.0) / ((1.0 - 0.45) ** c - 1.0)


def relative_apparent_viscosity(diameter_um: float, hematocrit: float) -> float:
    """η_rel(D, H_D): apparent blood viscosity divided by plasma viscosity (Pries 1992, in vitro)."""
    if not diameter_um > 0:
        raise ValueError("Diameter must be positive.")
    if not 0.0 <= hematocrit < 1.0:
        raise ValueError("Discharge haematocrit must be in [0, 1).")
    if hematocrit == 0.0:
        return 1.0
    return 1.0 + (_eta_045(diameter_um) - 1.0) * _hct_term(hematocrit, _shape_c(diameter_um))


def bulk_relative_viscosity(hematocrit: float) -> float:
    """Large-diameter limit η_rel(∞, H_D): η_0.45 → 3.2, C → −0.8."""
    if hematocrit == 0.0:
        return 1.0
    return 1.0 + (3.2 - 1.0) * _hct_term(hematocrit, -0.8)


def fahraeus_lindqvist_factor(diameter_um: float, hematocrit: float) -> float:
    """f_FL(D, H) = η_rel(D, H) / η_rel(∞, H). Tends to 1 for large tubes, < 1 in the FL regime."""
    return relative_apparent_viscosity(diameter_um, hematocrit) / bulk_relative_viscosity(hematocrit)


def apparent_viscosity_pa_s(medium_viscosity_pa_s: float, radius_m: float, hematocrit: float) -> float:
    """Apparent viscosity of a red-cell suspension in a tube of the given radius."""
    return medium_viscosity_pa_s * relative_apparent_viscosity(2.0 * radius_m * 1e6, hematocrit)
