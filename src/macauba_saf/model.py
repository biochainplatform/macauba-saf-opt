"""
Modelo MILP biobjetivo da cadeia macaúba → óleo → SAF-HEFA (Pyomo + HiGHS).

Decisões (estado estacionário na maturidade; valor no horizonte via coeficientes de desconto):
  a[r,c]   área convertida (ha) na região r, classe de degradação c ∈ {severe, intermediate}
  x[r,s]   óleo de polpa enviado da região r à refinaria s (t/ano)
  sell[r]  óleo de polpa vendido no mercado (t/ano)
  u[r,s]   resíduo (casca+endocarpo) enviado como combustível à refinaria s (GJ/ano)
  rsold[r] resíduo vendido na porteira (GJ/ano)
  n[s,k]   número de módulos HEFA de tamanho k na refinaria s (inteiro)
  h2[s,h]  H2 por rota h (t/ano);  fuel[s,f] combustível de calor f (GJ/ano)
  y[s,a]   SAF enviado da refinaria s ao aeroporto a (t/ano)

Objetivos:  VPL (MUS$, maximizar)  e  emissões da cadeia no horizonte (Mt CO2e, minimizar),
            incluindo a remoção de carbono na biomassa e no solo das pastagens recuperadas.
"""
from __future__ import annotations
import pyomo.environ as pyo
from .params import Params, Data
from .geo import road_distance_matrix
from .agro import carbon_removal_tCO2_ha, ag_ghg_tCO2e_ha_horizon
from .process import mill_coeffs, hefa_coeffs, hefa_module_capex_musd
from .economics import npv_coefficients

CLASSES = ("severe", "intermediate")


def saf_targets_t(p: Params, data: Data) -> dict:
    """Demanda-alvo de SAF por aeroporto (t/ano) = fração-alvo x demanda 2050 x participação."""
    total_t = p["demand.aviation_fuel_2050_PJ"] * 1e9 / p["demand.saf_lhv_MJ_per_kg"] / 1000.0
    return {a: p["scenario.saf_share_target"] * total_t * data.airports.loc[a, "share"] for a in data.airports.index}


