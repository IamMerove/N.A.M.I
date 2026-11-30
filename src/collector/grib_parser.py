"""Parsing des fichiers GRIB2 AROME-OM Océan Indien (Source 1 - suite de api_meteo.py).

Lit un fichier GRIB2 téléchargé depuis l'API Météo-France, ne garde que les
variables utiles à NAMI, homogénéise les unités et sauvegarde un tableau
« une ligne = un point de grille » au format Parquet, partitionné par run :

    data/processed/meteo/run=AAAAMMJJHH/echeance=006H/part-0.parquet

Ce partitionnement permet ensuite d'interroger l'historique des runs avec Spark.
"""

import logging
import re
import sys
import warnings
from pathlib import Path

import cfgrib
import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("GribParser")

# cfgrib fusionne les messages GRIB avec xarray, qui émet un avertissement de
# changement de comportement futur sans conséquence ici.
warnings.filterwarnings("ignore", category=FutureWarning, module="cfgrib")

# Variables retenues : nom cfgrib -> (nom de colonne NAMI, conversion d'unité)
VARIABLES = {
    "t2m": ("temperature_c", lambda x: x - 273.15),        # K -> °C
    "r2": ("humidite_pct", lambda x: x),                    # %
    "si10": ("vent_kmh", lambda x: x * 3.6),                # m/s -> km/h
    "wdir10": ("vent_direction_deg", lambda x: x % 360),    # degrés (0-360)
    "fg10": ("rafale_max_kmh", lambda x: x * 3.6),          # m/s -> km/h
    "prmsl": ("pression_hpa", lambda x: x / 100),           # Pa -> hPa
    "tp": ("precipitation_cumul_mm", lambda x: x),          # kg/m² = mm
    "unknown": ("nebulosite_pct", lambda x: x),             # couverture nuageuse (param. GRIB 0/6/1)
    "ssrd": ("rayonnement_cumul_jm2", lambda x: x),         # J/m²
}

# Bornes physiques plausibles pour détecter les valeurs corrompues
PLAUSIBLE_RANGES = {
    "temperature_c": (-10, 50),
    "humidite_pct": (0, 100.5),
    "vent_kmh": (0, 400),
    "rafale_max_kmh": (0, 450),
    "pression_hpa": (850, 1090),
    "precipitation_cumul_mm": (0, 2000),
    "nebulosite_pct": (0, 100.5),
}

FILENAME_PATTERN = re.compile(r"run(\d{8})_(\d{2})_(\d{3}H)")


