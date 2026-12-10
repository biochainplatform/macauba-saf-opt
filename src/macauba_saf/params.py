"""Leitura de parâmetros (config/parameters.yaml) e dos dados de entrada (CSV)."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import copy
import yaml
import pandas as pd


def _strip(node):
    """Converte {value: x, unit:..., source:...} em x, recursivamente; mantém dicionários de opções."""
    if isinstance(node, dict):
        if "value" in node and set(node) <= {"value", "unit", "source", "status"}:
            return node["value"]
        return {k: _strip(v) for k, v in node.items()}
    return node


class Params(dict):
    """Dicionário de parâmetros com acesso por caminho: p['agro.plants_per_ha']."""

    def __getitem__(self, key):
        node = dict(self)
        for part in key.split("."):
            node = node[part] if isinstance(node, dict) else node[part]
        return node

    def set(self, key: str, value):
        parts = key.split(".")
        node = self
        for part in parts[:-1]:
            node = node[part]
        node[parts[-1]] = value

    def copy(self) -> "Params":
        return Params(copy.deepcopy(dict(self)))


def load_params(path: str | Path) -> tuple[Params, dict]:
    """Retorna (parâmetros com valores, yaml bruto com unidades/fontes/status)."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return Params(_strip(raw)), raw


@dataclass
class Data:
    regions: pd.DataFrame   # region_id, lat, lon, area_severe_ha, area_intermediate_ha, yield_factor, land_rent_factor
    sites: pd.DataFrame     # site_id, lat, lon, type, capex_factor, ng_cost_factor
    airports: pd.DataFrame  # airport_id, lat, lon, share


def load_data(regions: str | Path, sites: str | Path, airports: str | Path) -> Data:
    r = pd.read_csv(regions)
    s = pd.read_csv(sites)
    a = pd.read_csv(airports)
    for col, default in [("yield_factor", 1.0), ("land_rent_factor", 1.0)]:
        if col not in r:
            r[col] = default
    for col, default in [("capex_factor", 1.0), ("ng_cost_factor", 1.0)]:
        if col not in s:
            s[col] = default
    r["region_id"] = r["region_id"].astype(str)
    a["share"] = a["share"] / a["share"].sum()
    return Data(r.set_index("region_id"), s.set_index("site_id"), a.set_index("airport_id"))
