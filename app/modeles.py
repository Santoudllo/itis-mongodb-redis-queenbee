"""Formats des six datasets : champs obligatoires, types et unités."""
from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated, Literal
from pydantic import (
    AwareDatetime, BaseModel, ConfigDict, EmailStr, Field, StrictBool,
    StringConstraints, field_validator, model_validator,
)


Identifier = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")]


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


Number = Annotated[float, Field(strict=True, allow_inf_nan=False)]


class Dataset(StrEnum):
    UTILISATEURS = "utilisateurs"
    SITES = "sites"
    RUCHES = "ruches"
    MESURES = "mesures"
    INSPECTIONS = "inspections"
    ALERTES = "alertes"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)

    @field_validator("*", mode="after")
    @classmethod
    def dates_utc(cls, value):
        if isinstance(value, datetime):
            value = value.astimezone(timezone.utc)
            # BSON conserve les millisecondes : normaliser avant calcul des identités.
            return value.replace(microsecond=(value.microsecond // 1000) * 1000)
        return value


class Provenance(StrictModel):
    source: Text
    nature: Literal["simulation", "observation", "prevision", "modele"]
    collecte_le: AwareDatetime


class Document(StrictModel):
    provenance: Provenance


class Utilisateur(Document):
    nom: Text
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normaliser_email(cls, value):
        return str(value).lower()


class Site(Document):
    code: Identifier
    nom: Text
    pays: Text
    latitude: Number = Field(ge=-90, le=90)
    longitude: Number = Field(ge=-180, le=180)
    responsable_email: EmailStr

    @field_validator("responsable_email")
    @classmethod
    def normaliser_email(cls, value):
        return str(value).lower()


class Ruche(Document):
    code: Identifier
    site_code: Identifier
    espece: Text = "Apis mellifera"
    actif: StrictBool = True
    tags: list[Text] = Field(default_factory=list)
    latitude: Number = Field(ge=-90, le=90)
    longitude: Number = Field(ge=-180, le=180)


class Mesure(Document):
    id: Identifier
    sujet_type: Literal["ruche", "site"]
    sujet_id: Identifier
    capteur_id: Identifier
    type: Literal["temperature_interieure", "temperature_exterieure", "humidite", "poids"]
    valeur: Number
    unite: Literal["C", "%", "kg"]
    date: AwareDatetime

    @model_validator(mode="after")
    def verifier_unite(self):
        attendue = {"humidite": "%", "poids": "kg"}.get(self.type, "C")
        if self.unite != attendue:
            raise ValueError(f"Unité attendue : {attendue}")
        if self.type == "temperature_interieure" and self.sujet_type != "ruche":
            raise ValueError("Une température intérieure doit désigner une ruche")
        if self.type == "humidite" and not 0 <= self.valeur <= 100:
            raise ValueError("L'humidité doit être comprise entre 0 et 100")
        if self.type == "poids" and self.valeur < 0:
            raise ValueError("Le poids ne peut pas être négatif")
        return self


class Observation(StrictModel):
    type: Text
    texte: Text | None = None
    etat: Text | None = None
    niveau: Number | None = Field(default=None, ge=0)
    photos: list[Text] = Field(default_factory=list)


class Inspection(Document):
    id: Identifier
    ruche_id: Identifier
    date: AwareDatetime
    etat: Literal["bon", "surveillance", "critique"]
    observations: list[Observation] = Field(min_length=1)


class Alerte(Document):
    id: Identifier
    mesure_id: Identifier
    regle: Literal["temperature_haute", "temperature_basse"]
    version_regle: Text
    gravite: Literal["information", "avertissement", "critique"]
    message: Text
    date_creation: AwareDatetime
    expire_le: AwareDatetime

    @model_validator(mode="after")
    def verifier_expiration(self):
        if self.expire_le <= self.date_creation:
            raise ValueError("expire_le doit être postérieur à date_creation")
        return self


MODELS = {
    Dataset.UTILISATEURS: Utilisateur, Dataset.SITES: Site, Dataset.RUCHES: Ruche,
    Dataset.MESURES: Mesure, Dataset.INSPECTIONS: Inspection, Dataset.ALERTES: Alerte,
}
