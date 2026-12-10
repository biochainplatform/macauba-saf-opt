"""Testes básicos: balanços, indicadores econômicos e consistência da solução. Rode: python -m pytest tests"""
from pathlib import Path
import numpy as np
import pyomo.environ as pyo
from macauba_saf.params import load_params, load_data
from macauba_saf.process import mill_coeffs, check_hefa_mass_balance
from macauba_saf.agro import ramp_profile, carbon_removal_tCO2_ha
from macauba_saf.economics import npv, irr, yearly_cash_flow
from macauba_saf.model import build_model, saf_targets_t
from macauba_saf.pareto import optimize_single

ROOT = Path(__file__).resolve().parents[1]
P, _ = load_params(ROOT / "config/parameters.yaml")
D = load_data(ROOT / "data/regions_uf_bolfe2024.csv", ROOT / "data/hefa_sites.csv", ROOT / "data/airports_demand.csv")


def test_fruit_fractions_sum_to_one():
    assert abs(sum(P["agro.fruit_fractions"].values()) - 1.0) < 1e-6


def test_mill_residue_covers_drying_heat():
    assert mill_coeffs(P).surplus_GJ > 0


def test_hefa_mass_closure_reasonable():
    # óleo + H2 − líquidos = gases leves + água + CO/CO2: deve ficar entre 15% e 30% da massa de óleo
    assert 0.15 < check_hefa_mass_balance(P) < 0.30


def test_ramp_length_and_bounds():
    r = ramp_profile(P)
    assert len(r) == P["scenario.horizon_years"] + 1 and r.min() >= 0 and r.max() <= 1


def test_carbon_removal_severe_greater_than_intermediate():
    assert carbon_removal_tCO2_ha(P, "severe") > carbon_removal_tCO2_ha(P, "intermediate") > 0


def test_irr_of_simple_flow():
    cf = np.array([-100.0] + [16.27454] * 10)  # TIR = 10%
    assert abs(irr(cf) - 0.10) < 1e-4


def test_solution_consistency():
    m = build_model(P, D)
    s = optimize_single(m, "npv")
    # VPL do MILP = VPL recalculado pelo fluxo de caixa anual
    assert abs(s["NPV_MUSD"] - s["NPV_check_MUSD"]) < 1e-3 * max(1, abs(s["NPV_MUSD"]))
    # SAF entregue = meta
    assert abs(s["saf_Mt"] * 1e6 - sum(saf_targets_t(P, D).values())) < 1.0
    # área dentro do limite
    cap = P["scenario.max_share_degraded_area"] * (D.regions.area_severe_ha + D.regions.area_intermediate_ha).sum()
    assert s["area_Mha"] * 1e6 <= cap + 1
