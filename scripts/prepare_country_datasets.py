"""Préparer les six datasets pour le Sénégal, le Cameroun et la Côte d'Ivoire.

Géographie GeoNames et météo ERA5 via Open-Meteo ; ruchers et capteurs internes
simulés pour le TP. Ne charge aucune base et ne transforme pas la météo en
observations de capteurs.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import time
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = "prepare_sn_cm_ci-v1"
START, END = "2025-03-21", "2025-03-27"
LOCATIONS = [
    ("SN", "Sénégal", "DAKAR", "Dakar", 2253354),
    ("SN", "Sénégal", "KOLDA", "Kolda", 2249782),
    ("CM", "Cameroun", "NGAOUNDERE", "Ngaoundere", 2224827),
    ("CM", "Cameroun", "GAROUA", "Garoua", 2231320),
    ("CI", "Côte d'Ivoire", "ABIDJAN", "Abidjan", 2293538),
    ("CI", "Côte d'Ivoire", "BOUAKE", "Bouake", 2290956),
]
PROFILES = {
    "temperature_exterieure": {
        "min_c": -50.0, "max_c": 60.0, "alerte_basse_c": None, "alerte_haute_c": 35.0,
        "version": "sn-cm-ci-era5-relecture-tp-v1",
        "justification": "Meteo historique ERA5 par Open-Meteo : valeurs issues d'un modele, pas d'un capteur. Bornes -50/60 C et seuil 35 C choisis pour le controle pedagogique du TP, sans diagnostic apicole.",
    },
    "temperature_interieure": {
        "min_c": 0.0, "max_c": 60.0, "alerte_basse_c": None, "alerte_haute_c": 40.0,
        "version": "sn-cm-ci-interieur-simulation-v1",
        "justification": "Temperatures interieures ENTIEREMENT SIMULEES pour le TP. Bornes 0/60 C et seuil 40 C pedagogiques ; aucun releve de capteur ni seuil biologique revendique.",
    },
}


def iso(value):
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def provenance(source, nature, collected):
    return {"source": source, "nature": nature, "collecte_le": collected}


def cached_json(path, url):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8")), {"nom": path.name, "url": url, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "QueenBee-TP/1.0"})
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read()
            value = json.loads(raw)
            if value.get("error"):
                raise ValueError("Erreur API : " + value.get("reason", "non precisee"))
            path.write_bytes(raw)
            return value, {"nom": path.name, "url": url, "sha256": hashlib.sha256(raw).hexdigest()}
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def collect_location(location):
    country_code, country, slug, query, geoname_id = location
    raw = ROOT / "data/sources/sn_cm_ci"
    raw.mkdir(parents=True, exist_ok=True)
    geo_url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({
        "name": query, "count": 5, "language": "fr", "format": "json", "countryCode": country_code,
    })
    geo, geo_source = cached_json(raw / f"geo_{country_code}_{slug}.json", geo_url)
    matching = [place for place in geo.get("results", [])
                if place.get("country_code") == country_code and place.get("id") == geoname_id]
    if len(matching) != 1:
        raise ValueError("Ville/pays inattendus : " + country_code + "/" + slug)
    place = matching[0]
    weather_url = "https://archive-api.open-meteo.com/v1/archive?" + urllib.parse.urlencode({
        "latitude": place["latitude"], "longitude": place["longitude"], "start_date": START, "end_date": END,
        "hourly": "temperature_2m,relative_humidity_2m", "models": "era5", "timezone": "GMT",
    })
    weather, weather_source = cached_json(raw / f"meteo_{country_code}_{slug}_{START}_{END}_era5.json", weather_url)
    if weather.get("utc_offset_seconds") != 0:
        raise ValueError("Les heures météo doivent être en UTC")
    units = weather["hourly_units"]
    if units.get("temperature_2m") != "°C" or units.get("relative_humidity_2m") != "%":
        raise ValueError("Unités inattendues dans la réponse météo")
    if len(weather["hourly"]["time"]) != 168:
        raise ValueError("La semaine doit comporter 168 relevés horaires")
    print(country + " / " + place["name"] + " : geographie verifiee, meteo ERA5 recue", flush=True)
    return {
        "country_code": country_code, "country": country, "slug": slug, "place": place,
        "geo_source": geo_source, "weather_source": weather_source, "weather": weather,
    }


def build(locations, created):
    collected = iso(created)
    data = {name: [] for name in ("utilisateurs", "sites", "ruches", "mesures", "inspections", "alertes")}
    for code, country in dict((row[0], row[1]) for row in LOCATIONS).items():
        data["utilisateurs"].append({
            "nom": "Responsable fictif TP - " + country, "email": "responsable-" + code.lower() + "@example.org",
            "provenance": provenance("queenbee:simulation:" + code + "; compte sans identite reelle", "simulation", collected),
        })
    missing = 0
    start = datetime.fromisoformat(START).replace(tzinfo=timezone.utc)
    for location in locations:
        code, country, slug = location["country_code"], location["country"], location["slug"]
        place, weather = location["place"], location["weather"]
        site_code = code + "-" + slug + "-TP"
        data["sites"].append({
            "code": site_code, "nom": "Rucher TP FICTIF de " + place["name"] + " - position de ville",
            "pays": country, "latitude": place["latitude"], "longitude": place["longitude"],
            "responsable_email": "responsable-" + code.lower() + "@example.org",
            "provenance": provenance(location["geo_source"]["url"] + "; ville reelle, rucher TP fictif, pas GPS d'exploitation", "simulation", collected),
        })
        hourly = weather["hourly"]
        for index, timestamp in enumerate(hourly["time"]):
            date = datetime.fromisoformat(timestamp).replace(tzinfo=timezone.utc)
            for variable, measurement_type, unit, suffix in (
                ("temperature_2m", "temperature_exterieure", "C", "T"),
                ("relative_humidity_2m", "humidite", "%", "RH"),
            ):
                value = hourly[variable][index]
                if value is None:
                    missing += 1
                    continue
                data["mesures"].append({
                    "id": f"ERA5-{code}-{slug}-{suffix}-" + date.strftime("%Y%m%dT%H%M%SZ"),
                    "sujet_type": "site", "sujet_id": site_code, "capteur_id": "ERA5-" + variable,
                    "type": measurement_type, "valeur": float(value), "unite": unit, "date": iso(date),
                    "provenance": provenance(location["weather_source"]["url"] + "; reanalyse ERA5, pas un capteur de ruche", "modele", collected),
                })
        for hive_number in range(1, 6):
            hive_code = f"RU-{code}-{slug}-{hive_number:02d}"
            data["ruches"].append({
                "code": hive_code, "site_code": site_code, "espece": "Apis mellifera", "actif": True,
                "tags": ["FICTIF-TP", code, "position-de-ville-pas-GPS-rucher"],
                "latitude": place["latitude"], "longitude": place["longitude"],
                "provenance": provenance("queenbee:simulation:" + code + "/" + slug + "; aucune colonie reelle revendiquee", "simulation", collected),
            })
            for reading in range(28):
                date = start + timedelta(hours=reading * 6)
                wave = math.sin(reading * math.pi / 2)
                interior = 43.0 if hive_number == 5 and reading % 7 == 0 else round(33.0 + wave * 2.0 + hive_number * 0.2, 2)
                weight = round(18 + hive_number * 1.4 + reading * 0.12, 2)
                for measurement_type, unit, value, suffix in (
                    ("temperature_interieure", "C", interior, "INT"),
                    ("poids", "kg", weight, "POIDS"),
                ):
                    data["mesures"].append({
                        "id": f"SIM-{hive_code}-{suffix}-" + date.strftime("%Y%m%dT%H%M%SZ"),
                        "sujet_type": "ruche", "sujet_id": hive_code, "capteur_id": "SIM-" + hive_code + "-" + suffix,
                        "type": measurement_type, "valeur": value, "unite": unit, "date": iso(date),
                        "provenance": provenance("queenbee:simulation-deterministe:" + code + "/" + slug + "; valeur TP, pas un capteur reel", "simulation", collected),
                    })
            data["inspections"].append({
                "id": "INS-SIM-" + hive_code, "ruche_id": hive_code,
                "date": iso(start + timedelta(days=6, hours=10, minutes=hive_number)),
                "etat": "surveillance" if hive_number % 2 == 0 else "bon",
                "observations": [
                    {"type": "note", "texte": "Inspection ENTIEREMENT FICTIVE pour le TP. Site, colonie, date et etat sanitaire ne sont pas des observations de terrain."},
                    {"type": "varroa_simule", "niveau": float(hive_number), "texte": "Nombre fictif choisi pour tester les observations ; aucun diagnostic reel."},
                ],
                "provenance": provenance("queenbee:inspection-simulee:" + code + "/" + slug, "simulation", collected),
            })
    for measure in data["mesures"]:
        profile = PROFILES.get(measure["type"])
        if profile and measure["valeur"] > profile["alerte_haute_c"]:
            origin = "METEO ERA5 MODELISEE" if measure["provenance"]["nature"] == "modele" else "SIMULATION DE CAPTEUR"
            data["alertes"].append({
                "id": "A-" + measure["id"], "mesure_id": measure["id"], "regle": "temperature_haute",
                "version_regle": profile["version"], "gravite": "information",
                "message": f"RELECTURE TP - {origin} : {measure['valeur']:g} C le {measure['date']} > seuil pedagogique {profile['alerte_haute_c']:g} C. Aucun danger actuel affirme.",
                "date_creation": collected, "expire_le": iso(created + timedelta(days=7)),
                "provenance": provenance("queenbee:alerte-calculee-sn-cm-ci; origine mesure=" + measure["provenance"]["nature"] + "; regle pedagogique", "modele", collected),
            })
    return data, missing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replace", action="store_true", help="Remplacer explicitement un jeu préparé par un ancien générateur")
    args = parser.parse_args()
    output = ROOT / "data/datasets"
    manifest_path = output / "manifest.json"
    previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    if previous and previous.get("generateur") != GENERATOR and not args.replace:
        raise SystemExit("Autre jeu présent : utiliser --replace pour le remplacer explicitement.")
    created = datetime.fromisoformat(previous["prepare_le"].replace("Z", "+00:00")) if previous.get("generateur") == GENERATOR else datetime.now(timezone.utc)
    created = created.replace(microsecond=created.microsecond // 1000 * 1000)
    with ThreadPoolExecutor(max_workers=3) as pool:
        locations = list(pool.map(collect_location, LOCATIONS))
    data, missing = build(locations, created)
    sources = [entry for location in locations for entry in (location["geo_source"], location["weather_source"])]
    manifest = {
        "generateur": GENERATOR, "prepare_le": iso(created),
        "pays": ["Sénégal", "Cameroun", "Côte d'Ivoire"],
        "periode_meteo": {"debut": START, "fin": END, "modele": "ERA5", "fuseau": "UTC"},
        "compteurs": {key: len(value) for key, value in data.items()},
        "villes": [{
            "pays": location["country"], "code_pays": location["country_code"], "ville": location["place"]["name"],
            "geonames_id": location["place"]["id"], "latitude_ville": location["place"]["latitude"],
            "longitude_ville": location["place"]["longitude"],
            "latitude_grille_era5": location["weather"]["latitude"], "longitude_grille_era5": location["weather"]["longitude"],
        } for location in locations],
        "mesures_par_nature": {nature: sum(doc["provenance"]["nature"] == nature for doc in data["mesures"]) for nature in ("modele", "simulation")},
        "valeurs_meteo_manquantes_non_remplacees": missing,
        "sources": sources,
        "attribution": "Weather data by Open-Meteo.com ; reanalyse ERA5 : ECMWF/Copernicus C3S ; geographie : GeoNames via Open-Meteo.",
        "licence_donnees_api": {"nom": "CC BY 4.0", "url": "https://open-meteo.com/en/licence"},
        "limites": [
            "Les localites et leurs coordonnees sont reelles ; les ruchers, utilisateurs, ruches, inspections et capteurs internes sont fictifs.",
            "La meteo ERA5 est une reanalyse de modele aux coordonnees demandees, pas une mesure de terrain ni une temperature interne de ruche.",
            "Les poids et temperatures interieures sont simules, identifies SIM et nature=simulation.",
            "Les alertes sont une relecture historique avec des seuils de TP, pas un signalement reel de danger.",
            "Les horodatages meteo originaux sont conserves ; collecte_le indique la recuperation/preparation locale.",
        ],
    }
    # Préparer intégralement les six fichiers avant de remplacer le jeu précédent.
    output.mkdir(parents=True, exist_ok=True)
    for dataset, documents in data.items():
        (output / ("dataset-" + dataset + ".json")).write_text(json.dumps(documents, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (ROOT / "config/temperature_profiles.json").write_text(json.dumps(PROFILES, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest["compteurs"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
