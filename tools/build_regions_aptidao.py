"""
Aplica os filtros de aptidão à pastagem degradada (MapBiomas Coleção 11, 2025) e gera as regiões
candidatas por microrregião.

Entradas (data/raw/mapbiomas/, coletadas pela API pública da Plataforma MapBiomas):
  mapbiomas_vigor_mun_2025_raw.csv      área de pastagem por vigor (baixo/médio/alto) e município
  mapbiomas_mun_amazonia_legal.csv      municípios que intersectam a Amazônia Legal
  mapbiomas_pasture_protected_2025.csv  pastagem de vigor baixo/médio em cada UC (e TI)
  mapbiomas_uc_municipios.csv           municípios intersectados por cada UC
  mapbiomas_crossings_uf.json           por UF, dentro da pastagem de vigor baixo+médio: declividade,
                                        pedologia IBGE 1:250.000, profundidade até pedregosidade, e
                                        área dentro de Terras Indígenas
Opcional:
  --zarc CSV com coluna cod_municipio dos municípios aptos no ZARC da macaúba (A. aculeata)

Filtros (todas as frações são sobre a pastagem de vigor baixo+médio):
  1. Amazônia Legal: municípios que a intersectam são excluídos.
  2. Unidades de conservação (exceto APA, ou incluindo APA com --excluir-apa): a pastagem de cada UC é
     repartida entre os municípios que ela intersecta, na proporção da pastagem degradada municipal.
  3. Terras Indígenas: fração estadual da pastagem degradada dentro de TIs, descontada dos municípios.
  4. Declividade: aptas as classes plano, suave ondulado e ondulado (<= ~20%).
  5. Solo (ZARC: excluir solos rasos, mal drenados ou inundáveis): aptos Latossolo, Argissolo, Nitossolo,
     Cambissolo, Chernossolo, Luvissolo.
  6. Pedregosidade (ZARC: profundidade efetiva >= 80 cm na implantação): apta quando o limiar de
     fragmentos grossos não é atingido antes de 80 cm.
  7. Clima (ZARC), quando --zarc é informado.
  Declividade, solo e pedregosidade entram como frações estaduais combinadas por independência.
"""
import argparse, json, re, unicodedata
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
MB = RAW / "mapbiomas"

SLOPE_APT = {1, 2, 3}
SOIL_APT = {1, 2, 3, 8, 9, 11}          # Argissolo, Cambissolo, Chernossolo, Latossolo, Luvissolo, Nitossolo
STONE_APT = {9, 10, 11}                 # limiar de fragmentos grossos atingido a partir de 80 cm, ou não atingido
FIX = {  # grafias do MapBiomas -> nome e UF da DTB 2022
    "Graccho Cardoso - SE": ("Gracho Cardoso", 28), "Arez - RN": ("Arês", 24), "Assú - RN": ("Açu", 24),
    "Barão do Monte Alto - MG": ("Barão de Monte Alto", 31), "São Luiz do Anauá - RR": ("São Luiz", 14),
    "Boa Esperança do Norte - MT": ("Sorriso", 51),  # criado em 2023; atribuído à microrregião de Sorriso
}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def total(d):
    st = d.get("statistic") or []
    return st[0]["total"] if st else 0.0


