"""Alertes sous un préfixe dédié, doublons et expiration atomiques."""
import json
from datetime import datetime, timezone
from redis import Redis
from redis.exceptions import RedisError

from app.outils import business_key, canonical_json
from app.outils import AppError

# Vérifier le lot entier avant d'écrire. Deux clés : identifiant et événement.
IMPORT_LUA = """
for i = 1, #KEYS, 2 do
    local j = (i + 1) / 2
    local payload = ARGV[2*j - 1]
    local by_id = redis.call('GET', KEYS[i])
    local by_event = redis.call('GET', KEYS[i+1])
    if (by_id and by_id ~= payload) or (by_event and by_event ~= payload) then
        return {0, j, 0}
    end
end
local inserted = 0
local ignored = 0
for i = 1, #KEYS, 2 do
    local j = (i + 1) / 2
    local payload = ARGV[2*j - 1]
    local expiration = ARGV[2*j]
    if redis.call('EXISTS', KEYS[i]) == 0 then
        inserted = inserted + 1
    else
        ignored = ignored + 1
    end
    redis.call('SET', KEYS[i], payload, 'PXAT', expiration)
    redis.call('SET', KEYS[i+1], payload, 'PXAT', expiration)
end
return {1, inserted, ignored}
"""


def connect(settings):
    return Redis.from_url(settings.redis_url, socket_connect_timeout=3, socket_timeout=15, decode_responses=True)


def id_key(settings, identifier):
    return settings.redis_prefix + "id:" + identifier


def event_key(settings, document):
    return settings.redis_prefix + "event:" + business_key("alertes", document)


def is_ready(settings):
    try:
        with connect(settings) as client:
            return bool(client.ping())
    except (RedisError, ValueError):
        return False


def existing(settings, documents):
    keys = []
    for doc in documents:
        keys.extend([id_key(settings, doc["id"]), event_key(settings, doc)])
    if not keys:
        return []
    with connect(settings) as client:
        try:
            return [json.loads(value) for value in client.mget(keys) if value is not None]
        except ValueError:
            raise AppError(409, "alerte_stockee_invalide", "Une alerte correspondante contient un JSON invalide ; aucun écrasement effectué.") from None


def write(settings, dataset, documents):
    if not documents:
        return 0, 0
    keys, arguments = [], []
    for doc in documents:
        keys.extend([id_key(settings, doc["id"]), event_key(settings, doc)])
        expiration = int(datetime.fromisoformat(doc["expire_le"].replace("Z", "+00:00")).timestamp() * 1000)
        arguments.extend([canonical_json(doc), expiration])
    with connect(settings) as client:
        result = client.eval(IMPORT_LUA, len(keys), *keys, *arguments)
        if result[0] == 0:
            raise AppError(409, "conflit_identifiant", "Conflit d'alerte : aucun élément du lot Redis n'a été écrit.")
        return result[1], result[2]


def iter_documents(settings):
    with connect(settings) as client:
        for key in client.scan_iter(match=settings.redis_prefix + "id:*", count=500):
            value = client.get(key)
            if value is not None:
                try:
                    document = json.loads(value)
                except ValueError:
                    document = {"_json_invalide": True}
                yield key, document, client.pttl(key)


def page(settings, offset, limit):
    # Redis SCAN n'a pas d'ordre de pagination stable ; cette consultation est indicative.
    result = []
    for index, (_, doc, _) in enumerate(iter_documents(settings)):
        if index >= offset:
            result.append(doc)
        if len(result) >= limit:
            break
    return result
