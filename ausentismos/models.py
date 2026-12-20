# -*- coding: utf-8 -*-
from __future__ import unicode_literals
from django.db.models.signals import post_save, post_delete
from django.db.models import Q
from django.dispatch import receiver

from django.db import models

from ausentismos.managers import AusentismosActivos
from laboralsalud.utilidades import *
from entidades.models import ent_empleado, ent_medico_prof, ent_empresa


class aus_patologia(models.Model):
    id = models.AutoField(primary_key=True, db_index=True)
    codigo = models.CharField(max_length=200, blank=True, null=True)
    patologia = models.CharField(max_length=200)
    baja = models.BooleanField(default=False)

    class Meta:
        db_table = "aus_patologia"
        ordering = [
            "patologia",
        ]

    def __unicode__(self):
        return "%s" % (self.patologia.upper())

    def get_patologia(self):
        entidad = "%s" % self.patologia.upper()
        return entidad.upper()


class aus_diagnostico(models.Model):
    id = models.AutoField(primary_key=True, db_index=True)
    codigo = models.CharField(max_length=200, blank=True, null=True)
    diagnostico = models.CharField(max_length=200)
    baja = models.BooleanField(default=False)

    class Meta:
        db_table = "aus_diagnostico"
        ordering = [
            "diagnostico",
        ]

    def __unicode__(self):
        return "%s" % (self.diagnostico.upper())

        def get_diagnostico(self):
            entidad = "%s" % self.diagnostico.upper()
            return entidad.upper()


# Tabla de la Base de Configuracion


