# Data sources

All inputs come from public sources. Third-party data keep their original licences; please cite the original providers when you reuse them.

| File(s) | Content | Source |
| --- | --- | --- |
| `raw/pastagem_vigor_municipio_mapbiomas_c11_2025.csv`, `raw/mapbiomas/*` | Pasture area by vigour class (2025) per municipality; Legal Amazon municipalities; pasture inside conservation units; slope, soil and Indigenous-land crossings by state | MapBiomas Project, Collection 11, via the MapBiomas Platform API (https://brasil.mapbiomas.org). Licence: CC BY 4.0 |
| `raw/dtb2022_municipio_microrregiao.csv`, `raw/municipios.csv`, `raw/estados.csv` | Municipality–microregion correspondence and coordinates | IBGE, Divisão Territorial Brasileira 2022 |
| `raw/zarc_macauba_*.csv` | Municipalities apt for rain-fed *A. aculeata* by climatic risk | MAPA, Agricultural Climatic Risk Zoning (ZARC) for macaúba, Portaria SPA/MAPA nº 2/2024; Tábua de Risco (https://dados.agricultura.gov.br) |
| `raw/fracoes_aptidao_uf.csv`, `raw/pastagem_apta_municipio.csv` | Derived aptitude fractions and apt pasture per municipality | Built by `tools/build_regions_aptidao.py` from the files above |
| `raw/ourairports.csv` | Airport coordinates | OurAirports (https://ourairports.com/data/), public domain |
| `airports_demand_anac2025.csv` | Share of SAF demand per airport | ANP, Anuário Estatístico 2025 (jet fuel sales by region, 2024) × ANAC, Dados Estatísticos do Transporte Aéreo (fuel loaded per airport, 2025) |
| `hefa_sites.csv` | Existing refineries and greenfield candidate sites | Compiled by the authors |
| `regions_uf_bolfe2024.csv` | State-level demo case | Bolfe et al. 2024, Land 13:200, https://doi.org/10.3390/land13020200 |
| `regions_microrregiao_*.csv`, `regions_apta_*.csv` | Model input per microregion | Built by the scripts in `tools/` |
