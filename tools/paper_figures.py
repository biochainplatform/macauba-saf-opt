"""Reproduce Figs. 1-4 of the paper from the files in results/ and data/.

  python tools/paper_figures.py            # writes figures/Fig1..Fig4 PNG files

Fig. 3 needs Brazilian state outlines. They are downloaded once from the public
GeoJSON of the click_that_hood project (Code for Germany) into data/raw/geo/.
"""
import ast, json, urllib.request
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Polygon
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
RES, DATA, OUT = ROOT / "results", ROOT / "data", ROOT / "figures"
OUT.mkdir(exist_ok=True)
GEO_URL = "https://raw.githubusercontent.com/codeforgermany/click_that_hood/main/public/data/brazil-states.geojson"
plt.rcParams.update({"font.size": 8, "axes.labelsize": 9, "axes.titlesize": 9, "xtick.labelsize": 7, "ytick.labelsize": 7,
                     "legend.fontsize": 7, "legend.frameon": False, "axes.spines.top": False, "axes.spines.right": False,
                     "savefig.dpi": 400, "savefig.bbox": "tight", "axes.titlelocation": "left"})
BLUE, ORANGE, GREEN, BROWN = "#3b6fb6", "#e08a2e", "#2e7d4f", "#8c6d46"


def fig1():
    steps = [("Low- and medium-vigour pasture, 2025", 106.5), ("Outside the Legal Amazon", 59.7),
             ("Minus protected areas and Indigenous lands", 59.2), ("Apt slope, soil and stoniness", 36.9),
             ("ZARC climatic risk ≤ 20% (apt base)", 24.1)]
    sol = json.load(open(RES / "solutions_apta.json"))
    steps.append(("Converted for 50% of 2050 demand", sol["max_npv"]["area_Mha"]))
    fig, ax = plt.subplots(figsize=(5.5, 2.5))
    for i, (lab, v) in enumerate(steps):
        ax.barh(i, v, color="0.72" if i < 4 else (BLUE if i == 4 else "#9db7db"), height=0.62)
        ax.text(v + 1.5, i, f"{v:.1f}" + (f" (−{steps[i-1][1]-v:.1f})" if 0 < i < 5 else ""), va="center", fontsize=7)
    ax.set_yticks(range(len(steps))); ax.set_yticklabels([s[0] for s in steps]); ax.invert_yaxis()
    ax.set_xlim(0, 125); ax.set_xlabel("Area (Mha)"); ax.tick_params(axis="y", length=0)
    fig.savefig(OUT / "Fig1_area_funnel.png"); plt.close(fig)


def fig2():
    p = pd.read_csv(RES / "pareto_summary_apta.csv"); p = p[p.solucao.str.startswith("P")].reset_index(drop=True)
    green = p.H2.map(lambda s: ast.literal_eval(s).get("green_electrolysis", 0))
    x, y = p.GHG_cadeia_Mt, p.VPL_MUSD / 1e3
    k = 8  # first point with green H2
    fig, ax = plt.subplots(figsize=(3.5, 2.6))
    ax.plot(x[:k + 1], y[:k + 1], color="0.6", lw=1.5); ax.plot(x[k:], y[k:], color=BLUE, lw=1.8)
    ax.scatter(x, y, s=18, c=[BLUE if g > 0 else "0.6" for g in green], zorder=2)
    s1 = (y[0] - y[k]) * 1e3 / (x[0] - x[k]); s2 = (y[k] - y.iloc[-1]) * 1e3 / (x[k] - x.iloc[-1])
    ax.annotate("Max NPV\n100% grey H$_2$", (x[0], y[0]), xytext=(-420, 29.15), fontsize=7, arrowprops=dict(arrowstyle="-", lw=0.5))
    ax.annotate("Min emissions\n97% green H$_2$", (x.iloc[-1], y.iloc[-1]), xytext=(-510, 26.4), fontsize=7, arrowprops=dict(arrowstyle="-", lw=0.5))
    ax.text(-470, 30.05, f"≈ US\\$ {abs(s1):.0f}/t CO$_2$e (grey → blue H$_2$)", fontsize=7, color="0.35", ha="center")
    ax.text(-505, 27.6, f"≈ US\\$ {abs(s2):.0f}/t CO$_2$e\n(blue → green H$_2$)", fontsize=7, color=BLUE)
    ax.set_xlabel("Net chain emissions over 30 years (Mt CO$_2$e)"); ax.set_ylabel("NPV (billion US\\$)")
    ax.set_ylim(26.0, 30.3); ax.margins(x=0.06)
    fig.savefig(OUT / "Fig2_pareto_front.png"); plt.close(fig)


