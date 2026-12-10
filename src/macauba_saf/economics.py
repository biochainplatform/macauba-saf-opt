"""Fatores de desconto, fluxo de caixa anual e indicadores (VPL, TIR, payback, preço mínimo de venda)."""
from __future__ import annotations
import numpy as np
from .params import Params
from .agro import ramp_profile


def discount_factors(p: Params) -> np.ndarray:
    H = int(p["scenario.horizon_years"])
    return 1.0 / (1.0 + p["economics.discount_rate"]) ** np.arange(H + 1)


def npv_coefficients(p: Params) -> dict:
    """Somas de fatores de desconto usadas como coeficientes lineares no MILP."""
    H = int(p["scenario.horizon_years"])
    df = discount_factors(p)
    ramp = ramp_profile(p)
    b = int(p["hefa.build_year"])
    t = np.arange(H + 1)
    prof = np.array(p["agro.implantation_profile"])
    dep_n = int(p["economics.depreciation_years"])
    dep_mask = (t > b) & (t <= b + dep_n)
    return dict(
        S_ramp=float((df * ramp).sum()),               # receitas/custos variáveis (escala com a produção)
        S_all=float(df.sum()),                         # custos anuais desde o ano 0 (arrendamento)
        S_maint=float(df[t >= len(prof)].sum()),       # manutenção agrícola após implantação
        S_ops=float(df[t > b].sum()),                  # custos fixos industriais após a partida
        D_impl=float((prof * df[: len(prof)]).sum()),  # implantação agrícola (perfil anos 0..4)
        D_build=float(df[b]),                          # CAPEX industrial
        S_dep=float(df[dep_mask].sum() / dep_n),       # benefício fiscal da depreciação (por US$ de CAPEX)
        R_sum=float(ramp.sum()),                       # anos-equivalentes de produção (não descontado)
    )


def yearly_cash_flow(p: Params, s: dict) -> np.ndarray:
    """Fluxo de caixa anual após impostos (US$), t = 0..H, a partir dos agregados da solução.

    s: dict com var_margin (US$/ano na maturidade, antes de impostos), land_rent, maint (US$/ano),
       fixed_ind (US$/ano), capex_ag_total (US$), capex_ind (US$).
    """
    H = int(p["scenario.horizon_years"])
    t = np.arange(H + 1)
    tau = p["economics.tax_rate"]
    ramp = ramp_profile(p)
    b = int(p["hefa.build_year"])
    prof = np.array(p["agro.implantation_profile"])
    dep_n = int(p["economics.depreciation_years"])

    pre_tax = ramp * s["var_margin"] - s["land_rent"] - np.where(t >= len(prof), s["maint"], 0.0) \
        - np.where(t > b, s["fixed_ind"], 0.0)
    dep = np.where((t > b) & (t <= b + dep_n), (s["capex_ind"] + s["capex_ag_total"]) / dep_n, 0.0)
    cf = (1 - tau) * pre_tax + tau * dep
    impl = np.zeros(H + 1); impl[: len(prof)] = prof * s["capex_ag_total"]
    cf = cf - impl
    cf[b] -= s["capex_ind"]
    return cf


def npv(cf: np.ndarray, rate: float) -> float:
    return float((cf / (1 + rate) ** np.arange(len(cf))).sum())


def irr(cf: np.ndarray) -> float | None:
    """TIR por bisseção (None se não houver troca de sinal)."""
    f = lambda r: npv(cf, r)
    lo, hi = -0.9, 1.0
    if f(lo) * f(hi) > 0:
        return None
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def payback(cf: np.ndarray, rate: float | None = None) -> float | None:
    """Payback simples (rate=None) ou descontado, em anos, com interpolação linear."""
    if rate is not None:
        cf = cf / (1 + rate) ** np.arange(len(cf))
    cum = np.cumsum(cf)
    for t in range(1, len(cum)):
        if cum[t - 1] < 0 <= cum[t]:
            return t - 1 + (-cum[t - 1]) / (cum[t] - cum[t - 1])
    return None if cum[-1] < 0 else 0.0


def minimum_selling_price(p: Params, npv_value: float, saf_t_mature: float) -> float:
    """Preço mínimo de venda do SAF (US$/t) que zera o VPL, com coprodutos a preço de mercado."""
    c = npv_coefficients(p)
    denom = (1 - p["economics.tax_rate"]) * c["S_ramp"] * saf_t_mature
    return p["prices.saf_usd_t"] - npv_value / denom
