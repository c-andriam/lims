# -*- coding: utf-8 -*-
"""C07: formatage de presentation, sans mutation ni interpretation AM/PM."""
from datetime import date, datetime

LAB_ZONE = "Indian/Antananarivo"


def get_zone(name):
    # Python 3 du harnais autonome : pas de dependance supplementaire.
    # Python 2 de SENAITE : pytz est deja une dependance native.
    try:
        from zoneinfo import ZoneInfo
    except ImportError:
        import pytz
        return pytz.timezone(name)
    return ZoneInfo(name)


def date_format(language, long_format=True, time_only=False):
    english = language.lower().replace("_", "-").split("-")[0] == "en"
    clock = "%I:%M %p" if english else "%H:%M"
    if time_only:
        return clock
    pattern = "%Y-%m-%d" if english else "%d/%m/%Y"
    return pattern + " " + clock if long_format else pattern


def local_wall_time(value):
    """Convertit un instant aware; preserve les dates/heures sans zone.

    Un horodatage naive historique ne permet pas de deduire un decalage.
    Ne jamais le deplacer arbitrairement de trois ou douze heures.
    """
    zone = get_zone(LAB_ZONE)
    if isinstance(value, datetime):
        if value.tzinfo is not None and value.utcoffset() is not None:
            return value.astimezone(zone)
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    # Zope DateTime: ne pas appeler strftime sur l'objet Zope, dont
    # certaines versions passent par le fuseau de l'OS.
    if hasattr(value, "timezoneNaive") and hasattr(value, "timeTime"):
        if value.timezoneNaive():
            year, month, day, hour, minute = value.parts()[:5]
            return datetime(year, month, day, hour, minute)
        return datetime.fromtimestamp(value.timeTime(), zone)
    raise TypeError("Expected a typed date or datetime")


def format_lab_datetime(value, language, long_format=True, time_only=False):
    if value is None or value == "":
        return u""
    dt = local_wall_time(value)
    english = language.lower().replace("_", "-").split("-")[0] == "en"
    if english:
        # AM/PM explicites et stables, independants de LC_TIME.
        clock = u"{:02d}:{:02d} {}".format(
            dt.hour % 12 or 12, dt.minute, "AM" if dt.hour < 12 else "PM")
        day = u"{:04d}-{:02d}-{:02d}".format(dt.year, dt.month, dt.day)
    else:
        clock = u"{:02d}:{:02d}".format(dt.hour, dt.minute)
        day = u"{:02d}/{:02d}/{:04d}".format(dt.day, dt.month, dt.year)
    if time_only:
        return clock
    return day + u" " + clock if long_format else day
