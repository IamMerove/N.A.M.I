"""Tests du script d'agrégation (C3) : les entrées corrompues sont bien écartées.

Lancement : uv run pytest
"""

import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "aggregation"))
import nami_aggregator as na  # noqa: E402


@pytest.fixture
def agregateur(tmp_path, monkeypatch):
    """Agrégateur qui lit ses fichiers bruts dans un dossier temporaire."""
    monkeypatch.setattr(na, "RAW_DIR", tmp_path)
    return na.NamiAggregator(run=2026113000, output_dir=tmp_path / "out")


@pytest.fixture
def communes():
    return pd.DataFrame({
        "insee_code": ["97407", "97411", "97421"],
        "nom_commune": ["Le Port", "Saint-Denis", "Salazie"],
        "cle_nom": ["le port", "saint denis", "salazie"],
        "latitude_commune": [-20.937, -20.882, -21.028],
        "longitude_commune": [55.293, 55.451, 55.540],
    })


def test_normaliser_texte():
    assert na.normaliser_texte("L’Étang-Salé") == "l etang sale"
    assert na.normaliser_texte(None) == ""


def test_distance_km_saint_denis_saint_pierre():
    # Environ 50 km à vol d'oiseau entre Saint-Denis et Saint-Pierre
    assert 45 < na.distance_km(-20.882, 55.451, -21.339, 55.478) < 55


def test_cyclones_lignes_corrompues_supprimees(agregateur, tmp_path):
    pd.DataFrame({
        "cyclone_id": ["01SWI2001", "01SWI2001", "01SWI2001", "02SWI2001", "03SWI2001", None],
        "nom_cyc": ["A", "A", "A", "B", "C", "D"],
        "date": ["2002-01-10 06:00:00", "2002-01-10 06:00:00", "pas une date",
                 "2002-02-01 00:00:00", "2002-02-01 00:00:00", "2002-02-02 00:00:00"],
        "lat": [-21.0, -21.0, -21.0, 45.0, -21.5, -21.0],
        "lon": [55.5, 55.5, 55.5, 55.5, 55.0, 55.5],
        "max_wind": [100, 100, 100, 50, 999, 40],
    }).to_csv(tmp_path / "cyclones_cleaned.csv", index=False)

    climato = agregateur.charger_cyclones()

    rejets = agregateur.rapport["sources"]["S2_cyclones_csv"]["rejets"]
    assert rejets == {
        "identifiant, date ou position manquant": 2,  # date invalide + identifiant absent
        "position hors bassin": 1,                    # latitude 45° N
        "vent aberrant": 1,                           # 999 nœuds
        "doublon de position": 1,
    }
    assert len(climato) == 12
    janvier = climato.set_index("mois").loc[1]
    assert janvier["vent_max_historique_mois_kmh"] == pytest.approx(100 * na.NOEUD_EN_KMH)


def test_communiques_dedoublonnes_et_filtres(agregateur, tmp_path, communes):
    communiques = [
        {"title": "Vigilance fortes pluies à Salazie", "url": "u1",
         "date_publication": "2026-11-25", "content": "Restez prudents."},
        {"title": "Travaux sur le port de plaisance", "url": "u2",
         "date_publication": "2026-11-20", "content": "Réfection des pontons."},
        {"title": "Alerte cyclone", "url": "u3", "date_publication": "date inconnue", "content": ""},
        {"title": None, "url": "u4", "date_publication": "2026-11-20", "content": "Orages"},
    ]
    for i, statut in enumerate(["ok", "ok", "error"]):
        contenu = {"extraction_timestamp": f"2026-11-30T1{i}:00:00", "status": statut,
                   "communiques": communiques}
        (tmp_path / f"prefecture_communiques_raw_2026113{i}.json").write_text(
            json.dumps(contenu), encoding="utf-8")

    ile, par_commune = agregateur.charger_communiques(communes, datetime(2026, 11, 30))

    source = agregateur.rapport["sources"]["S3_communiques_prefecture"]
    assert source["lignes_lues"] == 8          # le fichier en erreur est ignoré
    assert source["lignes_retenues"] == 2
    assert source["rejets"]["doublon (même URL)"] == 2
    assert ile["nb_communiques_meteo_30j"] == 1
    assert ile["dernier_communique_meteo_titre"] == "Vigilance fortes pluies à Salazie"
    mentions = par_commune.set_index("insee_code")["nb_communiques_meteo_commune_30j"]
    assert mentions["97421"] == 1   # Salazie
    assert mentions["97407"] == 0   # « le port de plaisance » n'est pas la commune Le Port


def test_refuges_invalides_supprimes(agregateur, tmp_path, communes):
    pd.DataFrame({
        "refuge_id": [1, 1, 2, 3, 4],
        "nom_refuge": ["R1", "R1", "R2", "R3", "R4"],
        "capacite_accueil": [100, 100, -5, 50, 80],
        "commune": ["Saint-Denis", "Saint-Denis", "Salazie", "Commune imaginaire", "salazie "],
        "statut": ["OPERATIONNEL", "OPERATIONNEL", "OPERATIONNEL", "OPERATIONNEL", "operationnel"],
    }).to_csv(tmp_path / "refuge_securises.csv", index=False)

    refuges = agregateur.charger_refuges(communes).set_index("insee_code")

    rejets = agregateur.rapport["sources"]["S4_refuges"]["rejets"]
    assert rejets == {"capacité invalide": 1, "doublon": 1, "commune inconnue": 1}
    assert refuges.loc["97411", "capacite_refuges"] == 100
    # Casse et espaces homogénéisés : « salazie  » / « operationnel » sont acceptés
    assert refuges.loc["97421", "nb_refuges_operationnels"] == 1
