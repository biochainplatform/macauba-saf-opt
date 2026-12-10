"""Fronteira de Pareto VPL x emissões pelo método ε-restrito aumentado (AUGMECON, Mavrotas 2009)."""
from __future__ import annotations
import numpy as np
import pyomo.environ as pyo
from .model import solve, solver
from .report import extract_solution


def _reset(m):
    for name in ("c_eps", "c_lex", "s_eps", "obj"):
        if hasattr(m, name):
            m.del_component(name)


def optimize_single(m, objective: str, opt=None, tol: float = 1e-5):
    """Otimização lexicográfica: 'npv' (máx VPL, depois mín GHG) ou 'ghg' (mín GHG, depois máx VPL)."""
    opt = opt or solver()
    _reset(m)
    if objective == "npv":
        m.obj = pyo.Objective(expr=m.NPV, sense=pyo.maximize)
        if not solve(m, opt):
            raise RuntimeError("Problema inviável (máx VPL)")
        best = pyo.value(m.NPV)
        m.del_component("obj")
        m.c_lex = pyo.Constraint(expr=m.NPV >= best - tol * max(1.0, abs(best)))
        m.obj = pyo.Objective(expr=m.GHG, sense=pyo.minimize)
    else:
        m.obj = pyo.Objective(expr=m.GHG, sense=pyo.minimize)
        if not solve(m, opt):
            raise RuntimeError("Problema inviável (mín GHG)")
        best = pyo.value(m.GHG)
        m.del_component("obj")
        m.c_lex = pyo.Constraint(expr=m.GHG <= best + tol * max(1.0, abs(best)))
        m.obj = pyo.Objective(expr=m.NPV, sense=pyo.maximize)
    solve(m, opt)
    sol = extract_solution(m)
    _reset(m)
    return sol


def augmecon(m, n_points: int = 11, opt=None, delta: float = 1e-3, verbose: bool = True):
    """Gera n_points soluções eficientes entre os extremos da tabela de payoff."""
    opt = opt or solver()
    s_npv = optimize_single(m, "npv", opt)
    s_ghg = optimize_single(m, "ghg", opt)
    e_hi, e_lo = s_npv["GHG_Mt"], s_ghg["GHG_Mt"]
    rng = max(e_hi - e_lo, 1e-9)
    if verbose:
        print(f"Payoff: máx VPL -> VPL={s_npv['NPV_MUSD']:.1f} MUS$, GHG={e_hi:.2f} Mt | "
              f"mín GHG -> VPL={s_ghg['NPV_MUSD']:.1f} MUS$, GHG={e_lo:.2f} Mt")
    sols = []
    for i, eps in enumerate(np.linspace(e_hi, e_lo, n_points)):
        _reset(m)
        m.s_eps = pyo.Var(within=pyo.NonNegativeReals)
        m.c_eps = pyo.Constraint(expr=m.GHG + m.s_eps == eps)
        m.obj = pyo.Objective(expr=m.NPV + delta * m.s_eps / rng, sense=pyo.maximize)
        if solve(m, opt):
            sol = extract_solution(m)
            sol.update(point=i, epsilon_Mt=float(eps))
            sols.append(sol)
            if verbose:
                print(f"  ponto {i:2d}: ε={eps:9.2f}  VPL={sol['NPV_MUSD']:10.1f} MUS$  GHG={sol['GHG_Mt']:9.2f} Mt  "
                      f"CI_SAF={sol['CI_SAF_g_MJ']:6.1f} g/MJ  H2={sol['h2_mix']}")
        elif verbose:
            print(f"  ponto {i:2d}: inviável")
    _reset(m)
    return dict(max_npv=s_npv, min_ghg=s_ghg, points=sols)
