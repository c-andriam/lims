# -*- coding: utf-8 -*-
"""Worker de qualification sur une base ZODB dediee, jamais le site LIMS."""
import datetime
import uuid
import transaction
from ZODB.POSException import ConflictError
from senaite.trimeta.samplefields import notification_queue as queue
from senaite.trimeta.samplefields.notification_transport import attempt
from senaite.trimeta.samplefields.inventory import require

ROOT = "trimeta_qa_notification_queue"


def now():
    return datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def transact(db, operation):
    """Connexion et transaction independantes; ne committe pas la requete Plone."""
    manager = transaction.TransactionManager()
    connection = db.open(transaction_manager=manager)
    try:
        manager.begin()
        store = connection.root().get(ROOT)
        require(store is not None and store.get("mode") == "simulation",
                "Base de simulation dediee requise.")
        value = dict(operation(store))
        manager.commit()
        return value
    except BaseException:
        manager.abort()
        raise
    finally:
        connection.close()


def run_once(db, key, port, max_attempts=3):
    """Une tentative seulement; jamais de reprise automatique du transport."""
    token = uuid.uuid4().hex
    actor = "qa_worker"
    def reserve(store):
        row = store["items"].get(key)
        require(row and row["route"] == "qa_sink", "Route de recette requise.")
        return queue.claim(store, key, store["revision"], token, max_attempts,
                           actor, now())
    row = transact(db, reserve)
    # The reservation is committed and its connection closed before SMTP.
    try:
        result, reason = attempt(row, port)
    except Exception:
        result, reason = "uncertain", "Unexpected transport interruption"

    def record(store):
        return queue.finish(store, key, store["revision"], token,
                            result, reason, actor, now())
    # Retry only the database commit, never the external operation.
    for index in range(3):
        try:
            return transact(db, record)
        except ConflictError:
            if index == 2:
                raise
    # An interruption or exhausted commit retries leaves in_flight.


def mark_stopped_attempt(db, key, token, reason):
    """Appel explicite apres confirmation de l'arret du worker par l'operateur."""
    def record(store):
        return queue.abandon(store, key, store["revision"], token,
                             reason, "qa_recovery", now())
    return transact(db, record)
