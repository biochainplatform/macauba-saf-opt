"""
Constrói o arquivo de regiões por MICRORREGIÃO a partir de:

  1) Tabela municipal de qualidade das pastagens do Atlas das Pastagens (LAPIG/UFG)
     — área (ha) de pastagem com degradação severa e intermediária por município.
     Download: https://atlasdaspastagens.ufg.br  (dados por município, CSV/XLSX)
  2) Divisão Territorial Brasileira (DTB 2022) do IBGE — município -> microrregião.
     Já incluída em data/raw/dtb2022_municipio_microrregiao.csv (fonte: geoftp.ibge.gov.br, DTB_2022.zip).
  3) Coordenadas das sedes municipais (data/raw/municipios.csv, já incluído).
  4) (opcional) Fração apta por município (ex.: potencial agrícola A1/A2 do IBGE sem áreas
     protegidas, como em Bolfe et al. 2024), coluna 'apt_fraction' em 0–1.

As colunas de entrada são configuráveis por argumento, porque os nomes variam entre versões.

Exemplo:
  python tools/prepare_regions_microrregiao.py \
      --lapig lapig_pastagem_municipio.csv --lapig-mun cod_municipio \
      --lapig-severe area_degradacao_severa_ha --lapig-inter area_degradacao_intermediaria_ha \
      --out data/regions_microrregiao.csv --min-area 20000
"""
import argparse
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def read_any(path):
    path = Path(path)
    return pd.read_excel(path) if path.suffix.lower() in (".xls", ".xlsx") else pd.read_csv(path, sep=None, engine="python")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lapig", required=True); ap.add_argument("--lapig-mun", required=True)
    ap.add_argument("--lapig-severe", required=True); ap.add_argument("--lapig-inter", required=True)
    ap.add_argument("--dtb", default=ROOT / "data/raw/dtb2022_municipio_microrregiao.csv",
                    help="padrão: DTB 2022 do IBGE já incluída (código de microrregião = UF*1000 + código local)")
    ap.add_argument("--dtb-mun", default="cod_municipio")
    ap.add_argument("--dtb-micro", default="microrregiao_id"); ap.add_argument("--dtb-micro-name", default="microrregiao")
    ap.add_argument("--apt", default=None, help="CSV opcional com colunas cod_municipio, apt_fraction")
    ap.add_argument("--min-area", type=float, default=20000, help="área degradada mínima (ha) para manter a microrregião")
    ap.add_argument("--out", default=ROOT / "data/regions_microrregiao.csv")
    a = ap.parse_args()

    lap = read_any(a.lapig).rename(columns={a.lapig_mun: "cod", a.lapig_severe: "sev", a.lapig_inter: "inter"})
    dtb = read_any(a.dtb).rename(columns={a.dtb_mun: "cod", a.dtb_micro: "micro"})
    if a.dtb_micro_name:
        dtb = dtb.rename(columns={a.dtb_micro_name: "micro_name"})
    mun = pd.read_csv(ROOT / "data/raw/municipios.csv").rename(columns={"codigo_ibge": "cod"})
    est = pd.read_csv(ROOT / "data/raw/estados.csv", encoding="utf-8-sig")
    for df in (lap, dtb, mun):
        df["cod"] = df["cod"].astype(str).str[:7].astype(int)

    df = lap[["cod", "sev", "inter"]].merge(dtb[["cod", "micro"] + (["micro_name"] if "micro_name" in dtb else [])], on="cod")
    df = df.merge(mun[["cod", "latitude", "longitude", "codigo_uf"]], on="cod", how="left")
    if a.apt:
        apt = read_any(a.apt).rename(columns={"cod_municipio": "cod"})
        df = df.merge(apt[["cod", "apt_fraction"]], on="cod", how="left").fillna({"apt_fraction": 1.0})
        df["sev"] *= df["apt_fraction"]; df["inter"] *= df["apt_fraction"]
    df["w"] = df["sev"] + df["inter"]
    g = df.groupby("micro")
    out = pd.DataFrame({
        "area_severe_ha": g["sev"].sum().round(),
        "area_intermediate_ha": g["inter"].sum().round(),
        "lat": g.apply(lambda d: (d["latitude"] * d["w"]).sum() / max(d["w"].sum(), 1e-9), include_groups=False).round(4),
        "lon": g.apply(lambda d: (d["longitude"] * d["w"]).sum() / max(d["w"].sum(), 1e-9), include_groups=False).round(4),
        "codigo_uf": g["codigo_uf"].first(),
        "name": g["micro_name"].first() if "micro_name" in df else g.size().index.astype(str),
    }).reset_index().rename(columns={"micro": "region_id"})
    out = out.merge(est[["codigo_uf", "uf"]], on="codigo_uf", how="left").drop(columns="codigo_uf")
    out = out[out["area_severe_ha"] + out["area_intermediate_ha"] >= a.min_area]
    out["yield_factor"] = 1.0; out["land_rent_factor"] = 1.0
    out.to_csv(a.out, index=False)
    print(f"{len(out)} microrregiões gravadas em {a.out}; área degradada total = "
          f"{(out.area_severe_ha + out.area_intermediate_ha).sum() / 1e6:.1f} Mha")


if __name__ == "__main__":
    main()
