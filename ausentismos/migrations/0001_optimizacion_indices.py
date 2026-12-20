# -*- coding: utf-8 -*-
from __future__ import unicode_literals

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = []

    operations = [
        migrations.AlterIndexTogether(
            name="ausentismo",
            index_together={
                ("empresa", "baja", "aus_fcronhasta"),
                ("baja", "aus_fcronhasta"),
                ("aus_fcrondesde", "aus_fcronhasta"),
                ("aus_fcontrol",),
            },
        ),
    ]
