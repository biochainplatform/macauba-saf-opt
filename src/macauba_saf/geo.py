"""Distâncias rodoviárias aproximadas (geodésica x tortuosidade)."""
import numpy as np
import pandas as pd

R_EARTH_KM = 6371.0


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    d = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * R_EARTH_KM * np.arcsin(np.sqrt(d))


def road_distance_matrix(a: pd.DataFrame, b: pd.DataFrame, tortuosity: float) -> pd.DataFrame:
    """Matriz de distâncias (km) entre os índices de a (linhas) e b (colunas)."""
    d = haversine_km(a["lat"].values[:, None], a["lon"].values[:, None],
                     b["lat"].values[None, :], b["lon"].values[None, :])
    return pd.DataFrame(d * tortuosity, index=a.index, columns=b.index)
