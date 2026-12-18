# -*- coding: utf-8 -*-
"""C09: donnees officielles du laboratoire, sans valeur inventee."""
from senaite.trimeta.samplefields.compat import to_text
try:
    from urllib.parse import urlsplit
except ImportError:
    from urlparse import urlsplit


def clean(value):
    return to_text(value).strip()


def joined(values, separator=u" • "):
    return separator.join(value for value in (clean(v) for v in values)
                          if value)


def address_lines(address):
    address = address or {}
    return [part for part in (
        clean(address.get("address")),
        joined((address.get("zip"), address.get("city")), u" "),
        joined((address.get("district"), address.get("state")), u", "),
        clean(address.get("country")),
    ) if part]


def compact_address_lines(address):
    """Adresse physique sur deux lignes, sans supprimer de composante."""
    address = address or {}
    street = clean(address.get("address"))
    locality = joined((joined((address.get("zip"), address.get("city")), u" "),
                       address.get("district"), address.get("state"),
                       address.get("country")), u", ")
    return [part for part in (street, locality) if part]


def website_href(value):
    """Only explicitly configured HTTP(S) links; other text stays plain."""
    value = clean(value)
    try:
        parts = urlsplit(value)
        if (parts.scheme.lower() in ("http", "https") and parts.hostname
                and not parts.username and not parts.password
                and not any(ch.isspace() or ord(ch) < 32 for ch in value)):
            return value
    except (ValueError, TypeError):
        pass
    return u""


def laboratory_number(lab, name):
    """Prefer the native public value. Never infer a personal mobile number."""
    if name not in ("Phone", "Fax"):
        raise ValueError("Unsupported laboratory coordinate")
    getter = getattr(lab, "get" + name, None)
    primary = clean(getter()) if callable(getter) else u""
    if primary:
        return primary
    # A fallback must correspond to a real, readable field on Laboratory.
    field = lab.getField("Business" + name)
    if field is None or not field.checkPermission("view", lab):
        return u""
    return clean(field.get(lab))


def laboratory_identity(name=None, postal=None, physical=None, phone=None,
                        fax=None, email=None, website=None):
    """Un seul nom officiel, pas de fusion d'adresses distinctes."""
    name = clean(name)
    if name.lower() in (u"laboratory information", u"laboratory",
                        u"informations du laboratoire", u"laboratoire"):
        name = u""
    postal_lines = address_lines(postal)
    physical_lines = address_lines(physical)
    return {
        "name": name,
        "header_address": (compact_address_lines(physical)
                           or compact_address_lines(postal)),
        "footer_address": physical_lines or postal_lines,
        "phone": clean(phone),
        "fax": clean(fax),
        "email": clean(email),
        "website": clean(website),
        "website_href": website_href(website),
    }


def footer_lines(identity, phone_label, fax_label):
    """Coordonnees publiques utiles; identite et adresse dans l'en-tete.

    Le parametre fax_label est conserve pour la compatibilite des appelants.
    """
    contact = joined([
        u"{} : {}".format(phone_label, identity["phone"]) if identity["phone"] else "",
        identity["email"],
    ])
    return [line for line in (contact, identity["website"]) if line]


def reproduction_notice(identity, language):
    """Same official identity as header/footer; never invent a legal name."""
    name = identity["name"]
    if language == "en":
        subject = u"the laboratory ({})".format(name) if name else u"the laboratory"
        return u"This document shall not be reproduced except in full without the written approval of {}.".format(subject)
    subject = u"du laboratoire ({})".format(name) if name else u"du laboratoire"
    return u"Ce document ne peut être reproduit partiellement sans l’autorisation écrite {}.".format(subject)