class ausentismo(models.Model):
    empleado = models.ForeignKey(
        "entidades.ent_empleado",
        verbose_name="Empleado",
        db_column="empleado",
        blank=True,
        null=True,
        related_name="aus_empleado",
        on_delete=models.PROTECT,
    )
    tipo_ausentismo = models.IntegerField("Ausentismo", choices=TIPO_AUSENCIA, blank=True, null=True)
    tipo_control = models.CharField("Tipo Control", choices=TIPO_CONTROL, max_length=1, blank=True, null=True)
    aus_control = models.CharField("¿Asistió a Control?", max_length=1, default="S")
    aus_fcontrol = models.DateField("Fecha Próx.Control", blank=True, null=True)
    aus_certificado = models.CharField("¿Presenta Certificado?", max_length=1, default="N")
    # aus_fcertif = models.DateField("Fecha Certificado", blank=True, null=True)
    # aus_fentrega_certif = models.DateField("Fecha Entrega Certif.", blank=True, null=True)

    aus_fcrondesde = models.DateField("Cronológica Desde", blank=True, null=True)
    aus_fcronhasta = models.DateField("Cronológica Hasta", blank=True, null=True)
    aus_diascaidos = models.IntegerField("Días Caídos", blank=True, null=True)
    aus_diasjustif = models.IntegerField("Días Justificados", blank=True, null=True)
    aus_freintegro = models.DateField("F.Reintegro", blank=True, null=True)
    aus_falta = models.DateField("Fecha Alta", blank=True, null=True)
    aus_tipo_alta = models.IntegerField("Tipo Alta", choices=TIPO_ALTA, blank=True, null=True)
    aus_corta_certificado = models.CharField(max_length=1, default="N")
    # aus_frevision = models.DateField(u'Fecha Próx.Control',blank=True, null=True)
    aus_medico = models.ForeignKey(
        "entidades.ent_medico_prof",
        verbose_name="Médico Tratante/ART",
        db_column="aus_medico",
        blank=True,
        null=True,
        related_name="aus_medico",
        on_delete=models.SET_NULL,
    )
    aus_grupop = models.ForeignKey(
        aus_patologia,
        verbose_name="Grupo Patológico",
        db_column="aus_grupop",
        blank=True,
        null=True,
        related_name="aus_grupop",
        on_delete=models.SET_NULL,
    )
    aus_diagn = models.ForeignKey(
        aus_diagnostico,
        verbose_name="Diagnóstico",
        db_column="aus_diagn",
        blank=True,
        null=True,
        related_name="aus_diagn",
        on_delete=models.SET_NULL,
    )

    art_tipo_accidente = models.IntegerField("Tipo Accidente/Enfermedad", choices=TIPO_ACCIDENTE, blank=True, null=True)
    art_ndenuncia = models.CharField("Nº Denuncia", max_length=50, blank=True, null=True)
    art_faccidente = models.DateField("Fecha Accidente", blank=True, null=True)
    art_fdenuncia = models.DateField("Fecha Denuncia", blank=True, null=True)

    observaciones = models.TextField("Observaciones", blank=True, null=True)
    descr_altaparc = models.TextField("Descr.Alta Parcial", blank=True, null=True)
    detalle_acc_art = models.TextField("Detalle Acc.ART", blank=True, null=True)
    estudios_partic = models.TextField("Estudios Particulares", blank=True, null=True)
    estudios_art = models.TextField("Estudios ART", blank=True, null=True)
    recalificac_art = models.TextField("Recalificación ART", blank=True, null=True)

    plan_accion = models.TextField("Observaciones", blank=True, null=True)
    resumen_patologias = models.TextField(u"Resúmen Patologías", blank=True, null=True)
    tareas_diferentes = models.CharField("¿Tareas Diferentes?", max_length=1, default="N")
    preocupacional = models.TextField("Preocupacional", blank=True, null=True)

    empresa = models.ForeignKey(
        ent_empresa,
        verbose_name="Empresa",
        db_column="empresa",
        blank=True,
        null=True,
        related_name="aus_empresa",
        on_delete=models.SET_NULL,
    )


    baja = models.BooleanField(default=False)
    fecha_creacion = models.DateField(auto_now_add=True)
    fecha_modif = models.DateField(auto_now=True)
    usuario_carga = models.ForeignKey(
        "usuarios.UsuUsuario",
        db_column="usuario_carga",
        blank=True,
        null=True,
        related_name="aus_usuario_carga",
        on_delete=models.SET_NULL,
    )
    # Auditoría médica: se marca desde el listado (queryset.update, sin save())
    # y se limpia ante cualquier modificación del ausentismo/control.
    auditado = models.BooleanField("Auditado", default=False)
    fecha_auditado = models.DateTimeField("F.Auditado", blank=True, null=True)
    auditado_por = models.CharField("Auditado por", max_length=100, blank=True, null=True)

    objects = models.Manager()
    ausentismos_activos = AusentismosActivos()
    class Meta:
        db_table = "ausentismo"
        ordering = ["-aus_fcrondesde", "-aus_fcronhasta", "empresa"]
        # Los listados y los informes filtran siempre por estas columnas.
        # Sin estos indices MariaDB recorre la tabla completa en cada request.
        index_together = [
            ("empresa", "baja", "aus_fcronhasta"),
            ("baja", "aus_fcronhasta"),
            ("aus_fcrondesde", "aus_fcronhasta"),
            ("aus_fcontrol",),
        ]

    def __unicode__(self):
        return "%s - %s (%s)" % (self.pk, self.empleado, self.get_fechas)

    def save(self, *args, **kwargs):
        # Toda actualización del ausentismo invalida la auditoría previa.
        self.auditado = False
        self.fecha_auditado = None
        self.auditado_por = None
        super(ausentismo, self).save(*args, **kwargs)

    @property
    def get_dias_caidos(self):
        dias = 0
        if self.aus_diascaidos:
            dias = self.aus_diascaidos
        return dias

    @property
    def get_fechas(self):
        desde = None
        hasta = None
        if self.aus_fcrondesde:
            desde = self.aus_fcrondesde.strftime("%d/%m/%Y")
        if self.aus_fcronhasta:
            hasta = self.aus_fcronhasta.strftime("%d/%m/%Y")
        return "%s hasta %s" % (desde, hasta)

    @property
    def get_fcrondesde(self):
        return self.aus_fcrondesde

    @property
    def get_fcronhasta(self):
        return self.aus_fcronhasta

    @property
    def get_proxcontrol(self):
        return self.aus_fcontrol

    @property
    def get_falta(self):
        return self.aus_falta

    @property
    def get_tipo_alta(self):
        return self.get_aus_tipo_alta_display()

    @property
    def get_ultimo_control(self):
        return ausentismo_controles.objects.filter(ausentismo=self).order_by("-fecha").first()


