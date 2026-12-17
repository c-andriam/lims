# -*- coding: utf-8 -*-
"""Un cycle explicite de planification QA sur une base dediee."""
from senaite.trimeta.samplefields import notification_policy as policy
from senaite.trimeta.samplefields import notification_queue as queue
from senaite.trimeta.samplefields.notification_worker import transact, run_once, now
from senaite.trimeta.samplefields.inventory import require, Refused


def tick(db, config, utc_now, rows, authorized_categories, port):
    """Enregistre les nouveaux candidats et lance au plus un essai par candidat.

    Les lignes doivent provenir d'une collecte autorisee au jour local
    et a l'horizon de la politique. Aucune collecte ni horloge implicite.
    Les entrees deja reservees, terminales ou en echec ne sont pas
    relancees ici. Un ancien queued reste eligible si toujours present.
    """
    config = policy.validate(config)
    candidates = policy.plan(config, utc_now, rows, authorized_categories)
    if not candidates:
        return dict(planned=0, created=0, results=())
    require(type(port) is int and 1024 <= port <= 65535,
            "Port de recette invalide.")

    def reserve_candidates(store):
        created = 0
        eligible = []
        for candidate in candidates:
            key = candidate["id"]
            before = store["items"].get(key)
            row = queue.enqueue(store, candidate, candidate["day"],
                                candidate["route"], store["revision"],
                                "qa_scheduler", now())
            require(row["id"] == key, "Identifiant de plan incoherent.")
            if before is None:
                created += 1
            if row["state"] == "queued":
                eligible.append(key)
        return dict(created=created, eligible=tuple(eligible))

    batch = transact(db, reserve_candidates)
    results = []
    for key in batch["eligible"]:
        try:
            result = run_once(db, key, port, config["max_attempts"])
        except Refused:
            # Another worker may have claimed it. Never retry network I/O.
            results.append((key, "refused"))
        else:
            results.append((key, result["state"]))
    return dict(planned=len(candidates), created=batch["created"],
                results=tuple(results))
