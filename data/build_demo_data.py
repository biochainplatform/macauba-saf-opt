"""
Gera os arquivos de entrada do caso demonstrativo (resolução UF) a partir de fontes reais:

- regions_uf_bolfe2024.csv : área de pastagem degradada com potencial de expansão agrícola
  (Bolfe et al. 2024, Land 13:200, doi:10.3390/land13020200) para as seis UFs com valor
  publicado; coordenada = centróide dos municípios da UF (base IBGE via kelvins/municipios-brasileiros).
- hefa_sites.csv           : refinarias existentes (candidatas a coprocessamento/HEFA) e sítios
  greenfield no interior; coordenadas da sede municipal.
- airports_demand.csv      : nós de demanda (aeroportos) com fração da demanda nacional de QAV.
  Repartição regional/estadual: ANP, Anuário Estatístico 2025, seção 3 (vendas de QAV 2024).
  GRU = 30% (ANP 2020a, citado por Capaz et al. 2021). Repartição intrarregional: premissa.

Para a versão por microrregião use tools/prepare_regions_microrregiao.py.
"""
from pathlib import Path
import pandas as pd

HERE = Path(__file__).parent
RAW = HERE / "raw"

mun = pd.read_csv(RAW / "municipios.csv")
est = pd.read_csv(RAW / "estados.csv", encoding="utf-8-sig")
uf_code = dict(zip(est["uf"], est["codigo_uf"]))

# ---------------------------------------------------------------- regiões (UF)
# Área com potencial de expansão agrícola em pastagens degradadas (Mha) – Bolfe et al. 2024
bolfe_mha = {"MT": 5.1, "GO": 4.7, "MS": 4.3, "MG": 4.0, "PA": 2.1, "BA": 1.96}
# Participação da degradação severa dentro da área degradada, por UF:
# baixo vigor / (baixo + médio vigor), MapBiomas Coleção 10, Factsheet Pastagem (10/12/2025), ano 2024.
vigor_baixo_medio = {"MT": (33.9, 43.5), "GO": (19.3, 43.1), "MS": (24.5, 46.0),
                     "MG": (22.2, 46.8), "PA": (13.7, 42.6), "BA": (24.5, 41.0)}

rows = []
for uf, mha in bolfe_mha.items():
    lo, med = vigor_baixo_medio[uf]
    severe_share = lo / (lo + med)
    m = mun[mun["codigo_uf"] == uf_code[uf]]
    rows.append(dict(region_id=uf, name=f"UF {uf}", uf=uf,
                     lat=round(m["latitude"].mean(), 4), lon=round(m["longitude"].mean(), 4),
                     area_severe_ha=round(mha * 1e6 * severe_share),
                     area_intermediate_ha=round(mha * 1e6 * (1 - severe_share)),
                     yield_factor=1.0, land_rent_factor=1.0))
pd.DataFrame(rows).to_csv(HERE / "regions_uf_bolfe2024.csv", index=False)

# ---------------------------------------------------------------- sítios HEFA
def city(nome, uf):
    m = mun[(mun["nome"] == nome) & (mun["codigo_uf"] == uf_code[uf])]
    assert len(m) == 1, (nome, uf)
    return float(m["latitude"].iloc[0]), float(m["longitude"].iloc[0])

sites = [
    ("REPLAN", "Paulínia", "SP", "refinaria"), ("REVAP", "São José dos Campos", "SP", "refinaria"),
    ("REDUC", "Duque de Caxias", "RJ", "refinaria"), ("REGAP", "Betim", "MG", "refinaria"),
    ("MATARIPE", "São Francisco do Conde", "BA", "refinaria"), ("REPAR", "Araucária", "PR", "refinaria"),
    ("REFAP", "Canoas", "RS", "refinaria"), ("RNEST", "Ipojuca", "PE", "refinaria"),
    ("REMAN", "Manaus", "AM", "refinaria"),
    ("GF_RONDONOPOLIS", "Rondonópolis", "MT", "greenfield"), ("GF_RIOVERDE", "Rio Verde", "GO", "greenfield"),
    ("GF_CAMPOGRANDE", "Campo Grande", "MS", "greenfield"), ("GF_UBERLANDIA", "Uberlândia", "MG", "greenfield"),
]
srows = []
for sid, nome, uf, tipo in sites:
    lat, lon = city(nome, uf)
    srows.append(dict(site_id=sid, municipio=nome, uf=uf, type=tipo, lat=lat, lon=lon,
                      capex_factor=1.0 if tipo == "refinaria" else 1.15,   # greenfield: +15% (premissa)
                      ng_cost_factor=1.0 if tipo == "refinaria" else 1.20))  # GN no interior: +20% (premissa)
pd.DataFrame(srows).to_csv(HERE / "hefa_sites.csv", index=False)

# ---------------------------------------------------------------- aeroportos
ap = pd.read_csv(RAW / "ourairports.csv", usecols=["iata_code", "name", "latitude_deg", "longitude_deg", "iso_country"])
ap = ap[ap["iso_country"] == "BR"].dropna(subset=["iata_code"]).set_index("iata_code")
# fração da demanda nacional (%). ANP 2024: SP 50,7; RJ 12,2; DF 5,5; Sudeste restante 4,8;
# Nordeste 15,1; Centro-Oeste sem DF 2,7; Sul 4,8; Norte 4,2.
share = {"GRU": 30.0, "VCP": 10.35, "CGH": 10.35,          # SP (GRU 30%: ANP 2020a via Capaz 2021)
         "GIG": 9.76, "SDU": 2.44,                          # RJ (80/20, premissa)
         "BSB": 5.5,                                        # DF
         "CNF": 4.0, "VIX": 0.8,                            # MG+ES (premissa 5:1)
         "REC": 5.0333, "SSA": 5.0333, "FOR": 5.0334,       # Nordeste (partes iguais, premissa)
         "CGB": 0.9, "GYN": 0.9, "CGR": 0.9,                # CO sem DF (partes iguais, premissa)
         "POA": 1.8, "CWB": 1.8, "FLN": 1.2,                # Sul (3:3:2, premissa)
         "MAO": 2.1, "BEL": 2.1}                            # Norte (partes iguais, premissa)
arows = [dict(airport_id=k, name=ap.loc[k, "name"], lat=ap.loc[k, "latitude_deg"],
              lon=ap.loc[k, "longitude_deg"], share=v / 100) for k, v in share.items()]
a = pd.DataFrame(arows)
assert abs(a["share"].sum() - 1) < 1e-6
a.to_csv(HERE / "airports_demand.csv", index=False)
print("ok:", len(rows), "regiões,", len(srows), "sítios,", len(arows), "aeroportos")