class ausentismo_controles(models.Model):
    id = models.AutoField(primary_key=True, db_index=True)
    ausentismo = models.ForeignKey(
        "ausentismo",
        db_column="ausentismo",
        related_name="control_ausentismo",
        blank=True,
        null=True,
        on_delete=models.CASCADE,
    )
    fecha = models.DateField(blank=True, null=True)
    tipo_control = models.CharField("Tipo Control", choices=TIPO_CONTROL, max_length=1, blank=True, null=True)
    # Field name made lowercase.
    detalle = models.TextField(max_length=1000, blank=True, null=True)
    fecha_creacion = models.DateField(auto_now_add=True)
    fecha_modif = models.DateField(auto_now=True)
    usuario_carga = models.ForeignKey(
        "usuarios.UsuUsuario",
        db_column="usuario_carga",
        blank=True,
        null=True,
        related_name="control_usuario_carga",
        on_delete=models.SET_NULL,
    )

    class Meta:
        db_table = "ausentismo_controles"
        ordering = ["fecha", "id"]

    def __unicode__(self):
        return "%s - %s" % (self.fecha, self.detalle)


class ausentismo_controles_patologias(models.Model):
    id = models.AutoField(primary_key=True, db_index=True)
    ausentismo = models.ForeignKey(
        "ausentismo",
        db_column="ausentismo",
        related_name="control_ausentismo_pat",
        blank=True,
        null=True,
        on_delete=models.CASCADE,
    )
    fecha = models.DateField(blank=True, null=True)
    # Field name made lowercase.
    detalle = models.TextField(max_length=1000, blank=True, null=True)
    fecha_creacion = models.DateField(auto_now_add=True)
    fecha_modif = models.DateField(auto_now=True)
    usuario_carga = models.ForeignKey(
        "usuarios.UsuUsuario",
        db_column="usuario_carga",
        blank=True,
        null=True,
        related_name="control_pat_usuario_carga",
        on_delete=models.SET_NULL,
    )

    class Meta:
        db_table = "ausentismo_controles_patologias"
        ordering = ["fecha", "id"]

    def __unicode__(self):
        return "%s - %s" % (self.fecha, self.detalle)


def ausentismos_del_dia(request, fecha):
    controles = ausentismo_controles.objects.filter(fecha=fecha).values_list("ausentismo__id", flat=True)
    ausentismos = ausentismo.objects.filter(baja=False, empresa__pk__in=empresas_habilitadas(request)).filter(
        Q(fecha_creacion=fecha) | (Q(id__in=controles))
    )
    return ausentismos


@receiver(post_save, sender=ausentismo_controles, dispatch_uid="desauditar_por_control_guardado")
@receiver(post_delete, sender=ausentismo_controles, dispatch_uid="desauditar_por_control_eliminado")
def desauditar_ausentismo_por_control(sender, instance, **kwargs):
    # Alta/modificación/baja de un control: el ausentismo vuelve a "no auditado".
    if instance.ausentismo_id:
        ausentismo.objects.filter(pk=instance.ausentismo_id, auditado=True).update(
            auditado=False, fecha_auditado=None, auditado_por=None
        )


@receiver(post_save, sender=ausentismo, dispatch_uid="eliminar_controles_vacios")
def eliminar_controles_vacios(sender, instance, created, **kwargs):
    if instance:
        controles = ausentismo_controles.objects.filter(ausentismo=instance).filter(
            Q(fecha__isnull=True, detalle__isnull=True) | Q(fecha__isnull=True, detalle="")
        )
        controles.delete()
        # if (not instance.fecha)and(not instance.detalle):
        # 	instance.delete()