def build_model(p: Params, data: Data, max_modules_per_size: int = 8) -> pyo.ConcreteModel:
    m = pyo.ConcreteModel("MacaubaSAF")
    R, S, A = list(data.regions.index), list(data.sites.index), list(data.airports.index)
    K = [float(k) for k in p["hefa.module_sizes_kt_oil"]]
    H2R, FUELS = list(p["hydrogen"].keys()), list(p["heat"].keys())
    m.R, m.S, m.A = pyo.Set(initialize=R), pyo.Set(initialize=S), pyo.Set(initialize=A)
    m.C, m.K = pyo.Set(initialize=CLASSES), pyo.Set(initialize=K)
    m.H, m.F = pyo.Set(initialize=H2R), pyo.Set(initialize=FUELS)

    tort = p["transport.road_tortuosity"]
    d_rs = road_distance_matrix(data.regions, data.sites, tort)
    d_sa = road_distance_matrix(data.sites, data.airports, tort)
    mc, hc, nc = mill_coeffs(p), hefa_coeffs(p), npv_coefficients(p)
    tau = p["economics.tax_rate"]
    tr_fix, tr_c, tr_ef = p["transport.fixed_cost_usd_t"], p["transport.cost_usd_tkm"], p["transport.ghg_kg_tkm"]
    el_c, el_ef = p["utilities.electricity_cost_usd_kWh"], p["utilities.electricity_ghg_kg_kWh"]
    share_max = p["scenario.max_share_degraded_area"]
    Y = p["agro.fruit_yield_mature_t_ha"]

    # guarda coeficientes para o pós-processamento
    m._p, m._data, m._mc, m._hc, m._nc, m._d_rs, m._d_sa = p, data, mc, hc, nc, d_rs, d_sa

    # ---------------- variáveis
    def a_bounds(m, r, c):
        col = "area_severe_ha" if c == "severe" else "area_intermediate_ha"
        return (0, share_max * float(data.regions.loc[r, col]))
    m.a = pyo.Var(m.R, m.C, bounds=a_bounds)
    m.x = pyo.Var(m.R, m.S, within=pyo.NonNegativeReals)
    m.sell = pyo.Var(m.R, within=pyo.NonNegativeReals)
    if not p["scenario.allow_oil_sale"]:
        for r in R:
            m.sell[r].fix(0.0)
    m.u = pyo.Var(m.R, m.S, within=pyo.NonNegativeReals)
    m.rsold = pyo.Var(m.R, within=pyo.NonNegativeReals)
    m.n = pyo.Var(m.S, m.K, within=pyo.NonNegativeIntegers, bounds=(0, max_modules_per_size))
    m.h2 = pyo.Var(m.S, m.H, within=pyo.NonNegativeReals)
    m.fuel = pyo.Var(m.S, m.F, within=pyo.NonNegativeReals)
    m.y = pyo.Var(m.S, m.A, within=pyo.NonNegativeReals)

    # ---------------- expressões físicas
    m.fruit = pyo.Expression(m.R, rule=lambda m, r: Y * float(data.regions.loc[r, "yield_factor"]) * sum(m.a[r, c] for c in m.C))
    m.area = pyo.Expression(m.R, rule=lambda m, r: sum(m.a[r, c] for c in m.C))
    m.oil_in = pyo.Expression(m.S, rule=lambda m, s: sum(m.x[r, s] for r in m.R))
    m.saf = pyo.Expression(m.S, rule=lambda m, s: hc.saf * m.oil_in[s])

    # ---------------- balanços
    m.c_oil = pyo.Constraint(m.R, rule=lambda m, r: sum(m.x[r, s] for s in m.S) + m.sell[r] == mc.pulp_oil * m.fruit[r])
    m.c_res = pyo.Constraint(m.R, rule=lambda m, r: sum(m.u[r, s] for s in m.S) + m.rsold[r] == mc.surplus_GJ * m.fruit[r])
    m.c_cap = pyo.Constraint(m.S, rule=lambda m, s: m.oil_in[s] <= sum(1000.0 * k * m.n[s, k] for k in m.K))
    m.c_h2 = pyo.Constraint(m.S, rule=lambda m, s: sum(m.h2[s, h] for h in m.H) == hc.h2_t * m.oil_in[s])
    m.c_heat = pyo.Constraint(m.S, rule=lambda m, s: sum(p["heat"][f]["eff"] * m.fuel[s, f] for f in m.F) == hc.heat_GJ * m.oil_in[s])
    if "macauba_residue" in FUELS:
        m.c_resfuel = pyo.Constraint(m.S, rule=lambda m, s: m.fuel[s, "macauba_residue"] == sum(m.u[r, s] for r in m.R))
    else:
        m.c_nores = pyo.Constraint(m.R, m.S, rule=lambda m, r, s: m.u[r, s] == 0)
    m.c_safout = pyo.Constraint(m.S, rule=lambda m, s: sum(m.y[s, a] for a in m.A) == m.saf[s])
    tgt = saf_targets_t(p, data)
    if p["scenario.supply_mode"] == "equal":
        m.c_dem = pyo.Constraint(m.A, rule=lambda m, a: sum(m.y[s, a] for s in m.S) == tgt[a])
    else:
        m.c_dem = pyo.Constraint(m.A, rule=lambda m, a: sum(m.y[s, a] for s in m.S) <= tgt[a])

    # ---------------- economia (US$/ano na maturidade)
    pr = p["prices"]
    res_LHV = mc.residue_LHV_GJ_t
    ng = lambda s: float(data.sites.loc[s, "ng_cost_factor"])
    m.var_rev = pyo.Expression(expr=
        pr["saf_usd_t"] * sum(m.saf[s] for s in m.S)
        + (pr["rd_usd_t"] * hc.rd + pr["naphtha_usd_t"] * hc.naphtha) * sum(m.oil_in[s] for s in m.S)
        + pr["pulp_oil_usd_t"] * sum(m.sell[r] for r in m.R)
        + (pr["kernel_oil_usd_t"] * mc.kernel_oil + pr["cake_usd_t"] * mc.cake) * sum(m.fruit[r] for r in m.R)
        + pr["residue_usd_t"] / res_LHV * sum(m.rsold[r] for r in m.R))
    m.cost_ag_mill = pyo.Expression(expr=sum(m.fruit[r] for r in m.R) * (
        p["agro.harvest_cost_usd_t_fruit"] + p["mill.opex_usd_t_fruit"] + mc.elec_kWh * el_c))
    m.cost_transport = pyo.Expression(expr=
        sum(m.x[r, s] * (tr_fix + tr_c * d_rs.loc[r, s]) for r in m.R for s in m.S)
        + sum(m.u[r, s] / res_LHV * (tr_fix + tr_c * d_rs.loc[r, s]) for r in m.R for s in m.S)
        + sum(m.y[s, a] * (tr_fix + tr_c * d_sa.loc[s, a]) for s in m.S for a in m.A))
    m.cost_hefa_var = pyo.Expression(expr=
        sum(m.oil_in[s] for s in m.S) * (p["hefa.var_opex_usd_t_oil"] + p["hefa.pretreatment_usd_t_oil"] + hc.elec_kWh * el_c)
        + sum(1000.0 * p["hydrogen"][h]["cost_usd_kg"] * m.h2[s, h] for s in m.S for h in m.H)
        + sum(p["heat"][f]["cost_usd_GJ"] * (ng(s) if f == "natural_gas" else 1.0) * m.fuel[s, f] for s in m.S for f in m.F))
    m.var_margin = pyo.Expression(expr=m.var_rev - m.cost_ag_mill - m.cost_transport - m.cost_hefa_var)
    m.land_rent = pyo.Expression(expr=sum(p["agro.land_rent_usd_ha_yr"] * float(data.regions.loc[r, "land_rent_factor"]) * m.area[r] for r in m.R))
    m.maint = pyo.Expression(expr=p["agro.maintenance_cost_usd_ha_yr"] * sum(m.area[r] for r in m.R))
    m.capex_ag = pyo.Expression(expr=p["agro.implantation_cost_usd_ha"] * sum(m.area[r] for r in m.R))
    m.capex_mill = pyo.Expression(expr=p["mill.capex_usd_per_t_fruit_yr"] * sum(m.fruit[r] for r in m.R))
    m.capex_hefa = pyo.Expression(expr=sum(1e6 * hefa_module_capex_musd(p, k) * float(data.sites.loc[s, "capex_factor"]) * m.n[s, k]
                                           for s in m.S for k in m.K))
    m.capex_ind = pyo.Expression(expr=m.capex_mill + m.capex_hefa)
    m.fixed_ind = pyo.Expression(expr=p["hefa.fixed_opex_frac_capex"] * m.capex_hefa + 0.03 * m.capex_mill)

    m.NPV = pyo.Expression(expr=1e-6 * (
        (1 - tau) * (nc["S_ramp"] * m.var_margin - nc["S_all"] * m.land_rent - nc["S_maint"] * m.maint - nc["S_ops"] * m.fixed_ind)
        - nc["D_impl"] * m.capex_ag - nc["D_build"] * m.capex_ind
        + tau * nc["S_dep"] * (m.capex_ind + m.capex_ag)))

    # ---------------- emissões no horizonte (t CO2e)
    Rs = nc["R_sum"]
    ag_ha = ag_ghg_tCO2e_ha_horizon(p)
    rem = {c: carbon_removal_tCO2_ha(p, c) for c in CLASSES}
    m.E_ag = pyo.Expression(expr=ag_ha * sum(m.area[r] for r in m.R)
                            + Rs * p["agro.harvest_diesel_L_t_fruit"] * p["agro.diesel_ghg_kg_L"] / 1000 * sum(m.fruit[r] for r in m.R))
    m.E_mill = pyo.Expression(expr=Rs * sum(m.fruit[r] for r in m.R) *
                              (mc.elec_kWh * el_ef + mc.heat_fuel_GJ * p["heat"]["macauba_residue"]["ghg_kg_GJ"]) / 1000)
    m.E_transport = pyo.Expression(expr=Rs * tr_ef / 1000 * (
        sum(m.x[r, s] * d_rs.loc[r, s] for r in m.R for s in m.S)
        + sum(m.u[r, s] / res_LHV * d_rs.loc[r, s] for r in m.R for s in m.S)
        + sum(m.y[s, a] * d_sa.loc[s, a] for s in m.S for a in m.A)))
    m.E_h2 = pyo.Expression(expr=Rs * sum(p["hydrogen"][h]["ghg_kg_kg"] * m.h2[s, h] for s in m.S for h in m.H))
    m.E_heat = pyo.Expression(expr=Rs / 1000 * sum(p["heat"][f]["ghg_kg_GJ"] * m.fuel[s, f] for s in m.S for f in m.F))
    m.E_hefa_el = pyo.Expression(expr=Rs * hc.elec_kWh * el_ef / 1000 * sum(m.oil_in[s] for s in m.S))
    m.E_stock = pyo.Expression(expr=-sum(rem[c] * m.a[r, c] for r in m.R for c in m.C))
    m.GHG = pyo.Expression(expr=1e-6 * (m.E_ag + m.E_mill + m.E_transport + m.E_h2 + m.E_heat + m.E_hefa_el + m.E_stock))

    m.obj = pyo.Objective(expr=m.NPV, sense=pyo.maximize)
    return m


def solver(time_limit: float = 300, mip_gap: float = 1e-4):
    from pyomo.contrib.appsi.solvers import Highs
    opt = Highs()
    opt.config.stream_solver = False
    opt.config.time_limit = time_limit
    opt.config.mip_gap = mip_gap
    opt.config.load_solution = False
    return opt


def solve(m: pyo.ConcreteModel, opt=None) -> bool:
    opt = opt or solver()
    from pyomo.contrib.appsi.base import TerminationCondition as TC
    res = opt.solve(m)
    ok = res.termination_condition in (TC.optimal, TC.maxTimeLimit) and res.best_feasible_objective is not None
    if ok:
        res.solution_loader.load_vars()
    return ok
