import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.config import Settings
from app.modeles import Dataset
from app.outils import document_id
from app.outils import AppError

TABLES = {
    Dataset.UTILISATEURS: ("utilisateurs", "email"),
    Dataset.SITES: ("sites", "code"),
    Dataset.RUCHES: ("ruches", "code"),
}


def connect(settings: Settings, **kwargs):
    return psycopg.connect(
        host=settings.postgres_host, port=settings.postgres_port,
        user=settings.postgres_user, password=settings.postgres_password.get_secret_value(),
        dbname=settings.postgres_db, connect_timeout=3,
        options="-c statement_timeout=15000", row_factory=dict_row, **kwargs,
    )


def prepare(settings):
    with connect(settings, autocommit=True) as connection:
        connection.execute(settings.postgres_schema_path.read_text(encoding="utf-8-sig"), prepare=False)


def is_ready(settings):
    try:
        with connect(settings) as connection:
            row = connection.execute(
                "SELECT to_regclass('public.utilisateurs') IS NOT NULL "
                "AND to_regclass('public.sites') IS NOT NULL "
                "AND to_regclass('public.ruches') IS NOT NULL AS ready"
            ).fetchone()
            return bool(row and row["ready"])
    except psycopg.Error:
        return False


def references(settings):
    with connect(settings) as connection:
        return {
            "utilisateurs": {row["email"].lower() for row in connection.execute("SELECT email FROM utilisateurs")},
            "sites": {row["code"] for row in connection.execute("SELECT code FROM sites")},
            "ruches": {row["code"] for row in connection.execute("SELECT code FROM ruches")},
        }


def existing(settings, dataset, documents):
    table, key = TABLES[dataset]
    keys = [document_id(dataset, doc) for doc in documents]
    if not keys:
        return {}
    with connect(settings) as connection:
        query = sql.SQL("SELECT {}, document FROM {} WHERE {} = ANY(%s)").format(
            sql.Identifier(key), sql.Identifier(table), sql.Identifier(key)
        )
        return {row[key]: row["document"] for row in connection.execute(query, (keys,))}


def write(settings, dataset, documents):
    inserted = ignored = 0
    with connect(settings) as connection:
        for doc in documents:
            if dataset == Dataset.UTILISATEURS:
                result = connection.execute(
                    "INSERT INTO utilisateurs(nom,email,document) VALUES (%s,%s,%s) "
                    "ON CONFLICT(email) DO NOTHING RETURNING id",
                    (doc["nom"], doc["email"], Jsonb(doc)),
                ).fetchone()
            elif dataset == Dataset.SITES:
                result = connection.execute(
                    "INSERT INTO sites(code,nom,pays,latitude,longitude,utilisateur_id,document) "
                    "VALUES (%s,%s,%s,%s,%s,(SELECT id FROM utilisateurs WHERE email=%s),%s) "
                    "ON CONFLICT(code) DO NOTHING RETURNING id",
                    (doc["code"], doc["nom"], doc["pays"], doc["latitude"], doc["longitude"],
                     doc["responsable_email"], Jsonb(doc)),
                ).fetchone()
            else:
                result = connection.execute(
                    "INSERT INTO ruches(code,site_id,espece,actif,tags,latitude,longitude,document) "
                    "VALUES (%s,(SELECT id FROM sites WHERE code=%s),%s,%s,%s,%s,%s,%s) "
                    "ON CONFLICT(code) DO NOTHING RETURNING code",
                    (doc["code"], doc["site_code"], doc["espece"], doc["actif"], doc["tags"],
                     doc["latitude"], doc["longitude"], Jsonb(doc)),
                ).fetchone()
            if result:
                inserted += 1
            else:
                table, key = TABLES[dataset]
                row = connection.execute(
                    sql.SQL("SELECT document FROM {} WHERE {}=%s").format(sql.Identifier(table), sql.Identifier(key)),
                    (document_id(dataset, doc),),
                ).fetchone()
                if not row or row["document"] != doc:
                    raise AppError(409, "conflit_identifiant", "L'identifiant existe avec un autre contenu ; le lot SQL est annulé.")
                ignored += 1
    return inserted, ignored


def all_rows(settings, dataset):
    table, key = TABLES[dataset]
    with connect(settings) as connection:
        return list(connection.execute(sql.SQL("SELECT * FROM {} ORDER BY {}").format(sql.Identifier(table), sql.Identifier(key))))


def page(settings, dataset, offset, limit):
    table, key = TABLES[dataset]
    with connect(settings) as connection:
        rows = connection.execute(
            sql.SQL("SELECT document FROM {} ORDER BY {} OFFSET %s LIMIT %s").format(sql.Identifier(table), sql.Identifier(key)),
            (offset, limit),
        )
        return [row["document"] for row in rows]
