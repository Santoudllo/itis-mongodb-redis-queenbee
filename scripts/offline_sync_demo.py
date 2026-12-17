"""
Démonstration UC-A01 : saisies hors connexion et synchronisation.

Fonctionnalités :
- UUID généré localement.
- Sauvegarde persistante dans des fichiers JSON.
- Reprise automatique des saisies en attente.
- Synchronisation idempotente avec MongoDB.
- Suppression locale uniquement après confirmation.
- Détection des conflits grâce au versionnement optimiste.

Collection dédiée : queenbee.offline_sync_demo
"""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from pymongo import MongoClient
from pymongo.errors import PyMongoError


# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------

MONGO_URI = "mongodb://localhost:27017"
DB_NAME = "queenbee"
COLLECTION_NAME = "offline_sync_demo"

BASE_DIR = Path(__file__).resolve().parent
QUEUE_DIR = BASE_DIR / "offline_queue"


def maintenant():
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------
# 1. GESTION DE LA FILE D'ATTENTE LOCALE
# ---------------------------------------------------------

def sauvegarder_localement(apiculteur, inspection):
    """Enregistre une inspection localement, sans MongoDB."""

    QUEUE_DIR.mkdir(parents=True, exist_ok=True)

    fichier = QUEUE_DIR / f"{apiculteur}.json"

    if fichier.exists():
        saisies = json.loads(fichier.read_text(encoding="utf-8"))
    else:
        saisies = []

    # Éviter d'enregistrer deux fois le même UUID localement.
    if any(s["_id"] == inspection["_id"] for s in saisies):
        print(f"[LOCAL] Saisie déjà enregistrée : {inspection['_id']}")
        return

    saisies.append(inspection)

    fichier.write_text(
        json.dumps(saisies, indent=4, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"[HORS LIGNE] {apiculteur} : saisie conservée localement.")
    print(f"            UUID : {inspection['_id']}")


def charger_saisies_en_attente():
    """Recharge toutes les inspections conservées sur le disque."""

    saisies = []

    if not QUEUE_DIR.exists():
        return saisies

    for fichier in QUEUE_DIR.glob("*.json"):
        contenu = json.loads(fichier.read_text(encoding="utf-8"))
        saisies.extend(contenu)

    return saisies


def retirer_saisie_synchronisee(identifiant):
    """Retire une saisie locale après confirmation MongoDB."""

    if not QUEUE_DIR.exists():
        return

    for fichier in QUEUE_DIR.glob("*.json"):
        saisies = json.loads(fichier.read_text(encoding="utf-8"))

        nouvelles_saisies = [
            saisie for saisie in saisies
            if saisie["_id"] != identifiant
        ]

        if len(nouvelles_saisies) != len(saisies):
            if nouvelles_saisies:
                fichier.write_text(
                    json.dumps(
                        nouvelles_saisies,
                        indent=4,
                        ensure_ascii=False
                    ),
                    encoding="utf-8"
                )
            else:
                fichier.unlink()


# ---------------------------------------------------------
# 2. SYNCHRONISATION IDEMPOTENTE
# ---------------------------------------------------------

def synchroniser(collection, inspection):
    """Envoie une inspection à MongoDB sans créer de doublon."""

    identifiant = inspection["_id"]

    document = {
        cle: valeur
        for cle, valeur in inspection.items()
        if cle != "_id"
    }

    resultat = collection.update_one(
        {"_id": identifiant},
        {"$setOnInsert": document},
        upsert=True
    )

    if resultat.upserted_id is not None:
        print(f"[201 CREATED] Inspection synchronisée : {identifiant}")
        return "created"

    print(f"[200 OK] Inspection déjà reçue : {identifiant}")
    return "already_received"


def synchroniser_file_attente(collection):
    """Synchronise toutes les saisies locales en attente."""

    saisies = charger_saisies_en_attente()

    if not saisies:
        print("[FILE VIDE] Aucune saisie en attente.")
        return

    print(f"\n{len(saisies)} saisie(s) en attente de synchronisation.")

    synchronisees = 0
    erreurs = 0

    for inspection in saisies:
        try:
            synchroniser(collection, inspection)

            # On retire la saisie seulement après confirmation MongoDB.
            retirer_saisie_synchronisee(inspection["_id"])
            synchronisees += 1

        except PyMongoError as erreur:
            erreurs += 1
            print(f"[ERREUR] Saisie conservée localement : {erreur}")

    print("\nBILAN DE SYNCHRONISATION")
    print(f"Saisies traitées : {synchronisees}")
    print(f"Échecs           : {erreurs}")
    print(f"Restantes        : {len(charger_saisies_en_attente())}")


# ---------------------------------------------------------
# 3. GESTION DES CONFLITS DE VERSION
# ---------------------------------------------------------

def modifier_avec_version(collection, identifiant, version_lue, champs):
    """Modifie un document uniquement si sa version est actuelle."""

    resultat = collection.update_one(
        {"_id": identifiant, "version": version_lue},
        {
            "$set": champs,
            "$inc": {"version": 1}
        }
    )

    if resultat.matched_count == 0:
        print(
            f"[409 CONFLICT] Conflit détecté : "
            f"version attendue {version_lue}, "
            "mais le document a déjà été modifié."
        )
        return False

    print(f"[200 OK] Modification acceptée. Version : {version_lue + 1}")
    return True


# ---------------------------------------------------------
# 4. CRÉATION DE NOUVELLES SAISIES
# ---------------------------------------------------------

def creer_inspection(ruche_id, apiculteur, observation, temperature):
    """Crée une inspection avec un UUID généré côté client."""

    return {
        "_id": str(uuid.uuid4()),
        "ruche_id": ruche_id,
        "apiculteur": apiculteur,
        "observation": observation,
        "temperature": temperature,
        "created_at": maintenant(),
        "version": 1
    }


# ---------------------------------------------------------
# 5. PROGRAMME PRINCIPAL
# ---------------------------------------------------------

def main():

    print("=" * 65)
    print(" UC-A01 : SAISIES HORS CONNEXION ET SYNCHRONISATION")
    print("=" * 65)

    # Les saisies locales sont créées avant toute connexion MongoDB.
    print("\n1. NOUVELLES SAISIES LOCALES")
    print("-" * 65)

    saisie_a = creer_inspection(
        "RU-0142",
        "apiculteur_A",
        "Contrôle de la ruche : activité normale",
        34.5
    )

    saisie_b = creer_inspection(
        "RU-0143",
        "apiculteur_B",
        "Contrôle de la ruche : activité faible",
        32.8
    )

    sauvegarder_localement("apiculteur_A", saisie_a)
    sauvegarder_localement("apiculteur_B", saisie_b)

    print("\nLes saisies sont conservées sur le disque.")

    # -----------------------------------------------------
    # Retour du réseau
    # -----------------------------------------------------

    print("\n2. CONNEXION ET SYNCHRONISATION")
    print("-" * 65)

    client = MongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=3000
    )

    try:
        client.admin.command("ping")

        print("[CONNEXION] MongoDB est disponible.")

        collection = client[DB_NAME][COLLECTION_NAME]

        # Recharge et synchronise toutes les saisies locales.
        synchroniser_file_attente(collection)

        # -------------------------------------------------
        # Rejeu idempotent
        # -------------------------------------------------

        print("\n3. TEST D'IDEMPOTENCE")
        print("-" * 65)

        synchroniser(collection, saisie_a)

        nombre = collection.count_documents({"_id": saisie_a["_id"]})

        print(f"Nombre de documents portant cet UUID : {nombre}")

        if nombre == 1:
            print("[OK] Aucun doublon créé.")

        # -------------------------------------------------
        # Conflit de version
        # -------------------------------------------------

        print("\n4. SIMULATION D'UNE MODIFICATION CONCURRENTE")
        print("-" * 65)

        document = collection.find_one({"_id": saisie_a["_id"]})

        version_a = document["version"]
        version_b = document["version"]

        print(f"Apiculteur A lit la version : {version_a}")
        print(f"Apiculteur B lit la version : {version_b}")

        print("\nApiculteur A modifie le document :")

        modifier_avec_version(
            collection,
            saisie_a["_id"],
            version_a,
            {"observation": "Contrôle effectué par A : activité normale"}
        )

        print("\nApiculteur B tente de modifier son ancienne version :")

        modifier_avec_version(
            collection,
            saisie_a["_id"],
            version_b,
            {"observation": "Contrôle effectué par B : activité faible"}
        )

        # -------------------------------------------------
        # État final
        # -------------------------------------------------

        print("\n5. ÉTAT FINAL DU DOCUMENT")
        print("-" * 65)

        final = collection.find_one({"_id": saisie_a["_id"]})

        print(
            json.dumps(
                final,
                indent=4,
                ensure_ascii=False,
                default=str
            )
        )

        print("\n" + "=" * 65)
        print(" DÉMONSTRATION TERMINÉE")
        print("=" * 65)

    except PyMongoError as erreur:
        print(f"\n[ERREUR MONGODB] {erreur}")
        print("[INFO] Les saisies locales restent conservées.")

    finally:
        client.close()


if __name__ == "__main__":
    main()
