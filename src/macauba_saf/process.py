"""Coeficientes de balanço de massa e energia: extração (usina de fruto) e refino HEFA."""
from __future__ import annotations
from dataclasses import dataclass
from .params import Params


@dataclass(frozen=True)
class MillCoeffs:
    pulp_oil: float          # t óleo de polpa / t fruto
    kernel_oil: float        # t óleo de amêndoa / t fruto
    cake: float              # t torta / t fruto
    residue_t: float         # t casca+endocarpo / t fruto
    residue_GJ: float        # GJ (PCI) de casca+endocarpo / t fruto
    residue_LHV_GJ_t: float  # PCI médio do resíduo (GJ/t)
    heat_fuel_GJ: float      # GJ de combustível (resíduo) consumido na secagem / t fruto
    surplus_GJ: float        # GJ de resíduo excedente / t fruto
    elec_kWh: float          # kWh / t fruto


def mill_coeffs(p: Params) -> MillCoeffs:
    ff = p["agro.fruit_fractions"]
    res_t = ff["husk"] + ff["endocarp"]
    res_GJ = ff["husk"] * p["mill.LHV_husk_MJ_kg"] + ff["endocarp"] * p["mill.LHV_endocarp_MJ_kg"]
    heat_fuel = p["mill.heat_GJ_t_fruit"] / p["mill.boiler_eff_biomass"]
    surplus = res_GJ - heat_fuel
    if surplus < 0:
        raise ValueError("Resíduo insuficiente para o calor da usina de extração")
    return MillCoeffs(p["agro.pulp_oil_per_t_fruit"], p["agro.kernel_oil_per_t_fruit"],
                      p["mill.cake_per_t_fruit"], res_t, res_GJ, res_GJ / res_t, heat_fuel,
                      surplus, p["mill.electricity_kWh_t_fruit"])


@dataclass(frozen=True)
class HefaCoeffs:
    saf: float; rd: float; naphtha: float   # t / t óleo
    h2_t: float                             # t H2 / t óleo
    heat_GJ: float                          # GJ calor útil / t óleo
    elec_kWh: float                         # kWh / t óleo


def hefa_coeffs(p: Params) -> HefaCoeffs:
    return HefaCoeffs(p["hefa.saf_per_t_oil"], p["hefa.rd_per_t_oil"], p["hefa.naphtha_per_t_oil"],
                      p["hefa.h2_kg_t_oil"] / 1000.0, p["hefa.heat_GJ_t_oil"], p["hefa.electricity_kWh_t_oil"])


def hefa_module_capex_musd(p: Params, size_kt: float) -> float:
    """CAPEX (MUS$) de um módulo HEFA de 'size_kt' kt óleo/ano (lei de escala)."""
    return p["hefa.capex_ref_musd"] * (size_kt / p["hefa.capex_ref_cap_kt_oil"]) ** p["hefa.capex_scale_exp"]


def check_hefa_mass_balance(p: Params) -> float:
    """Fechamento de massa do HEFA: (óleo + H2) − (líquidos) = gases leves, água e CO/CO2 (t/t óleo)."""
    h = hefa_coeffs(p)
    return 1.0 + h.h2_t - (h.saf + h.rd + h.naphtha)
