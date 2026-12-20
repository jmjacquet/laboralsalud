# -*- coding: utf-8 -*-
from __future__ import unicode_literals

from django.db import connections
from django.db.models import IntegerField, Sum, Value
from django.db.models.expressions import RawSQL
from django.db.models.functions import Coalesce


def _expresion_dias(fdesde, fhasta):
    """
    Dias de cada ausentismo recortados al rango [fdesde, fhasta].

    Reproduce en SQL la logica de dias_ausentes_tot():
        fini = max(aus_fcrondesde, fdesde)
        ffin = min(aus_fcronhasta, fhasta)
        dias = DATEDIFF(ffin, fini) + 1
    """
    if connections["default"].vendor == "mysql":
        return (
            "DATEDIFF(LEAST(aus_fcronhasta, %s), GREATEST(aus_fcrondesde, %s)) + 1",
            [fhasta, fdesde],
        )
    # SQLite (solo para tests): min/max son escalares y DATEDIFF no existe.
    return (
        "CAST(julianday(min(aus_fcronhasta, %s)) - "
        "julianday(max(aus_fcrondesde, %s)) AS INTEGER) + 1",
        [fhasta, fdesde],
    )


def anotar_dias(queryset, fdesde, fhasta):
    sql, params = _expresion_dias(fdesde, fhasta)
    return queryset.annotate(
        dias_ausente=RawSQL(sql, params, output_field=IntegerField())
    )


def sumar_dias(queryset, fdesde, fhasta):
    total = anotar_dias(queryset, fdesde, fhasta).aggregate(
        total=Coalesce(Sum("dias_ausente"), Value(0))
    )["total"]
    return int(total or 0)


def sumar_dias_por(queryset, fdesde, fhasta, *campos):
    """Agrupa la suma de dias por los campos indicados (uno por fila)."""
    return (
        anotar_dias(queryset, fdesde, fhasta)
        .values(*campos)
        .annotate(dias=Coalesce(Sum("dias_ausente"), Value(0)))
    )
