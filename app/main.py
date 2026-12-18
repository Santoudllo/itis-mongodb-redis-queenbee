"""Point d'entrée : toutes les routes de l'API sont écrites dans ce fichier."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app import mongo, postgres, redis
from app.config import Settings, get_settings
from app.modeles import Alerte, Dataset, Inspection, Mesure, Ruche, Site, Utilisateur
from app.outils import AppError, database_errors
from app.validation import import_dataset, load_profiles, validate_dataset
from app.verification import audit_databases, check_readiness, read_dataset


ERREURS_IMPORT = {
    409: {"description": "Identifiant ou événement déjà présent avec un autre contenu"},
    413: {"description": "Trop d'objets dans le lot"},
    422: {"description": "Format ou données refusés"},
    503: {"description": "Base ou configuration indisponible"},
}


def create_app(settings: Settings | None = None):
    """Construire l'API. Les tests peuvent fournir leur propre configuration."""
    configuration = settings or get_settings()

    @asynccontextmanager
    async def demarrage(application):
        # Préparer les bases avant de recevoir les requêtes.
        with database_errors():
            postgres.prepare(configuration)
            mongo.prepare(configuration)
            if not redis.is_ready(configuration):
                raise AppError(503, "redis_indisponible", "Redis doit être disponible au démarrage.")
        load_profiles(configuration)
        yield

    application = FastAPI(
        title="QueenBee API",
        version="1.0.0",
        lifespan=demarrage,
        description="API du TP : validation, import, consultation et vérification des données.",
    )

    @application.exception_handler(AppError)
    async def erreur_metier(request: Request, error: AppError):
        return JSONResponse(
            status_code=error.status,
            content={"code": error.code, "message": str(error), "details": error.details},
        )

    @application.exception_handler(RequestValidationError)
    async def erreur_format(request: Request, error: RequestValidationError):
        erreurs = [
            {"loc": list(item["loc"]), "type": item["type"], "message": item["msg"]}
            for item in error.errors()
        ]
        return JSONResponse(status_code=422, content={"code": "format_invalide", "erreurs": erreurs})

    # 1. Disponibilité et configuration.
    @application.get("/health/live", tags=["Disponibilité"])
    def api_disponible():
        return {"status": "ok"}

    @application.get("/health/ready", tags=["Disponibilité"])
    def bases_disponibles():
        checks = check_readiness(configuration)
        disponible = all(checks.values())
        return JSONResponse(
            status_code=200 if disponible else 503,
            content={"status": "ready" if disponible else "unavailable", "checks": checks},
        )

    @application.get("/configuration/regles", tags=["Configuration"])
    def regles_actives():
        profiles = load_profiles(configuration)
        return {
            "version_contrat": "1",
            "max_batch_size": configuration.max_batch_size,
            "profils_temperature": {name: profile.model_dump() for name, profile in profiles.items()},
            "types_temperature_non_configures": sorted(
                {"temperature_interieure", "temperature_exterieure"} - set(profiles)
            ),
            "duree_max_alertes_jours": configuration.alert_max_days,
            "conservation_mesures_jours": configuration.mesures_retention_days,
        }

    # 2. Vérifier un lot sans l'enregistrer.
    @application.post("/validation/utilisateurs", tags=["Validation sans écriture"], responses=ERREURS_IMPORT)
    def valider_utilisateurs(documents: list[Utilisateur]):
        return validate_dataset(Dataset.UTILISATEURS, documents, configuration)

    @application.post("/validation/sites", tags=["Validation sans écriture"], responses=ERREURS_IMPORT)
    def valider_sites(documents: list[Site]):
        return validate_dataset(Dataset.SITES, documents, configuration)

    @application.post("/validation/ruches", tags=["Validation sans écriture"], responses=ERREURS_IMPORT)
    def valider_ruches(documents: list[Ruche]):
        return validate_dataset(Dataset.RUCHES, documents, configuration)

    @application.post("/validation/mesures", tags=["Validation sans écriture"], responses=ERREURS_IMPORT)
    def valider_mesures(documents: list[Mesure]):
        return validate_dataset(Dataset.MESURES, documents, configuration)

    @application.post("/validation/inspections", tags=["Validation sans écriture"], responses=ERREURS_IMPORT)
    def valider_inspections(documents: list[Inspection]):
        return validate_dataset(Dataset.INSPECTIONS, documents, configuration)

    @application.post("/validation/alertes", tags=["Validation sans écriture"], responses=ERREURS_IMPORT)
    def valider_alertes(documents: list[Alerte]):
        return validate_dataset(Dataset.ALERTES, documents, configuration)

    # 3. Vérifier puis enregistrer dans la base correspondante.
    @application.post("/imports/utilisateurs", tags=["Imports contrôlés"], responses=ERREURS_IMPORT)
    def importer_utilisateurs(documents: list[Utilisateur]):
        return import_dataset(Dataset.UTILISATEURS, documents, configuration)

    @application.post("/imports/sites", tags=["Imports contrôlés"], responses=ERREURS_IMPORT)
    def importer_sites(documents: list[Site]):
        return import_dataset(Dataset.SITES, documents, configuration)

    @application.post("/imports/ruches", tags=["Imports contrôlés"], responses=ERREURS_IMPORT)
    def importer_ruches(documents: list[Ruche]):
        return import_dataset(Dataset.RUCHES, documents, configuration)

    @application.post("/imports/mesures", tags=["Imports contrôlés"], responses=ERREURS_IMPORT)
    def importer_mesures(documents: list[Mesure]):
        return import_dataset(Dataset.MESURES, documents, configuration)

    @application.post("/imports/inspections", tags=["Imports contrôlés"], responses=ERREURS_IMPORT)
    def importer_inspections(documents: list[Inspection]):
        return import_dataset(Dataset.INSPECTIONS, documents, configuration)

    @application.post("/imports/alertes", tags=["Imports contrôlés"], responses=ERREURS_IMPORT)
    def importer_alertes(documents: list[Alerte]):
        return import_dataset(Dataset.ALERTES, documents, configuration)

    # 4. Lire et contrôler ce qui est déjà stocké.
    @application.get("/verification/bases", tags=["Vérification et consultation"])
    def verifier_bases():
        report = audit_databases(configuration)
        return JSONResponse(
            status_code=503 if report["statut"] == "indisponible" else 200,
            content=report,
        )

    @application.get("/donnees/{dataset}", tags=["Vérification et consultation"])
    def consulter_donnees(
        dataset: Dataset,
        offset: int = Query(0, ge=0),
        limit: int = Query(100, ge=1, le=1000),
    ):
        return read_dataset(configuration, dataset, offset, limit)

    return application


app = create_app()
