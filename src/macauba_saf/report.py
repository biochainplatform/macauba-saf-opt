"""Extração da solução, indicadores econômicos e intensidade de carbono."""
from __future__ import annotations
import numpy as np
import pandas as pd
import pyomo.environ as pyo
from .economics import yearly_cash_flow, npv, irr, payback, minimum_selling_price

V = pyo.value


def extract_solution(m) -> dict:
    p, mc, hc, nc = m._p, m._mc, m._hc, m._nc
    R, S, A = list(m.R), list(m.S), list(m.A)
    area = {r: {c: V(m.a[r, c]) for c in m.C} for r in R}
    fruit = sum(V(m.fruit[r]) for r in R)
    oil_hefa = sum(V(m.oil_in[s]) for s in S)
    saf_t = hc.saf * oil_hefa
    modules = {(s, k): int(round(V(m.n[s, k]))) for s in S for k in m.K if V(m.n[s, k]) > 0.5}
    h2 = {h: sum(V(m.h2[s, h]) for s in S) for h in m.H}
    fuel = {f: sum(V(m.fuel[s, f]) for s in S) for f in m.F}
    h2_tot = sum(h2.values()) or 1.0
    fuel_tot = sum(fuel.values()) or 1.0

    agg = dict(var_margin=V(m.var_margin), land_rent=V(m.land_rent), maint=V(m.maint),
               fixed_ind=V(m.fixed_ind), capex_ag_total=V(m.capex_ag), capex_ind=V(m.capex_ind))
    cf = yearly_cash_flow(p, agg)
    r = p["economics.discount_rate"]
    npv_cf = npv(cf, r) / 1e6

    # ---- emissões por etapa (Mt CO2e no horizonte)
    E = {k: V(getattr(m, k)) / 1e6 for k in ("E_ag", "E_mill", "E_transport", "E_h2", "E_heat", "E_hefa_el", "E_stock")}
    # ---- intensidade de carbono do SAF (g CO2e/MJ), alocação energética (CORSIA-like)
    Rs = nc["R_sum"]
    LHV = dict(saf=p["demand.saf_lhv_MJ_per_kg"], rd=p["lca.LHV_rd_MJ_kg"], nap=p["lca.LHV_naphtha_MJ_kg"], oil=37.0)
    fuels_MJ = Rs * 1000 * oil_hefa * (hc.saf * LHV["saf"] + hc.rd * LHV["rd"] + hc.naphtha * LHV["nap"])
    # upstream (agro + estoque + usina) repartido entre óleo de polpa (HEFA e vendido) e óleo de amêndoa por energia
    oil_sold = sum(V(m.sell[r]) for r in R)
    oil_total = oil_hefa + oil_sold + mc.kernel_oil * fruit
    f_up = oil_hefa / oil_total if oil_total > 0 else 0.0
    up = (E["E_ag"] + E["E_mill"] + E["E_stock"]) * 1e12  # g
    tr_oil = V(m.E_transport) * 1e6  # g (inclui SAF e resíduos — atribuído aos combustíveis)
    ref = (E["E_h2"] + E["E_heat"] + E["E_hefa_el"]) * 1e12
    ci = (f_up * up + tr_oil + ref) / fuels_MJ if fuels_MJ > 0 else float("nan")
    ci_no_stock = (f_up * (up - E["E_stock"] * 1e12) + tr_oil + ref) / fuels_MJ if fuels_MJ > 0 else float("nan")

    return dict(
        NPV_MUSD=V(m.NPV), NPV_check_MUSD=npv_cf, IRR=irr(cf), payback_yr=payback(cf),
        payback_disc_yr=payback(cf, r), MSP_SAF_usd_t=minimum_selling_price(p, V(m.NPV) * 1e6, saf_t) if saf_t > 0 else None,
        GHG_Mt=V(m.GHG), CI_SAF_g_MJ=ci, CI_SAF_no_stock_g_MJ=ci_no_stock,
        GHG_reduction_vs_fossil=1 - ci / p["lca.fossil_jet_ghg_g_MJ"],
        area_Mha=sum(sum(v.values()) for v in area.values()) / 1e6,
        area_severe_Mha=sum(v["severe"] for v in area.values()) / 1e6,
        fruit_Mt=fruit / 1e6, oil_hefa_Mt=oil_hefa / 1e6, oil_sold_Mt=oil_sold / 1e6, saf_Mt=saf_t / 1e6,
        capex_ag_MUSD=agg["capex_ag_total"] / 1e6, capex_ind_MUSD=agg["capex_ind"] / 1e6,
        h2_mix={h: round(v / h2_tot, 3) for h, v in h2.items() if v / h2_tot > 5e-4},
        heat_mix={f: round(v / fuel_tot, 3) for f, v in fuel.items() if v / fuel_tot > 5e-4},
        modules={f"{s}:{int(k)}kt": c for (s, k), c in modules.items()},
        emissions_Mt=E, cash_flow_USD=cf.tolist(),
        area_by_region_ha={r: {c: round(v) for c, v in d.items() if v > 1} for r, d in area.items() if sum(d.values()) > 1},
        oil_flows_t={f"{r}->{s}": round(V(m.x[r, s])) for r in R for s in S if V(m.x[r, s]) > 1},
        saf_flows_t={f"{s}->{a}": round(V(m.y[s, a])) for s in S for a in A if V(m.y[s, a]) > 1},
    )


def summary_table(result: dict) -> pd.DataFrame:
    rows = []
    for tag, sol in [("max_VPL", result["max_npv"]), ("min_GHG", result["min_ghg"])] + \
                    [(f"P{s['point']:02d}", s) for s in result["points"]]:
        rows.append(dict(solucao=tag, VPL_MUSD=sol["NPV_MUSD"], TIR=sol["IRR"], payback_anos=sol["payback_yr"],
                         payback_desc_anos=sol["payback_disc_yr"], MSP_SAF_USD_t=sol["MSP_SAF_usd_t"],
                         GHG_cadeia_Mt=sol["GHG_Mt"], CI_SAF_gMJ=sol["CI_SAF_g_MJ"],
                         CI_sem_estoque_gMJ=sol["CI_SAF_no_stock_g_MJ"], reducao_vs_fossil=sol["GHG_reduction_vs_fossil"],
                         area_Mha=sol["area_Mha"], area_severa_Mha=sol["area_severe_Mha"], SAF_Mt_ano=sol["saf_Mt"],
                         oleo_vendido_Mt=sol["oil_sold_Mt"], CAPEX_agro_MUSD=sol["capex_ag_MUSD"],
                         CAPEX_ind_MUSD=sol["capex_ind_MUSD"], H2=str(sol["h2_mix"]), calor=str(sol["heat_mix"]),
                         modulos=str(sol["modules"])))
    return pd.DataFrame(rows)


def plot_pareto(result: dict, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pts = sorted(result["points"], key=lambda s: s["GHG_Mt"])
    x = [s["GHG_Mt"] for s in pts]; y = [s["NPV_MUSD"] / 1000 for s in pts]
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    ax.plot(x, y, "-o", color="#1f6f8b", ms=5)
    for s in pts:
        lab = "+".join(k.split("_")[0] for k, v in s["h2_mix"].items() if v > 0.05)
        ax.annotate(lab, (s["GHG_Mt"], s["NPV_MUSD"] / 1000), textcoords="offset points", xytext=(4, 4), fontsize=7, color="#555")
    ax.set_xlabel("Emissões da cadeia no horizonte de 30 anos (Mt CO$_2$e)")
    ax.set_ylabel("VPL (bilhões US$)")
    ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(path, dpi=200); plt.close(fig)