def fig3():
    gfile = DATA / "raw/geo/brazil_states.geojson"
    if not gfile.exists():
        gfile.parent.mkdir(parents=True, exist_ok=True); urllib.request.urlretrieve(GEO_URL, gfile)
    geo = json.load(open(gfile))
    reg = pd.read_csv(DATA / "regions_microrregiao_apta.csv", dtype={"region_id": str}).set_index("region_id")
    sites = pd.read_csv(DATA / "hefa_sites.csv").set_index("site_id")
    air = pd.read_csv(DATA / "airports_demand_anac2025.csv").set_index("airport_id")
    sol = json.load(open(RES / "solutions_apta.json"))
    amz = {"AC", "AM", "AP", "PA", "RO", "RR", "TO", "MT"}
    apt = reg.area_severe_ha + reg.area_intermediate_ha; K = 110 / 400e3
    lbl = {"GF_RIOVERDE": (-62.5, -13.5), "GF_CAMPOGRANDE": (-64.5, -23.0)}
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 4.0), gridspec_kw={"wspace": 0.03})
    for k, (ax, key, ttl) in enumerate(zip(axes, ["max_npv", "min_ghg"], ["Maximum NPV (grey H$_2$)", "Minimum emissions (green H$_2$)"])):
        s = sol[key]
        for f in geo["features"]:
            g = f["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            for pg in polys:
                ax.add_patch(Polygon(np.array(pg[0]), closed=True, fc="#ececec" if f["properties"]["sigla"] in amz else "white", ec="0.55", lw=0.4, zorder=1))
        ax.scatter(reg.lon, reg.lat, s=apt * K, c="0.80", lw=0, zorder=2)
        plant = pd.Series({r: v.get("severe", 0) + v.get("intermediate", 0) for r, v in s["area_by_region_ha"].items()}); plant = plant[plant > 0]
        tot = sum(s["oil_flows_t"].values())
        for fk, t in s["oil_flows_t"].items():
            r, st = fk.split("->")
            ax.plot([reg.lon[r], sites.lon[st]], [reg.lat[r], sites.lat[st]], color=BROWN, lw=0.2 + 25 * t / tot, alpha=0.55, zorder=3)
        ax.scatter(reg.lon[plant.index], reg.lat[plant.index], s=plant * K, c=GREEN, lw=0, alpha=0.9, zorder=4)
        mods = {}
        for mk, n in s["modules"].items():
            st = mk.split(":")[0]; mods[st] = mods.get(st, 0) + n
        for st, n in mods.items():
            gf = st.startswith("GF_")
            ax.scatter(sites.lon[st], sites.lat[st], s=18 + 14 * n, marker="s", c=ORANGE if gf else "black", ec="white", lw=0.5, zorder=6)
            if gf:
                ax.annotate(sites.municipio[st], (sites.lon[st], sites.lat[st]), xytext=lbl[st], fontsize=7, color=ORANGE,
                            arrowprops=dict(arrowstyle="-", lw=0.5, color=ORANGE, shrinkB=3), zorder=7)
        ax.scatter(air.lon, air.lat, s=6 + 220 * air.share, marker="^", c=BLUE, ec="white", lw=0.3, zorder=5)
        ax.set_xlim(-68, -34); ax.set_ylim(-34.2, 3.5); ax.set_aspect("equal"); ax.set_axis_off()
        ax.set_title(ttl, x=0.07); ax.text(0, 1.035, "ab"[k], transform=ax.transAxes, fontweight="bold", fontsize=10, va="bottom")
    axes[0].text(-56, -7.5, "Legal Amazon\n(excluded)", fontsize=7, color="0.45", ha="center")
    h = [Line2D([], [], ls="", marker="o", ms=7, mfc="0.80", mec="none", label="Apt degraded pasture"),
         Line2D([], [], ls="", marker="o", ms=7, mfc=GREEN, mec="none", label="Converted to macaúba"),
         Line2D([], [], color=BROWN, lw=1.5, alpha=0.7, label="Pulp oil flow"),
         Line2D([], [], ls="", marker="s", ms=6, mfc="black", mec="none", label="HEFA, existing refinery"),
         Line2D([], [], ls="", marker="s", ms=6, mfc=ORANGE, mec="none", label="HEFA, greenfield"),
         Line2D([], [], ls="", marker="^", ms=6, mfc=BLUE, mec="none", label="Airport (size = SAF demand)")]
    fig.legend(handles=h, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 0.08))
    fig.savefig(OUT / "Fig3_map.png"); plt.close(fig)