class GribParser:
    """Transforme un fichier GRIB2 AROME-OM en tableau Parquet exploitable."""

    def __init__(
        self,
        output_dir: str | Path = "data/processed/meteo",
        bbox: tuple[float, float, float, float] | None = None,
    ):
        """
        Args:
            output_dir: dossier racine des fichiers Parquet partitionnés.
            bbox: zone à conserver (lat_min, lat_max, lon_min, lon_max).
                  None = tout le domaine océan Indien (utile pour le suivi des cyclones).
        """
        self.output_dir = Path(output_dir)
        self.bbox = bbox

    def read(self, grib_path: Path) -> pd.DataFrame:
        """Lit le GRIB2 et renvoie un DataFrame (un point de grille par ligne)."""
        if not grib_path.exists():
            raise FileNotFoundError(f"Fichier GRIB2 introuvable : {grib_path}")

        logger.info(f"Lecture du fichier {grib_path} ...")
        # Un GRIB2 contient plusieurs « hypercubes » (niveaux 2 m, 10 m, surface...)
        datasets = cfgrib.open_datasets(str(grib_path), backend_kwargs={"indexpath": ""})

        columns: dict[str, np.ndarray] = {}
        lat = lon = None
        run_time = valid_time = None
        for ds in datasets:
            if self.bbox:
                lat_min, lat_max, lon_min, lon_max = self.bbox
                # Les latitudes sont rangées du nord au sud dans le fichier
                ds = ds.sel(
                    latitude=slice(lat_max, lat_min), longitude=slice(lon_min, lon_max)
                )
            for name, da in ds.data_vars.items():
                if name not in VARIABLES:
                    logger.info(f"Variable ignorée : {name} ({da.attrs.get('GRIB_name', '?')})")
                    continue
                column, convert = VARIABLES[name]
                columns[column] = convert(da.values.astype("float64")).astype("float32").ravel()
                if lat is None:
                    lat2d, lon2d = np.meshgrid(ds.latitude.values, ds.longitude.values, indexing="ij")
                    lat, lon = lat2d.ravel().astype("float32"), lon2d.ravel().astype("float32")
                    run_time = pd.Timestamp(ds.time.values)
                    valid_time = pd.Timestamp(ds.valid_time.values)

        missing = [col for col, _ in VARIABLES.values() if col not in columns]
        if missing:
            logger.warning(f"Variables attendues absentes du fichier : {missing}")
        if lat is None:
            raise ValueError("Aucune variable exploitable trouvée dans le fichier GRIB2.")

        df = pd.DataFrame({"latitude": lat, "longitude": lon, **columns})
        df.insert(0, "run_utc", run_time)
        df.insert(1, "prevision_utc", valid_time)
        df.insert(2, "echeance_h", int((valid_time - run_time).total_seconds() // 3600))
        logger.info(f"{len(df):,} points de grille lus, {len(columns)} variables retenues.")
        return df

    @staticmethod
    def clean(df: pd.DataFrame) -> pd.DataFrame:
        """Supprime les points incomplets ou hors des bornes physiques plausibles."""
        initial = len(df)
        df = df.dropna()
        dropped_nan = initial - len(df)

        mask = pd.Series(True, index=df.index)
        for column, (low, high) in PLAUSIBLE_RANGES.items():
            if column in df:
                out = ~df[column].between(low, high)
                if out.any():
                    logger.warning(f"{out.sum()} valeur(s) hors bornes pour {column}")
                mask &= ~out
        df = df[mask]

        logger.info(
            f"Nettoyage : {dropped_nan} ligne(s) incomplète(s) et "
            f"{(~mask).sum()} ligne(s) hors bornes supprimées."
        )
        return df.reset_index(drop=True)

    def save(self, df: pd.DataFrame, grib_path: Path) -> Path:
        """Sauvegarde en Parquet, dans un dossier par run et par échéance."""
        match = FILENAME_PATTERN.search(grib_path.name)
        if match:
            run_tag = match.group(1) + match.group(2)
            echeance = match.group(3)
        else:
            run_tag = df["run_utc"].iloc[0].strftime("%Y%m%d%H")
            echeance = f"{int(df['echeance_h'].iloc[0]):03d}H"

        target_dir = self.output_dir / f"run={run_tag}" / f"echeance={echeance}"
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / "part-0.parquet"
        df.to_parquet(
            target,
            index=False,
            compression="snappy",
            coerce_timestamps="us",  # Spark ne lit pas les dates en nanosecondes
            allow_truncated_timestamps=True,
        )
        size_mb = target.stat().st_size / 1_000_000
        logger.info(f"Données parsées sauvegardées : {target} ({size_mb:.1f} Mo)")
        return target

    def run(self, grib_path: str | Path) -> Path:
        """Point d'entrée : lecture, nettoyage, sauvegarde."""
        grib_path = Path(grib_path)
        df = self.clean(self.read(grib_path))
        return self.save(df, grib_path)


def latest_grib(raw_dir: str | Path = "data/raw") -> Path:
    """Renvoie le fichier GRIB2 de run le plus récent dans data/raw/."""
    files = sorted(Path(raw_dir).glob("meteo_raw_run*.grib2"))
    if not files:
        raise FileNotFoundError(f"Aucun fichier meteo_raw_run*.grib2 dans {raw_dir}")
    return files[-1]


if __name__ == "__main__":
    try:
        path = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_grib()
        GribParser().run(path)
    except Exception as err:  # noqa: BLE001
        logger.critical(f"Échec du parsing GRIB2 : {err}")
        sys.exit(1)
