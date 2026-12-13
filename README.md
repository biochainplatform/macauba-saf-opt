# MacaubaSAF-Opt

Open-source bi-objective optimisation of sustainable aviation fuel (SAF) supply chains based on HEFA from macaúba (*Acrocomia aculeata*) pulp oil grown on degraded pastures in Brazil.

The model is a mixed-integer linear programme (MILP) written in [Pyomo](https://www.pyomo.org/) and solved with the open-source [HiGHS](https://highs.dev/) solver. It **maximises net present value (NPV)** and **minimises 30-year life-cycle emissions** of the chain, and it generates the Pareto front with the augmented ε-constraint method (AUGMECON).

This repository accompanies the manuscript:

> Ribeiro TM, Ensinas AV. *From degraded pasture to jet fuel: a profit–climate design of Brazil's macaúba SAF supply chain.* Submitted to Biofuels, Bioproducts and Biorefining (2026).

Archived release: https://doi.org/10.5281/zenodo.25070876 (all versions).

Project page: https://biochainplatform.github.io/macauba-saf-opt/

A Portuguese version of this README is in [README.pt-BR.md](README.pt-BR.md).

## What the model decides

- where to plant macaúba (215 apt microregions, two degradation classes);
- where to place extraction mills and HEFA refineries (9 existing refineries + 4 greenfield sites, 250/500/1000 kt/yr oil modules);
- which hydrogen route (grey SMR, blue SMR + CCS, green electrolysis) and process heat source (natural gas, macaúba residue, purchased biomass) to use;
- how to ship oil and SAF by road to supply 50% of the projected 2050 jet fuel demand at 44 Brazilian airports.

## Installation

Python 3.10 or later.

```bash
pip install -r requirements.txt
```

## Quick start

```bash
# base case of the paper: 215 apt microregions, 11 Pareto points
PYTHONPATH=src python -m macauba_saf.run --points 11 --out results/base

# change any parameter without editing the YAML (path=value)
PYTHONPATH=src python -m macauba_saf.run --set prices.saf_usd_t=2600 \
    --set hydrogen.green_electrolysis.cost_usd_kg=3.0 --out results/h2_3usd

# one-at-a-time sensitivity analysis and land scenarios (24 cases, both Pareto extremes)
PYTHONPATH=src python tools/sensitivity.py

# Figs. 1-4 of the paper (downloads Brazilian state outlines once for Fig. 3)
python tools/paper_figures.py

# tests
PYTHONPATH=src python -m pytest -q tests
```

Each run writes to `--out`:

- `pareto_summary.csv`: NPV, IRR, simple and discounted payback, minimum SAF selling price, chain emissions, SAF carbon intensity (with and without carbon stock change), converted area, hydrogen and heat routes and HEFA modules, for every Pareto point;
- `solutions.json`: area per microregion and degradation class, oil and SAF flows, emissions by stage and yearly cash flow;
- `pareto_front.png`: NPV versus emissions.

The results reported in the paper are in `results/` (`pareto_summary_apta.csv`, `solutions_apta.json`, `sensibilidade*.csv`).

## Repository layout

```
config/parameters.yaml   every parameter with value, unit, source and status (sourced | derived | assumed)
data/                    model inputs (regions, refinery sites, airports) and the scripts that build them
data/raw/                public source data (see data/README.md for sources and licences)
src/macauba_saf/
  params.py      parameter and data loading
  geo.py         road distances (great-circle x tortuosity)
  agro.py        30-year yield ramp, biomass and soil carbon (IPCC Tier 1), agricultural emissions
  process.py     extraction mill and HEFA balances
  economics.py   discount coefficients, cash flow, NPV, IRR, payback, minimum selling price
  model.py       MILP formulation (Pyomo) and HiGHS call
  pareto.py      lexicographic optimisation and AUGMECON
  report.py      solution extraction, carbon intensity, tables and plot
  run.py         command-line interface
tools/
  prepare_regions_microrregiao.py  aggregates municipal pasture data to IBGE microregions
  build_regions_aptidao.py         applies Legal Amazon, protected-area, Indigenous-land, slope, soil, stoniness and ZARC filters
  sensitivity.py                   sensitivity analysis of the paper
  paper_figures.py                 reproduces Figs. 1-4 of the paper into figures/
  build_supporting_information.py  writes paper/Supporting_Information_S1.xlsx (Tables S1-S6) from config/ and results/
paper/                   Supporting Information of the article (Data S1)
tests/test_model.py      checks the MILP against the rebuilt yearly cash flow
```

## Land base

`data/regions_microrregiao_apta.csv` (default) holds low- and medium-vigour pasture in 2025 (MapBiomas Collection 11) per IBGE microregion, after these filters:

- outside the Legal Amazon;
- outside conservation units except environmental protection areas (APAs; `--excluir-apa` removes them too) and outside Indigenous lands;
- slope up to gently rolling, apt soils and stoniness from the IBGE 1:250,000 pedology map;
- municipalities apt for rain-fed *A. aculeata* in the official climatic risk zoning (ZARC, Portaria SPA/MAPA nº 2/2024), at ≤ 20% risk. Use `--zarc data/raw/zarc_macauba_aptos_risco30.csv` for ≤ 30% or `--zarc none` to switch it off.

The result is 24.1 Mha of apt degraded pasture at municipality level; the 215 microregions with at least 10,000 ha (23.7 Mha) form the model input.

## Limitations

- Parameters with status `assumed` in the YAML are provisional; the sensitivity analysis bounds their effect.
- Slope, soil, stoniness and Indigenous-land filters are applied as state-level area fractions.
- The model is steady-state at plantation maturity; the yield ramp enters through the discount coefficients and cumulative emissions.

## How to cite

See [CITATION.cff](CITATION.cff). Software: Ribeiro TM, Ensinas AV. MacaubaSAF-Opt (v1.1.0). Zenodo, 2026, https://doi.org/10.5281/zenodo.25070876. Please cite the paper once published.

## Funding

FAPEMIG (APQ-02805-24), CAPES and CNPq (405602/2023-5, 442025/2023-8 and 313613/2023-0).

## Licence

Code: MIT (see [LICENSE](LICENSE)). Third-party data in `data/raw/` keep their original licences (see [data/README.md](data/README.md)).
