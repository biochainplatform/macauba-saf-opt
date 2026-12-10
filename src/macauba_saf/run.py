"""
Linha de comando da ferramenta MacaubaSAF-Opt.

Exemplo:
  python -m macauba_saf.run --points 11 --out results/base
  python -m macauba_saf.run --set prices.saf_usd_t=2600 --set scenario.saf_share_target=0.3
"""
from __future__ import annotations
import argparse, json, ast
from pathlib import Path
from .params import load_params, load_data
from .model import build_model, solver
from .pareto import augmecon
from .report import summary_table, plot_pareto

ROOT = Path(__file__).resolve().parents[2]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Otimização multiobjetivo VPL x CO2e da cadeia macaúba → SAF-HEFA")
    ap.add_argument("--params", default=ROOT / "config/parameters.yaml")
    ap.add_argument("--regions", default=ROOT / "data/regions_microrregiao_apta.csv")
    ap.add_argument("--sites", default=ROOT / "data/hefa_sites.csv")
    ap.add_argument("--airports", default=ROOT / "data/airports_demand_anac2025.csv")
    ap.add_argument("--points", type=int, default=11, help="número de pontos da fronteira de Pareto")
    ap.add_argument("--time-limit", type=float, default=300)
    ap.add_argument("--set", action="append", default=[], help="sobrescreve parâmetro: caminho=valor")
    ap.add_argument("--out", default=ROOT / "results/base")
    a = ap.parse_args(argv)

    p, _ = load_params(a.params)
    for kv in a.set:
        k, v = kv.split("=", 1)
        try:
            v = ast.literal_eval(v)
        except (ValueError, SyntaxError):
            pass
        p.set(k, v)
    data = load_data(a.regions, a.sites, a.airports)
    m = build_model(p, data)
    res = augmecon(m, n_points=a.points, opt=solver(a.time_limit))

    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    tab = summary_table(res)
    tab.to_csv(out / "pareto_summary.csv", index=False)
    (out / "solutions.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    plot_pareto(res, out / "pareto_front.png")
    print(f"\nResultados em {out}")
    return res


if __name__ == "__main__":
    main()