def fig4():
    res = pd.read_csv(RES / "sensibilidade_resumo.csv", index_col=0); base = res.loc["base"]
    short = {"yield": "Fruit yield (t/ha·yr)", "saf": "SAF price (US$/t)", "cop": "Co-product prices", "tma": "Discount rate",
             "capex": "HEFA CAPEX", "impl": "Establishment cost", "cbio": "Max. biomass C (t C/ha)", "eag": "Agricultural emissions", "frete": "Freight cost"}
    order = sorted(short, key=lambda i: abs(res.loc[f"{i}_hi", "VPL_maxVPL_bi"] - res.loc[f"{i}_lo", "VPL_maxVPL_bi"])
                   + 1e-3 * abs(res.loc[f"{i}_hi", "CI_minGHG"] - res.loc[f"{i}_lo", "CI_minGHG"]))
    metrics = [("VPL_maxVPL_bi", "NPV\n(billion US\\$)", "Max NPV"), ("MSP_maxVPL", "Minimum SAF selling\nprice (US\\$/t)", "Max NPV"),
               ("CI_minGHG", "SAF carbon intensity\n(g CO$_2$e/MJ)", "Min emissions")]
    fig, axes = plt.subplots(1, 3, figsize=(5.55, 3.7), sharey=True, gridspec_kw={"wspace": 0.12})
    for k, (ax, (col, xl, ext)) in enumerate(zip(axes, metrics)):
        b = base[col]
        for j, i in enumerate(order):
            ax.barh(j, res.loc[f"{i}_lo", col] - b, left=b, height=0.36, color=BLUE, align="edge")
            ax.barh(j - 0.36, res.loc[f"{i}_hi", col] - b, left=b, height=0.36, color=ORANGE, align="edge")
        ax.axvline(b, color="0.2", lw=0.8); ax.set_xlabel(xl); ax.set_title(ext)
        ax.text(-0.12 if k == 0 else -0.08, 1.02, "abc"[k], transform=ax.transAxes, fontweight="bold", fontsize=10)
        ax.margins(x=0.06); ax.xaxis.set_major_locator(plt.MaxNLocator(3))
    axes[0].set_yticks(np.arange(len(order)))
    axes[0].set_yticklabels([f"{short[i]} ({res.loc[f'{i}_lo', 'valor']}/{res.loc[f'{i}_hi', 'valor']})" for i in order])
    axes[0].tick_params(axis="y", length=0)
    fig.legend(handles=[Patch(color=BLUE, label="low value"), Patch(color=ORANGE, label="high value")], loc="upper center", ncol=2, bbox_to_anchor=(0.5, -0.02))
    fig.savefig(OUT / "Fig4_sensitivity.png"); plt.close(fig)


if __name__ == "__main__":
    for f in (fig1, fig2, fig3, fig4):
        f(); print("written", f.__name__)
