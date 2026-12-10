"""
Análise de sensibilidade um-parâmetro-por-vez e cenários, nos dois extremos da fronteira
(máximo VPL e mínimo CO2e). Saída: results/sensibilidade.csv e results/sensibilidade_resumo.csv.

  PYTHONPATH=src python tools/sensitivity.py
"""
import sys, json, subprocess
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from macauba_saf.params import load_params, load_data
from macauba_saf.model import build_model, solver
from macauba_saf.pareto import optimize_single

D = ROOT / "data"


def mul(keys, f):
    def g(p):
        for k in keys:
            p.set(k, p[k] * f)
    return g


def setv(key, v):
    return lambda p: p.set(key, v)


COP = ["prices.rd_usd_t", "prices.naphtha_usd_t", "prices.kernel_oil_usd_t", "prices.cake_usd_t", "prices.residue_usd_t"]
OAT = [
    ("yield", "Produtividade (t fruto/ha·ano)", setv("agro.fruit_yield_mature_t_ha", 15), setv("agro.fruit_yield_mature_t_ha", 25), ("15", "25")),
    ("saf", "Preço do SAF (US$/t)", setv("prices.saf_usd_t", 1800), setv("prices.saf_usd_t", 2800), ("1800", "2800")),
    ("cop", "Preços dos coprodutos", mul(COP, 0.7), mul(COP, 1.3), ("−30%", "+30%")),
    ("h2v", "Custo do H2 verde (US$/kg)", setv("hydrogen.green_electrolysis.cost_usd_kg", 2.5), setv("hydrogen.green_electrolysis.cost_usd_kg", 6.0), ("2,5", "6,0")),
    ("tma", "Taxa de desconto", setv("economics.discount_rate", 0.08), setv("economics.discount_rate", 0.12), ("8%", "12%")),
    ("capex", "CAPEX do HEFA", mul(["hefa.capex_ref_musd"], 0.75), mul(["hefa.capex_ref_musd"], 1.5), ("−25%", "+50%")),
    ("impl", "Custo de implantação agrícola", mul(["agro.implantation_cost_usd_ha"], 0.7), mul(["agro.implantation_cost_usd_ha"], 1.5), ("−30%", "+50%")),
    ("cbio", "Carbono máximo na biomassa (t C/ha)", setv("carbon.biomass_C_max_t_ha", 40), setv("carbon.biomass_C_max_t_ha", 80), ("40", "80")),
    ("eag", "Emissões agrícolas anuais", mul(["agro.annual_ghg_kg_ha_mature"], 0.5), mul(["agro.annual_ghg_kg_ha_mature"], 1.5), ("−50%", "+50%")),
    ("frete", "Custo do frete", mul(["transport.cost_usd_tkm"], 0.7), mul(["transport.cost_usd_tkm"], 1.5), ("−30%", "+50%")),
]
KEEP = ["NPV_MUSD", "IRR", "payback_yr", "MSP_SAF_usd_t", "GHG_Mt", "CI_SAF_g_MJ", "CI_SAF_no_stock_g_MJ", "area_Mha", "area_severe_Mha", "saf_Mt"]


def main():
    for args, out in [(["--zarc", str(D / "raw/zarc_macauba_aptos_risco30.csv")], "regions_apta_zarc30.csv"),
                      (["--excluir-apa"], "regions_apta_semAPA.csv")]:
        subprocess.run([sys.executable, str(ROOT / "tools/build_regions_aptidao.py"), *args, "--out", str(D / out)], check=True)
    P0, _ = load_params(ROOT / "config/parameters.yaml")
    regs = {"base": "regions_microrregiao_apta.csv", "zarc30": "regions_apta_zarc30.csv", "semAPA": "regions_apta_semAPA.csv"}
    datas = {k: load_data(D / v, D / "hefa_sites.csv", D / "airports_demand_anac2025.csv") for k, v in regs.items()}
    cases = [("base", "Base", "base", lambda p: None, "base")]
    for cid, lab, lo, hi, vals in OAT:
        cases += [(f"{cid}_lo", lab, vals[0], lo, "base"), (f"{cid}_hi", lab, vals[1], hi, "base")]
    cases += [("zarc30", "Cenário: ZARC risco ≤ 30%", "cenário", lambda p: None, "zarc30"),
              ("semAPA", "Cenário: exclui também APAs", "cenário", lambda p: None, "semAPA"),
              ("share30", "Cenário: meta de 30% da demanda", "cenário", setv("scenario.saf_share_target", 0.30), "base")]
    rows = []
    for cid, lab, val, fn, reg in cases:
        p = P0.copy(); fn(p)
        m = build_model(p, datas[reg])
        for ext in ("npv", "ghg"):
            s = optimize_single(m, ext, solver(300))
            rows.append(dict(caso=cid, parametro=lab, valor=val, extremo="max_VPL" if ext == "npv" else "min_GHG",
                             h2=json.dumps(s["h2_mix"]), **{k: s[k] for k in KEEP}))
        print(cid, flush=True)
    s = pd.DataFrame(rows)
    (ROOT / "results").mkdir(exist_ok=True)
    s.to_csv(ROOT / "results/sensibilidade.csv", index=False)
    mx, mn = s[s.extremo == "max_VPL"].set_index("caso"), s[s.extremo == "min_GHG"].set_index("caso")
    pd.DataFrame({"parametro": mx.parametro, "valor": mx.valor,
                  "VPL_maxVPL_bi": mx.NPV_MUSD / 1e3, "TIR_maxVPL": mx.IRR, "MSP_maxVPL": mx.MSP_SAF_usd_t, "CI_maxVPL": mx.CI_SAF_g_MJ,
                  "VPL_minGHG_bi": mn.NPV_MUSD / 1e3, "MSP_minGHG": mn.MSP_SAF_usd_t, "CI_minGHG": mn.CI_SAF_g_MJ,
                  "CI_minGHG_sem_estoque": mn.CI_SAF_no_stock_g_MJ,
                  "custo_abatimento_USD_tCO2e": (mx.NPV_MUSD - mn.NPV_MUSD) / (mx.GHG_Mt - mn.GHG_Mt)}
                 ).round(3).to_csv(ROOT / "results/sensibilidade_resumo.csv")


if __name__ == "__main__":
    main()
