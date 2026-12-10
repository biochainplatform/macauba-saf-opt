"""Módulo agrícola: curva produtiva de 30 anos, estoques de carbono e emissões do cultivo."""
from __future__ import annotations
import numpy as np
from .params import Params

C_TO_CO2 = 44.0 / 12.0


def ramp_profile(p: Params) -> np.ndarray:
    """Fração da produção madura em cada ano t = 0..H (t=0 é o plantio)."""
    H = int(p["scenario.horizon_years"])
    r = list(p["agro.ramp"])
    r = r + [1.0] * (H + 1 - len(r))
    return np.array(r[: H + 1], dtype=float)


def biomass_carbon_curve(p: Params) -> np.ndarray:
    """Estoque de C na biomassa da palmeira (t C/ha), t = 0..H, curva logística."""
    H = int(p["scenario.horizon_years"])
    t = np.arange(H + 1)
    cmax, k, t0 = p["carbon.biomass_C_max_t_ha"], p["carbon.biomass_k"], p["carbon.biomass_t0"]
    c = cmax / (1 + np.exp(-k * (t - t0)))
    return c - c[0]  # estoque nulo no plantio


def biomass_carbon_gain_t_ha(p: Params) -> float:
    """Ganho líquido de C na biomassa (t C/ha) contabilizado no horizonte."""
    curve = biomass_carbon_curve(p)
    stock = curve.mean() if p["carbon.biomass_accounting"] == "time_averaged" else curve[-1]
    return float(stock - p["carbon.pasture_biomass_C_t_ha"])


def soil_carbon_gain_t_ha(p: Params, degradation: str) -> float:
    """Variação de COS (t C/ha) no horizonte — IPCC 2019 Tier 1 (transição linear em D anos)."""
    f_old = p["carbon.F_MG_severe"] if degradation == "severe" else p["carbon.F_MG_intermediate"]
    dsoc = p["carbon.SOC_ref_t_ha"] * (p["carbon.F_MG_macauba"] - f_old)
    frac = min(1.0, p["scenario.horizon_years"] / p["carbon.soil_transition_years"])
    return float(dsoc * frac)


def carbon_removal_tCO2_ha(p: Params, degradation: str) -> float:
    """Remoção total de CO2 por hectare convertido (t CO2/ha, positivo = remoção)."""
    return C_TO_CO2 * (biomass_carbon_gain_t_ha(p) + soil_carbon_gain_t_ha(p, degradation))


def ag_ghg_tCO2e_ha_horizon(p: Params) -> float:
    """Emissões agrícolas por ha no horizonte (exceto diesel de colheita), t CO2e/ha."""
    ramp = ramp_profile(p)
    g = np.maximum(ramp[1:], 0.3)  # manutenção mínima nos anos sem produção
    return (p["agro.implantation_ghg_kg_ha"] + p["agro.annual_ghg_kg_ha_mature"] * g.sum()) / 1000.0