def frac(d, apt):
    if not d.get("statistic"):
        return 0.0
    st = d["statistic"][0]
    tot = sum(i["value"] for i in st["items"])
    return (sum(i["value"] for i in st["items"] if i["pixelValue"] in apt) / tot) if tot > 0 else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zarc", default=str(RAW / "zarc_macauba_aptos_risco20.csv"),
                    help="municípios aptos no ZARC (A. aculeata, sequeiro); 'none' desativa o filtro climático")
    ap.add_argument("--excluir-apa", action="store_true")
    ap.add_argument("--min-area", type=float, default=10000)
    ap.add_argument("--out", default=ROOT / "data/regions_microrregiao_apta.csv")
    a = ap.parse_args()

    dtb = pd.read_csv(RAW / "dtb2022_municipio_microrregiao.csv")
    est = pd.read_csv(RAW / "estados.csv", encoding="utf-8-sig")
    dtb = dtb.merge(est[["codigo_uf", "uf", "nome"]].rename(columns={"nome": "uf_nome"}), left_on="cod_uf", right_on="codigo_uf")
    dtb["k"] = dtb.municipio.map(norm) + "|" + dtb.uf

    v = pd.read_csv(MB / "mapbiomas_vigor_mun_2025_raw.csv")
    sp = v.nome.str.rsplit(" - ", n=1, expand=True)
    v["uf"] = sp[1].str.strip()
    v["k"] = sp[0].map(norm) + "|" + v.uf
    v = v.merge(dtb[["k", "cod_municipio"]], on="k", how="left")
    for nome, (mun, ufc) in FIX.items():
        v.loc[v.nome == nome, "cod_municipio"] = int(dtb[(dtb.municipio == mun) & (dtb.cod_uf == ufc)].cod_municipio.iloc[0])
    assert v.cod_municipio.notna().all()
    v = v.merge(est[["uf", "nome"]].rename(columns={"nome": "uf_nome"}), on="uf")
    v["sev0"], v["int0"] = v.baixo, v.medio

    # 1. Amazônia Legal
    la = set(pd.read_csv(MB / "mapbiomas_mun_amazonia_legal.csv").id)
    v["amazonia_legal"] = v.tid.isin(la)

    # 2. Unidades de conservação
    pa = pd.read_csv(MB / "mapbiomas_pasture_protected_2025.csv")
    uc = pa[(pa.tipo == "UC") & (a.excluir_apa | ~pa.apa)]
    um = pd.read_csv(MB / "mapbiomas_uc_municipios.csv").merge(uc[["tid", "baixo", "medio"]], on="tid")
    um = um.merge(v[["tid", "sev0", "int0"]].rename(columns={"tid": "mun_tid"}), on="mun_tid", how="left").fillna(0)
    for c_uc, c_mun, out in [("baixo", "sev0", "uc_sev"), ("medio", "int0", "uc_int")]:
        w = um.groupby("tid")[c_mun].transform("sum")
        um[out] = um[c_uc] * (um[c_mun] / w.where(w > 0, 1))
    uc_mun = um.groupby("mun_tid")[["uc_sev", "uc_int"]].sum()
    v = v.merge(uc_mun, left_on="tid", right_index=True, how="left").fillna({"uc_sev": 0, "uc_int": 0})

    # 3-6. Frações estaduais
    cx = json.load(open(MB / "mapbiomas_crossings_uf.json"))
    rows = []
    for uf_nome in v.uf_nome.unique():
        deg = v.loc[v.uf_nome == uf_nome, ["sev0", "int0"]].sum().sum()
        ti = total(cx.get(f"{uf_nome}|TI", {}))
        rows.append(dict(uf_nome=uf_nome, f_TI=min(1.0, ti / deg) if deg > 0 else 0.0,
                         f_decliv=frac(cx[f"{uf_nome}|declividade"], SLOPE_APT),
                         f_solo=frac(cx[f"{uf_nome}|pedologia"], SOIL_APT),
                         f_pedreg=frac(cx[f"{uf_nome}|pedregosidade"], STONE_APT)))
    fu = pd.DataFrame(rows)
    fu["f_terra"] = fu.f_decliv * fu.f_solo * fu.f_pedreg
    v = v.merge(fu, on="uf_nome")

    # 7. Clima (ZARC)
    if a.zarc and a.zarc.lower() != "none":
        z = set(pd.read_csv(a.zarc).cod_municipio.astype(int))
        v["zarc_apto"] = v.cod_municipio.astype(int).isin(z)
    else:
        v["zarc_apto"] = True

    keep = (~v.amazonia_legal) & v.zarc_apto
    fac = (1 - v.f_TI) * v.f_terra
    v["sev_apta"] = ((v.sev0 - v.uc_sev).clip(lower=0) * fac).where(keep, 0.0)
    v["int_apta"] = ((v.int0 - v.uc_int).clip(lower=0) * fac).where(keep, 0.0)
    v["cod_municipio"] = v.cod_municipio.astype(int)

    cols = ["cod_municipio", "nome", "uf", "sev0", "int0", "amazonia_legal", "uc_sev", "uc_int", "f_TI",
            "f_decliv", "f_solo", "f_pedreg", "zarc_apto", "sev_apta", "int_apta"]
    v[cols].to_csv(RAW / "pastagem_apta_municipio.csv", index=False)
    fu.sort_values("uf_nome").to_csv(RAW / "fracoes_aptidao_uf.csv", index=False)

    # agregação por microrregião (via script geral)
    import subprocess, sys
    tmp = RAW / "_pastagem_apta_tmp.csv"
    v.groupby("cod_municipio")[["sev_apta", "int_apta"]].sum().reset_index().to_csv(tmp, index=False)
    subprocess.run([sys.executable, str(ROOT / "tools/prepare_regions_microrregiao.py"), "--lapig", str(tmp),
                    "--lapig-mun", "cod_municipio", "--lapig-severe", "sev_apta", "--lapig-inter", "int_apta",
                    "--min-area", str(a.min_area), "--out", str(a.out)], check=True)
    tmp.unlink()

    tot0 = (v.sev0 + v.int0).sum() / 1e6
    print(f"Pastagem de vigor baixo+médio: {tot0:.1f} Mha")
    s = v
    print(f"  fora da Amazônia Legal: {((s.sev0 + s.int0)[~s.amazonia_legal]).sum() / 1e6:.1f} Mha")
    print(f"  após UCs e TIs: {(((s.sev0 - s.uc_sev).clip(lower=0) + (s.int0 - s.uc_int).clip(lower=0)) * (1 - s.f_TI))[~s.amazonia_legal].sum() / 1e6:.1f} Mha")
    print(f"  apta (declividade, solo, pedregosidade{', clima' if a.zarc else ''}): "
          f"{(s.sev_apta + s.int_apta).sum() / 1e6:.1f} Mha (severa {s.sev_apta.sum() / 1e6:.1f})")


if __name__ == "__main__":
    main()
