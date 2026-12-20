# -*- coding: utf-8 -*-
from __future__ import unicode_literals

from decouple import config

# Se lee una sola vez por proceso: el deploy cambia este valor al publicar.
STATIC_VERSION_VALUE = config("STATIC_VERSION", default="1")


def static_version(request):
    """
    Version de los estaticos para el cache-buster de CSS/JS.

    Antes se usaba {% now "Ymd" %}, lo que forzaba descargar todos los assets
    una vez por dia. Con esta variable el deploy cambia el valor cuando hace
    falta (env STATIC_VERSION) y el resto de los dias se sirve desde cache.
    """
    return {"STATIC_VERSION": STATIC_VERSION_VALUE}
