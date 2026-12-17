# -*- coding: utf-8 -*-
"""Transport de recette uniquement; aucun hote ni destinataire de production."""
from __future__ import unicode_literals
import re
import smtplib
import socket

from senaite.trimeta.samplefields.compat import string_types
from senaite.trimeta.samplefields.inventory import require

SENDER = "qa-sender@example.invalid"
RECIPIENT = "qa-recipient@example.invalid"


def attempt(row, port):
    """Essai SMTP local avec un message synthetique, sans donnees metier.

    Appeler uniquement apres reservation durable. Le retour ne modifie
    pas la file. Toute erreur pendant DATA est traitee conservatoirement.
    """
    require(row["route"] == "qa_sink" and row["state"] == "in_flight",
            "Transport reserve a la recette.")
    require(isinstance(row["id"], string_types) and
            re.match(r"^[a-f0-9]{64}\Z", row["id"]), "Reference invalide.")
    require(isinstance(row["token"], string_types) and
            re.match(r"^[a-f0-9]{32}\Z", row["token"]), "Jeton invalide.")
    require(type(port) is int and 1024 <= port <= 65535, "Port de recette invalide.")
    message = ("From: %s\r\nTo: %s\r\nSubject: Synthetic notification qualification\r\n"
               "Message-ID: <%s.%s@example.invalid>\r\n"
               "Content-Type: text/plain; charset=us-ascii\r\n\r\n"
               "Synthetic fixture only.\r\n") % (SENDER, RECIPIENT, row["id"], row["token"])
    smtp = None
    phase = "before_data"
    try:
        smtp = smtplib.SMTP(timeout=3)
        code, unused = smtp.connect("127.0.0.1", port)
        if code != 220:
            return "failed_before_send", "SMTP greeting refused"
        smtp.ehlo_or_helo_if_needed()
        code, unused = smtp.mail(SENDER)
        if code != 250:
            return "failed_before_send", "SMTP MAIL refused"
        code, unused = smtp.rcpt(RECIPIENT)
        if code not in (250, 251):
            return "failed_before_send", "SMTP RCPT refused"
        phase = "data"
        code, unused = smtp.data(message.encode("ascii"))
        if code != 250:
            return "uncertain", "SMTP DATA not confirmed"
        return "simulated_success", ""
    except (smtplib.SMTPException, socket.error, IOError):
        if phase == "before_data":
            return "failed_before_send", "SMTP interrupted before DATA"
        return "uncertain", "SMTP DATA outcome unknown"
    finally:
        if smtp is not None:
            # A close failure cannot undo a confirmed DATA response.
            try:
                smtp.close()
            except (smtplib.SMTPException, socket.error, IOError):
                pass
