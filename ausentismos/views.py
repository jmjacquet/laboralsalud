# -*- coding: utf8 -*-
from __future__ import unicode_literals

import csv
import datetime
import io
import logging
import threading

from __builtin__ import unicode
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail, EmailMessage
from django.core.mail.backends.smtp import EmailBackend
from django.db import close_old_connections, connections, transaction
from django.db.models import Q, Sum, Count, FloatField, Func
from django.forms.models import (
    inlineformset_factory,
    BaseInlineFormSet,
    formset_factory,
)
from django.http import FileResponse, JsonResponse
from django.shortcuts import *
from django.shortcuts import render
from django.template import RequestContext, Context
from django.template.loader import get_template
from django.utils.decorators import method_decorator
from django.utils.decorators import method_decorator
from django.utils.functional import curry
from django.utils.html import escape
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from django.views.generic import (
    TemplateView,
    ListView,
    CreateView,
    UpdateView,
    FormView,
    DetailView,
)
from easy_pdf.rendering import render_to_pdf_response, render_to_pdf

from entidades.models import ent_empleado, ent_empresa
from general.models import configuracion
from general.views import VariablesMixin
from general.views import (
    getVariablesMixin,
    empresas_del_agrupamiento,
    recargar_empresas_agrupamiento,
)
from laboralsalud.utilidades import TIPO_AUSENCIA_
from modal.views import AjaxCreateView, AjaxUpdateView
from usuarios.utilidades import tiene_permiso
from .forms import (
    AusentismoForm,
    PatologiaForm,
    DiagnosticoForm,
    ConsultaAusentismos,
    ControlesDetalleForm,
    PatologiaDetalleForm,
    SeguimControlForm,
)
from .forms import (
    ImportarAusentismosForm,
    InformeAusenciasForm,
    ImprimirInformeAusenciasForm,
)
from .models import *

logger = logging.getLogger(__name__)

############ AUSENTISMOS ############################


def get_ausentismos_filtrados(request, busq=None):
    """
    Aplica los filtros del formulario de busqueda del listado.

    La vista HTML y el endpoint JSON usan esta misma funcion para que el
    paginado server-side respete exactamente los mismos filtros.
    """
    empresas = empresas_habilitadas(request)
    form = ConsultaAusentismos(busq or None, empresas=empresas)

    if form.is_valid():
        fcontrol = form.cleaned_data["fcontrol"]
        fdesde = form.cleaned_data["fdesde"]
        fhasta = form.cleaned_data["fhasta"]
        empresa = form.cleaned_data["empresa"]
        art = form.cleaned_data["art"]
        empleado = form.cleaned_data["empleado"]
        aus_grupop = form.cleaned_data["aus_grupop"]
        aus_diagn = form.cleaned_data["aus_diagn"]
        tipo_ausentismo = form.cleaned_data["tipo_ausentismo"]
        estado = form.cleaned_data["estado"]
        agrupamiento = form.cleaned_data["agrupamiento"]

        if agrupamiento and not empresa:
            empresas_list = empresas_del_agrupamiento(request, agrupamiento.id)
            q_empresas = ent_empresa.objects.filter(
                Q(id__in=empresas_list) | Q(casa_central__id__in=empresas_list)
            )
            empresas_list = list(q_empresas.values_list("id", flat=True))
        elif empresa:
            if empresa.casa_central:
                empresas_list = [empresa.pk]
            else:
                empresas_list = [
                    e.id
                    for e in ent_empresa.objects.filter(
                        Q(id=empresa.id) | Q(casa_central=empresa)
                    )
                ]
        else:
            empresas_list = empresas_del_agrupamiento(request, 0)

        ausentismos = ausentismo.objects.filter(empresa_id__in=empresas_list)

        if int(estado) == 1:
            ausentismos = ausentismos.filter(aus_fcronhasta__gte=hoy())
        elif int(estado) == 2:
            ausentismos = ausentismos.filter(aus_fcronhasta__lt=hoy())
        elif int(estado) == 0:
            fdesde = fdesde or ultimo_anio()
            fhasta = fhasta or fin_de_los_tiempos()
            ausentismos = ausentismos.filter(
                Q(aus_fcrondesde__range=[fdesde, fhasta])
                | Q(aus_fcronhasta__range=[fdesde, fhasta])
                | Q(aus_fcrondesde__lt=fdesde, aus_fcronhasta__gt=fhasta)
            )

        if empleado:
            ausentismos = ausentismos.filter(
                Q(empleado__apellido_y_nombre__icontains=empleado)
                | Q(empleado__nro_doc__icontains=empleado)
            )
        if fcontrol:
            ausentismos = ausentismos.filter(aus_fcontrol=fcontrol)
        if int(tipo_ausentismo) > 0:
            if int(tipo_ausentismo) == 11:
                ausentismos = ausentismos.filter(
                    aus_diascaidos__lte=30, tipo_ausentismo=1
                )
            elif int(tipo_ausentismo) == 12:
                ausentismos = ausentismos.filter(
                    aus_diascaidos__gt=30, tipo_ausentismo=1
                )
            else:
                ausentismos = ausentismos.filter(tipo_ausentismo=int(tipo_ausentismo))
        if aus_grupop:
            ausentismos = ausentismos.filter(aus_grupop__patologia__icontains=aus_grupop)
        if aus_diagn:
            ausentismos = ausentismos.filter(aus_diagn__diagnostico__icontains=aus_diagn)
        if art:
            ausentismos = ausentismos.filter(empleado__art=art)

        auditado = int(form.cleaned_data.get("auditado") or 0)
        if auditado == 1:
            ausentismos = ausentismos.filter(auditado=True)
        elif auditado == 2:
            ausentismos = ausentismos.filter(auditado=False)
    else:
        ausentismos = ausentismo.ausentismos_activos.filter(
            empresa_id__in=empresas, aus_fcronhasta__gte=hoy()
        )

    queryset = ausentismos.select_related(
        "empleado", "empresa", "aus_grupop", "aus_diagn", "usuario_carga"
    )
    return queryset, form


class AusentismoView(VariablesMixin, ListView):
    model = ausentismo
    template_name = "ausentismos/ausentismo_listado.html"
    context_object_name = "ausentismos"

    @method_decorator(login_required)
    def dispatch(self, *args, **kwargs):
        if not tiene_permiso(self.request, "aus_pantalla"):
            return redirect(reverse("principal"))
        return super(AusentismoView, self).dispatch(*args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super(AusentismoView, self).get_context_data(**kwargs)
        busq = None
        if self.request.POST:
            busq = self.request.POST
        elif "ausentismos" in self.request.session:
            busq = self.request.session["ausentismos"]

        ausentismos, form = get_ausentismos_filtrados(self.request, busq)
        if form.is_valid():
            self.request.session["ausentismos"] = self.request.POST or busq
        context["form"] = form
        # El queryset se mantiene en el contexto por compatibilidad con otros
        # consumidores; el template ya no lo renderiza (DataTables lo pide por AJAX).
        context["ausentismos"] = ausentismos
        return context

    def post(self, *args, **kwargs):
        return self.get(*args, **kwargs)


def _fmt_fecha(value):
    return value.strftime("%d/%m/%Y") if value else ""


def _truncar(value, largo=60):
    value = "" if value is None else "%s" % value
    return value if len(value) <= largo else value[: largo - 3] + "..."


def _valor(value):
    return "" if value is None else escape(value)


def _dato_protegido(value, info_sensible):
    if value in (None, "", "None"):
        return ""
    if info_sensible:
        return escape(value)
    return "<b>(NO DISPONIBLE)</b>"


def fila_ausentismo_data(a, puede_abm, info_sensible):
    """
    Serializa una fila para DataTables server-side con el mismo HTML que
    antes generaba el template. El tildado viaja por id, no por posicion.
    """
    pk = a.pk
    empleado = a.empleado
    empl_pk = empleado.pk if empleado else 0
    observaciones = _valor(a.observaciones)
    c0 = (
        '<div class="btn-group">'
        '<button type="button" title="%s" class="btn btn-xs color_barra" '
        'data-toggle="dropdown" aria-haspopup="true" aria-expanded="false">'
        '<i class="icon-settings"> </i> <span class="caret"></span></button>'
        '<ul class="dropdown-menu">'
        '<li><a href="%s" class="modal-detail" data-modal-head="DETALLE AUSENTISMO">'
        '<i class="icon-screen-desktop"></i> Detalle</a></li>'
    ) % (escape(pk), escape(reverse("ausentismo_detalles", args=[pk])))
    if puede_abm:
        c0 += (
            '<li><a href="%s" title="Editar"><i class="icon-note"></i> Editar</a></li>'
            '<li><a href="#" onClick="alerta= alertify.dialog(\'confirm\').set('
            '{\'labels\':{ok:\'Aceptar\', cancel:\'Cancelar\'},'
            '\'message\': \'¿DESEA ELIMINAR EL REGISTRO ACTUAL?\',transition:\'fade\','
            '\'onok\': function(){ window.location.href = \'%s\'; },'
            '\'oncancel\': function(){ return true;} }); alerta.setting(\'modal\', true); '
            'alerta.setHeader(\'ELIMINAR AUSENTISMO\'); alerta.show(); return true;" >'
            '<i class="icon-trash"></i>Eliminar</a></li>'
            '<li><a href="%s" class="modal-create" title="Cargar Control" '
            'data-modal-callback="reload" data-modal-head="CARGA NUEVO CONTROL" '
            'data-modal-target="#object-%s"><i class="icon-note"></i> Cargar Control</a></li>'
            '<li class="divider"></li>'
        ) % (
            escape(reverse("ausentismo_editar", args=[pk])),
            escape(reverse("ausentismo_eliminar", args=[pk])),
            escape(reverse("ausencias_cargar_control", args=[pk])),
            escape(pk),
        )
    c0 += (
        '<li><a href="%s" class="modal-detail" data-modal-head="HISTORIA CLINICA">'
        '<i class="icon-screen-desktop"></i> Historia Clínica</a></li>'
        '</ul></div>'
    ) % escape(reverse("ausentismo_historial", args=[empl_pk]))
    c1 = (
        '<input type="checkbox" class="tildado" id="chk_%s" value="%s" '
        'aria-label="chk_%s">'
    ) % (escape(pk), escape(pk), escape(pk))
    if a.observaciones:
        c1 += '<i title="%s" class="icon-speech icono_seguimiento"></i>' % observaciones
    c2 = (
        '<span data-order="1"><i class="fa fa-check text-success" '
        'title="Auditado"></i></span>'
    ) if a.auditado else '<span data-order="0"></span>'
    c7 = (
        '<a href="%s" class="modal-detail" data-modal-head="DETALLE EMPLEADO %s" '
        'data-modal-callback="reload"><strong>%s</strong></a>'
    ) % (
        escape(reverse("empleado_detalles", args=[empl_pk])),
        _valor(empleado.legajo if empleado else ""),
        escape(_truncar(empleado.apellido_y_nombre if empleado else "")),
    )
    titulo_modif = escape(
        "Usuario Creación: %s | Última Modificación: %s" % (
            a.usuario_carga or "",
            _fmt_fecha(a.fecha_modif),
        )
    )
    c19 = _fmt_fecha(a.fecha_auditado)
    return {
        "DT_RowId": "fila_%s" % pk,
        "DT_RowClass": "danger" if a.baja else "",
        "c0": c0,
        "c1": c1,
        "c2": c2,
        "c3": _fmt_fecha(a.aus_fcrondesde),
        "c4": _fmt_fecha(a.aus_fcronhasta),
        "c5": _valor(a.get_dias_caidos),
        "c6": _valor(empleado.nro_doc if empleado else ""),
        "c7": c7,
        "c8": _fmt_fecha(a.aus_fcontrol),
        "c9": escape(_truncar(a.empresa)),
        "c10": _valor(a.get_tipo_ausentismo_display()),
        "c11": _dato_protegido(_truncar(a.aus_grupop), info_sensible),
        "c12": _dato_protegido(_truncar(a.aus_diagn), info_sensible),
        "c13": '<span title="%s">%s</span>' % (titulo_modif, _fmt_fecha(a.fecha_modif)),
        "c14": _fmt_fecha(a.aus_freintegro),
        "c15": '<span title="%s">%s</span>' % (titulo_modif, _fmt_fecha(a.fecha_creacion)),
        "c16": _valor(a.get_art_tipo_accidente_display()),
        "c17": _valor((a.aus_corta_certificado or "").upper()),
        "c18": _valor(empleado.legajo if empleado else ""),
        "c19": '<span data-order="%s">%s</span>' % (
            escape(a.fecha_auditado.strftime("%Y%m%d%H%M") if a.fecha_auditado else ""),
            c19,
        ),
        "c20": _valor(a.auditado_por),
    }


# Campos permitidos para el orden server-side. Se usa un whitelist para no
# exponer columnas arbitrarias del modelo al usuario.
SORT_FIELDS = {
    "fcrondesde": "aus_fcrondesde",
    "fcronhasta": "aus_fcronhasta",
    "dias": "aus_diascaidos",
    "documento": "empleado__nro_doc",
    "empleado": "empleado__apellido_y_nombre",
    "fcontrol": "aus_fcontrol",
    "empresa": "empresa__razon_social",
    "tipo": "tipo_ausentismo",
    "grupop": "aus_grupop__patologia",
    "diagn": "aus_diagn__diagnostico",
    "modif": "fecha_modif",
    "reintele": "aus_freintegro",
    "creacion": "fecha_creacion",
    "accidente": "art_tipo_accidente",
    "legajo": "empleado__legajo",
    "auditado": "fecha_auditado",
}


def get_ausentismos_datatables_qs(request, return_base=False):
    """Queryset base del listado mas los filtros propios de DataTables."""
    busq = request.session.get("ausentismos") if "ausentismos" in request.session else None
    queryset, form = get_ausentismos_filtrados(request, busq)
    base_qs = queryset

    search = request.GET.get("search[value]", "").strip()
    if search:
        queryset = queryset.filter(
            Q(empleado__apellido_y_nombre__icontains=search)
            | Q(empleado__nro_doc__icontains=search)
            | Q(empresa__razon_social__icontains=search)
            | Q(aus_diagn__diagnostico__icontains=search)
            | Q(aus_grupop__patologia__icontains=search)
        )
    # Los selects del footer filtran por el texto exacto de la celda.
    filtros = (
        ("f_empresa", "empresa__razon_social"),
        ("f_tipo", "tipo_ausentismo"),
        ("f_grupop", "aus_grupop__patologia"),
        ("f_diagn", "aus_diagn__diagnostico"),
    )
    for param, field in filtros:
        valor = request.GET.get(param, "").strip()
        if valor:
            if param == "f_tipo":
                queryset = queryset.filter(**{field: valor})
            else:
                queryset = queryset.filter(**{"%s__icontains" % field: valor})

    campo = SORT_FIELDS.get(request.GET.get("sort_field", ""))
    if campo:
        direccion = request.GET.get("sort_dir", "asc")
        queryset = queryset.order_by(campo if direccion == "asc" else "-%s" % campo, "pk")
    if return_base:
        return queryset, base_qs
    return queryset


def opciones_filtros_listado(base_qs):
    """Valores de los selects del footer, calculados en SQL sobre el filtro actual."""
    tipos = dict(TIPO_AUSENCIA_)
    tipo_valores = sorted(
        set(
            valor
            for valor in base_qs.values_list("tipo_ausentismo", flat=True).distinct()
            if valor is not None
        )
    )
    return {
        "empresa": sorted(
            set(valor for valor in base_qs.values_list(
                "empresa__razon_social", flat=True).distinct() if valor)
        ),
        "tipo": [
            [valor, "%s" % tipos.get(valor, valor)]
            for valor in tipo_valores if valor is not None
        ],
        "grupop": sorted(
            set(_truncar(valor) for valor in base_qs.values_list(
                "aus_grupop__patologia", flat=True).distinct() if valor)
        ),
        "diagn": sorted(
            set(_truncar(valor) for valor in base_qs.values_list(
                "aus_diagn__diagnostico", flat=True).distinct() if valor)
        ),
    }


@login_required
def ausentismos_listado_datos(request):
    """Endpoint JSON paginado usado por el DataTable del listado."""
    if not tiene_permiso(request, "aus_pantalla"):
        return JsonResponse({"data": [], "recordsTotal": 0, "recordsFiltered": 0})

    queryset, base_qs = get_ausentismos_datatables_qs(request, return_base=True)
    records_total = base_qs.count()
    records_filtered = queryset.count()

    start = max(0, int(request.GET.get("start", 0) or 0))
    length = int(request.GET.get("length", 20) or 20)
    # length = -1 significa "Todos" (sin techo de filas).
    page = queryset[start:] if length < 0 else queryset[start:start + length]

    contexto = getVariablesMixin(request)
    permisos = contexto.get("permisos_grupo", [])
    info_sensible = contexto.get("info_sensible", False)
    puede_audit = "aus_auditado" in permisos
    puede_abm = "aus_abm" in permisos
    filas = []
    for ausencia in page:
        fila = fila_ausentismo_data(ausencia, puede_abm, info_sensible)
        if not puede_audit:
            for key in ("c2", "c19", "c20"):
                fila.pop(key, None)
        filas.append(fila)

    return JsonResponse({
        "draw": int(request.GET.get("draw", 0) or 0),
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": filas,
        "opciones": opciones_filtros_listado(base_qs),
    })


@login_required
def ausentismos_listado_ids(request):
    """Ids de todos los ausentismos del filtro actual, para 'Seleccionar todas'."""
    if not tiene_permiso(request, "aus_pantalla"):
        return JsonResponse({"ids": []})
    queryset = get_ausentismos_datatables_qs(request)
    return JsonResponse({"ids": list(queryset.values_list("id", flat=True))})


class ControlesDetalleFormSet(BaseInlineFormSet):
    pass


ControlDetalleFormSet = inlineformset_factory(
    ausentismo,
    ausentismo_controles,
    form=ControlesDetalleForm,
    formset=ControlesDetalleFormSet,
    can_delete=True,
    extra=1,
    min_num=0,
    validate_min=False,
)


class PatologiasDetalleFormSet(BaseInlineFormSet):
    pass


PatologiaDetalleFormSet = inlineformset_factory(
    ausentismo,
    ausentismo_controles_patologias,
    form=PatologiaDetalleForm,
    formset=PatologiasDetalleFormSet,
    can_delete=True,
    extra=0,
    min_num=100,
)


class AusentismoCreateView(VariablesMixin, CreateView):
    form_class = AusentismoForm
    template_name = "ausentismos/ausentismo_form.html"
    model = ausentismo

    @method_decorator(login_required)
    def dispatch(self, *args, **kwargs):
        if not tiene_permiso(self.request, "aus_abm"):
            return redirect(reverse("principal"))
        return super(AusentismoCreateView, self).dispatch(*args, **kwargs)

    def get(self, request, *args, **kwargs):
        self.object = None
        form_class = self.get_form_class()
        form = self.get_form(form_class)
        controles_detalle = ControlDetalleFormSet(prefix="formDetalle")
        controles_patologias = PatologiaDetalleFormSet(prefix="formDetalle2")
        return self.render_to_response(
            self.get_context_data(form=form, controles_detalle=controles_detalle)
        )

    def post(self, request, *args, **kwargs):
        self.object = None
        form_class = self.get_form_class()
        form = self.get_form(form_class)
        controles_detalle = ControlDetalleFormSet(
            self.request.POST, instance=self.object, prefix="formDetalle"
        )
        # controles_patologias = PatologiaDetalleFormSet(self.request.POST, instance=self.object, prefix="formDetalle2")
        if form.is_valid() and controles_detalle.is_valid():
            return self.form_valid(form, controles_detalle)
        else:
            return self.form_invalid(form, controles_detalle)

    def form_valid(self, form, controles_detalle):
        self.object = form.save(commit=False)
        self.object.usuario_carga = usuario_actual(self.request)
        self.object.empresa = self.object.empleado.empresa
        guardar_ultimo_tipo_ausentismo_y_fcontrol(self.object, controles_detalle)
        self.object.save()
        controles_detalle.instance = self.object
        controles_detalle.ausentismo = self.object.id
        controles_detalle.usuario_carga = usuario_actual(self.request)
        controles_detalle.save()
        # controles_patologias.instance = self.object
        # controles_patologias.ausentismo = self.object.id
        # controles_patologias.usuario_carga = usuario_actual(self.request)
        # controles_patologias.save()
        messages.success(self.request, "Los datos se guardaron con éxito!")
        return HttpResponseRedirect(reverse("ausentismo_listado"))

    def form_invalid(self, form, controles_detalle):
        return self.render_to_response(
            self.get_context_data(form=form, controles_detalle=controles_detalle)
        )

    def get_form_kwargs(self):
        kwargs = super(AusentismoCreateView, self).get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def get_initial(self):
        initial = super(AusentismoCreateView, self).get_initial()
        initial["request"] = self.request
        initial["tipo_form"] = "ALTA"
        return initial

    def get_success_url(self):
        messages.success(self.request, "Los datos se guardaron con éxito!")
        return reverse("ausentismo_listado")


def guardar_ultimo_tipo_ausentismo_y_fcontrol(ausentismo, controles):
    lista_controles_fecha = [
        x for x in controles.cleaned_data if x["fecha"] is not None
    ]
    if len(lista_controles_fecha) > 0:
        ultimo_control = sorted(
            lista_controles_fecha, key=lambda x: x["fecha"], reverse=True
        )[0]
        if ultimo_control:
            ausentismo.tipo_control = ultimo_control.get("tipo_control", 0)


class AusentismoEditView(VariablesMixin, UpdateView):
    form_class = AusentismoForm
    model = ausentismo
    pk_url_kwarg = "id"
    template_name = "ausentismos/ausentismo_form.html"

    @method_decorator(login_required)
    def dispatch(self, *args, **kwargs):
        if not tiene_permiso(self.request, "aus_abm"):
            return redirect(reverse("principal"))
        return super(AusentismoEditView, self).dispatch(*args, **kwargs)

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()
        form_class = self.get_form_class()
        form = self.get_form(form_class)
        form.fields["empleado"].widget.attrs["disabled"] = True
        controles_detalle = ControlDetalleFormSet(
            instance=self.object, prefix="formDetalle"
        )
        # controles_patologias = PatologiaDetalleFormSet(instance=self.object, prefix="formDetalle2")
        return self.render_to_response(
            self.get_context_data(form=form, controles_detalle=controles_detalle)
        )

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        form_class = self.get_form_class()
        form = self.get_form(form_class)
        controles_detalle = ControlDetalleFormSet(
            self.request.POST, instance=self.object, prefix="formDetalle"
        )
        controles_patologias = PatologiaDetalleFormSet(
            self.request.POST, instance=self.object, prefix="formDetalle2"
        )
        if form.is_valid() and controles_detalle.is_valid():
            return self.form_valid(form, controles_detalle)
        else:
            return self.form_invalid(form, controles_detalle)

    def form_valid(self, form, controles_detalle):
        guardar_ultimo_tipo_ausentismo_y_fcontrol(self.object, controles_detalle)
        if not self.object.empresa:
            self.object.empresa = self.object.empleado.empresa
        self.object.save()
        usr_actual = usuario_actual(self.request)
        controles_detalle.instance = self.object
        controles_detalle.ausentismo = self.object.id
        controles_detalle.usuario_carga = usr_actual
        controles_detalle.save()
        # controles_patologias.instance = self.object
        # controles_patologias.ausentismo = self.object.id
        # controles_patologias.usuario_carga = usr_actual
        # controles_patologias.save()
        messages.success(self.request, "Los datos se guardaron con éxito!")
        return HttpResponseRedirect(reverse("ausentismo_listado"))

    def form_invalid(self, form, controles_detalle):
        self.object = self.get_object()
        form_class = self.get_form_class()
        form = self.get_form(form_class)
        form.fields["empleado"].widget.attrs["disabled"] = True
        messages.error(self.request, "Verifique la carga de datos!")
        return self.render_to_response(
            self.get_context_data(form=form, controles_detalle=controles_detalle)
        )

    def get_form_kwargs(self):
        kwargs = super(AusentismoEditView, self).get_form_kwargs()
        kwargs["request"] = self.request
        kwargs["tipo_form"] = "EDICION"
        kwargs["ausentismo"] = self.get_object()
        return kwargs

    def get_initial(self):
        initial = super(AusentismoEditView, self).get_initial()
        return initial

    def get_success_url(self):
        messages.success(self.request, "Los datos se guardaron con éxito!")
        return reverse("ausentismo_listado")


class AusentismoVerView(VariablesMixin, DetailView):
    model = ausentismo
    pk_url_kwarg = "id"
    context_object_name = "a"
    template_name = "ausentismos/ausentismo_detalle.html"

    @method_decorator(login_required)
    def dispatch(self, *args, **kwargs):
        return super(AusentismoVerView, self).dispatch(*args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super(AusentismoVerView, self).get_context_data(**kwargs)
        a = self.get_object()
        context["controles"] = ausentismo_controles.objects.filter(
            ausentismo=a
        ).exclude(
            Q(fecha__isnull=True, detalle__isnull=True)
            | Q(fecha__isnull=True, detalle="")
        )
        context["controles_pat"] = ausentismo_controles_patologias.objects.filter(
            ausentismo=a
        ).exclude(
            Q(fecha__isnull=True, detalle__isnull=True)
            | Q(fecha__isnull=True, detalle="")
        )
        return context


class AusentismoHistorialView(VariablesMixin, DetailView):
    model = ent_empleado
    pk_url_kwarg = "id"
    context_object_name = "empleado"
    template_name = "ausentismos/historia_clinica.html"

    @method_decorator(login_required)
    def dispatch(self, *args, **kwargs):
        return super(AusentismoHistorialView, self).dispatch(*args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super(AusentismoHistorialView, self).get_context_data(**kwargs)
        e = self.get_object()
        context["historial"] = ausentismo.objects.filter(empleado=e)
        return context


class SeguimControlCreateView(VariablesMixin, AjaxCreateView):
    form_class = SeguimControlForm
    template_name = "modal/ausentismos/form_control.html"
    pk_url_kwarg = "id"
    model = ausentismo_controles

    @method_decorator(login_required)
    @method_decorator(csrf_protect)
    def dispatch(self, *args, **kwargs):
        if not tiene_permiso(self.request, "aus_abm"):
            return redirect(reverse("ausentismo_listado"))
        return super(SeguimControlCreateView, self).dispatch(*args, **kwargs)

    def form_valid(self, form):
        self.object = form.save(commit=False)
        aus = self.get_object()
        self.object.ausentismo = aus
        self.object.usuario_carga = usuario_actual(self.request)
        self.object.save()
        messages.success(self.request, "Los datos se guardaron con éxito!")
        return super(SeguimControlCreateView, self).form_valid(form)

    def get_object(self):
        return get_object_or_404(ausentismo, pk=self.kwargs.get("id", None))

    def get_form_kwargs(self):
        kwargs = super(SeguimControlCreateView, self).get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def get_initial(self):
        initial = super(SeguimControlCreateView, self).get_initial()
        # initial['codigo'] = 'ART'+'{0:0{width}}'.format((ultimoNroId(aus_patologia)+1),width=4)
        initial["request"] = self.request
        return initial

    def form_invalid(self, form):
        return super(SeguimControlCreateView, self).form_invalid(form)


@login_required
def ausentismo_eliminar(request, id):
    if not tiene_permiso(request, "aus_abm"):
        return redirect(reverse("principal"))
    aus = ausentismo.objects.get(
        pk=id, empresa__pk__in=empresas_habilitadas(request)
    ).delete()
    messages.success(request, "¡Los datos se eliminaron con éxito!")
    return HttpResponseRedirect(reverse("ausentismo_listado"))


@login_required
@require_POST
def ausentismo_marcar_auditado(request):
    if not tiene_permiso(request, "aus_auditado"):
        return JsonResponse({"ok": False, "message": "Sin permisos."}, status=403)
    ids = [int(i) for i in request.POST.getlist("id") if i.isdigit()]
    seleccion = ausentismo.objects.filter(
        id__in=ids, empresa__pk__in=empresas_habilitadas(request)
    )
    # Se parten antes de actualizar: si no, el segundo update pisa al primero.
    ids_pendientes = list(
        seleccion.filter(auditado=False).values_list("id", flat=True)
    )
    ids_auditados = list(
        seleccion.filter(auditado=True).values_list("id", flat=True)
    )
    marcados = ausentismo.objects.filter(id__in=ids_pendientes).update(
        auditado=True,
        fecha_auditado=timezone.now(),
        auditado_por=usuario_actual(request).usuario,
    )
    desmarcados = ausentismo.objects.filter(id__in=ids_auditados).update(
        auditado=False, fecha_auditado=None, auditado_por=None
    )
    return JsonResponse({"ok": True, "marcados": marcados, "desmarcados": desmarcados})


def ausentismo_eliminar_masivo(request):
    if not tiene_permiso(request, "aus_abm"):
        return redirect(reverse("principal"))
    listado = request.GET.getlist("id")
    ausentismos = ausentismo.objects.filter(
        id__in=listado, empresa__pk__in=empresas_habilitadas(request)
    ).delete()
    messages.success(request, "¡Los datos se eliminaron con éxito!")
    return HttpResponse(json.dumps(len(listado)), content_type="application/json")


############ PATOLOGIAS ############################


class PatologiaView(VariablesMixin, ListView):
    model = aus_patologia
    template_name = "ausentismos/patologia_listado.html"
    context_object_name = "patologias"

    @method_decorator(login_required)
    def dispatch(self, *args, **kwargs):
        if not tiene_permiso(self.request, "pat_pantalla"):
            return redirect(reverse("principal"))
        return super(PatologiaView, self).dispatch(*args, **kwargs)


class PatologiaCreateView(VariablesMixin, AjaxCreateView):
    form_class = PatologiaForm
    template_name = "modal/entidades/form_patologia.html"

    @method_decorator(login_required)
    @method_decorator(csrf_protect)
    def dispatch(self, *args, **kwargs):
        if not tiene_permiso(self.request, "pat_pantalla"):
            return redirect(reverse("principal"))
        return super(PatologiaCreateView, self).dispatch(*args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, "Los datos se guardaron con éxito!")
        return super(PatologiaCreateView, self).form_valid(form)

    def get_form_kwargs(self):
        kwargs = super(PatologiaCreateView, self).get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def get_initial(self):
        initial = super(PatologiaCreateView, self).get_initial()
        # initial['codigo'] = 'ART'+'{0:0{width}}'.format((ultimoNroId(aus_patologia)+1),width=4)
        initial["request"] = self.request
        return initial

    def form_invalid(self, form):
        return super(PatologiaCreateView, self).form_invalid(form)


class PatologiaEditView(VariablesMixin, AjaxUpdateView):
    form_class = PatologiaForm
    model = aus_patologia
    pk_url_kwarg = "id"
    template_name = "modal/entidades/form_patologia.html"

    @method_decorator(login_required)
    @method_decorator(csrf_protect)
    def dispatch(self, *args, **kwargs):
        if not tiene_permiso(self.request, "pat_pantalla"):
            return redirect(reverse("principal"))
        return super(PatologiaEditView, self).dispatch(*args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, "Los datos se guardaron con éxito!")
        return super(PatologiaEditView, self).form_valid(form)

    def form_invalid(self, form):
        return super(PatologiaEditView, self).form_invalid(form)

    def get_form_kwargs(self):
        kwargs = super(PatologiaEditView, self).get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def get_initial(self):
        initial = super(PatologiaEditView, self).get_initial()
        return initial


@login_required
def patologia_baja_alta(request, id):
    patologia = aus_patologia.objects.get(pk=id)
    patologia.baja = not patologia.baja
    patologia.save()
    messages.success(request, "¡Los datos se guardaron con éxito!")
    return HttpResponseRedirect(reverse("patologia_listado"))


############ DIAGNOSTICOS ############################


class DiagnosticoView(VariablesMixin, ListView):
    model = aus_diagnostico
    template_name = "ausentismos/diagnostico_listado.html"
    context_object_name = "diagnosticos"

    @method_decorator(login_required)
    def dispatch(self, *args, **kwargs):
        if not tiene_permiso(self.request, "diag_pantalla"):
            return redirect(reverse("principal"))
        return super(DiagnosticoView, self).dispatch(*args, **kwargs)


class DiagnosticoCreateView(VariablesMixin, AjaxCreateView):
    form_class = DiagnosticoForm
    template_name = "modal/entidades/form_diagnostico.html"

    @method_decorator(login_required)
    @method_decorator(csrf_protect)
    def dispatch(self, *args, **kwargs):
        if not tiene_permiso(self.request, "diag_pantalla"):
            return redirect(reverse("principal"))
        return super(DiagnosticoCreateView, self).dispatch(*args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, "Los datos se guardaron con éxito!")
        return super(DiagnosticoCreateView, self).form_valid(form)

    def get_form_kwargs(self):
        kwargs = super(DiagnosticoCreateView, self).get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def get_initial(self):
        initial = super(DiagnosticoCreateView, self).get_initial()
        # initial['codigo'] = 'ART'+'{0:0{width}}'.format((ultimoNroId(aus_patologia)+1),width=4)
        initial["request"] = self.request
        return initial

    def form_invalid(self, form):
        return super(DiagnosticoCreateView, self).form_invalid(form)


class DiagnosticoEditView(VariablesMixin, AjaxUpdateView):
    form_class = DiagnosticoForm
    model = aus_diagnostico
    pk_url_kwarg = "id"
    template_name = "modal/entidades/form_diagnostico.html"

    @method_decorator(login_required)
    @method_decorator(csrf_protect)
    def dispatch(self, *args, **kwargs):
        if not tiene_permiso(self.request, "diag_pantalla"):
            return redirect(reverse("principal"))
        return super(DiagnosticoEditView, self).dispatch(*args, **kwargs)

    def form_valid(self, form):
        messages.success(self.request, "Los datos se guardaron con éxito!")
        return super(DiagnosticoEditView, self).form_valid(form)

    def form_invalid(self, form):
        return super(DiagnosticoEditView, self).form_invalid(form)

    def get_form_kwargs(self):
        kwargs = super(DiagnosticoEditView, self).get_form_kwargs()
        kwargs["request"] = self.request
        return kwargs

    def get_initial(self):
        initial = super(DiagnosticoEditView, self).get_initial()
        return initial


@login_required
def diagnostico_baja_alta(request, id):
    diagnostico = aus_diagnostico.objects.get(pk=id)
    diagnostico.baja = not diagnostico.baja
    diagnostico.save()
    messages.success(request, "¡Los datos se guardaron con éxito!")
    return HttpResponseRedirect(reverse("diagnostico_listado"))


def unicode_csv_reader(unicode_csv_data, dialect=csv.excel, **kwargs):
    # csv.py doesn't do Unicode; encode temporarily as UTF-8:
    csv_reader = csv.reader(utf_8_encoder(unicode_csv_data), dialect=dialect, **kwargs)
    for row in csv_reader:
        # decode UTF-8 back to Unicode, cell by cell:
        yield [unicode(cell, "utf-8") for cell in row]


def utf_8_encoder(unicode_csv_data):
    for line in unicode_csv_data:
        yield line.encode("utf-8")


@login_required
def ausencias_importar(request):
    context = {}
    context = getVariablesMixin(request)
    if request.method == "POST":
        form = ImportarAusentismosForm(request.POST, request.FILES, request=request)
        if form.is_valid():
            csv_file = form.cleaned_data["archivo"]
            empresa = form.cleaned_data["empresa"]

            if not csv_file.name.endswith(".csv"):
                messages.error(request, "¡El archivo debe tener extensión .CSV!")
                return HttpResponseRedirect(reverse("importar_empleados"))

            if csv_file.multiple_chunks():
                messages.error(
                    request,
                    "El archivo es demasiado grande (%.2f MB)."
                    % (csv_file.size / (1000 * 1000),),
                )
                return HttpResponseRedirect(reverse("importar_empleados"))

            decoded_file = (
                csv_file.read().decode("latin1").replace(",", "").replace("'", "")
            )
            # decoded_file=decoded_file.decode("latin1")
            io_string = io.StringIO(decoded_file)
            reader = unicode_csv_reader(io_string)

            # DNI;TIPO_AUSENCIA;aus_control;aus_fcontrol;aus_certificado;aus_fcertif;aus_fentrega_certif;aus_fcrondesde;aus_fcronhasta;aus_diascaidos;
            # aus_diasjustif;aus_freintegro;aus_falta;TIPO_ALTA;aus_medico;aus_grupop;aus_diagn;TIPO_ACCIDENTE;art_ndenuncia;art_faccidente;
            # art_fdenuncia;observaciones;descr_altaparc;detalle_acc_art;estudios_partic;estudios_art;recalificac_art
            cant = 0
            try:
                next(reader)  # Omito el Encabezado

                for index, line in enumerate(reader):

                    campos = line[0].split(";")

                    dni = campos[0].strip()

                    if dni == "":
                        continue  # Salta al siguiente

                    try:
                        empl = ent_empleado.objects.get(nro_doc=dni)
                    except:
                        messages.error(request, "Empleado no existente! (%s)" % dni)
                        continue

                    tipoa = campos[1].strip()
                    if tipoa == "":
                        tipoa = None
                    else:
                        ta = dict(TIPO_AUSENCIA)
                        tipoa = [
                            k for k, v in ta.items() if v.upper() == tipoa.upper()
                        ][0]

                    if campos[2].strip().upper() == "SI":
                        aus_control = "S"
                    else:
                        aus_control = "N"

                    if campos[3].strip() == "":
                        aus_fcontrol = None
                    else:
                        aus_fcontrol = datetime.datetime.strptime(
                            campos[3], "%d/%m/%Y"
                        ).date()

                    # if campos[5] == "":
                    #     aus_fcertif = None
                    # else:
                    #     aus_fcertif = datetime.datetime.strptime(campos[5], "%d/%m/%Y").date()
                    if campos[6] == "":
                        aus_fentrega_certif = None
                    else:
                        aus_fentrega_certif = datetime.datetime.strptime(
                            campos[6], "%d/%m/%Y"
                        ).date()

                    if campos[7] == "":
                        aus_fcrondesde = None
                    else:
                        aus_fcrondesde = datetime.datetime.strptime(
                            campos[7], "%d/%m/%Y"
                        ).date()
                    if campos[8] == "":
                        aus_fcronhasta = None
                    else:
                        aus_fcronhasta = datetime.datetime.strptime(
                            campos[8], "%d/%m/%Y"
                        ).date()

                    if campos[9] == "":
                        aus_diascaidos = None
                    else:
                        aus_diascaidos = campos[9].strip()

                    if campos[10] == "":
                        aus_diasjustif = None
                    else:
                        aus_diasjustif = campos[10].strip()

                    if campos[11] == "":
                        aus_freintegro = None
                    else:
                        aus_freintegro = datetime.datetime.strptime(
                            campos[11], "%d/%m/%Y"
                        ).date()

                    if campos[12] == "":
                        aus_falta = None
                    else:
                        aus_falta = datetime.datetime.strptime(
                            campos[12], "%d/%m/%Y"
                        ).date()

                    austa = campos[13].strip()
                    if austa == "":
                        aus_tipo_alta = None
                    else:
                        aus_tipo_alta = dict(TIPO_ALTA)
                        aus_tipo_alta = [
                            k
                            for k, v in aus_tipo_alta.items()
                            if v.upper() == austa.upper()
                        ][0]

                    aus_medico = campos[14].strip().upper()

                    if aus_medico == "":
                        aus_medico = None
                    else:
                        aus_medico = ent_medico_prof.objects.get_or_create(
                            apellido_y_nombre=aus_medico
                        )[0]

                    aus_grupop = campos[15].strip().upper()
                    if aus_grupop == "":
                        aus_grupop = None
                    else:
                        aus_grupop = aus_patologia.objects.get_or_create(
                            patologia=aus_grupop
                        )[0]

                    aus_diagn = campos[16].strip().upper()
                    if aus_diagn == "":
                        aus_diagn = None
                    else:
                        aus_diagn = aus_diagnostico.objects.get_or_create(
                            diagnostico=aus_diagn
                        )[0]

                    tacc = campos[17].strip()
                    if tacc == "":
                        art_tipo_accidente = None
                    else:
                        art_tipo_accidente = dict(TIPO_ACCIDENTE)
                        art_tipo_accidente = [
                            k
                            for k, v in art_tipo_accidente.items()
                            if v.upper() == tacc.upper()
                        ][0]

                    if campos[18] == "":
                        art_ndenuncia = None
                    else:
                        art_ndenuncia = campos[20].strip()

                    if campos[19] == "":
                        art_faccidente = None
                    else:
                        art_faccidente = datetime.datetime.strptime(
                            campos[19], "%d/%m/%Y"
                        ).date()

                    if campos[20] == "":
                        art_fdenuncia = None
                    else:
                        art_fdenuncia = datetime.datetime.strptime(
                            campos[20], "%d/%m/%Y"
                        ).date()

                    observaciones = campos[21].strip()
                    descr_altaparc = campos[22].strip()
                    detalle_acc_art = campos[23].strip()
                    estudios_partic = campos[24].strip()
                    estudios_art = campos[25].strip()
                    recalificac_art = campos[26].strip()

                    try:
                        obj, created = ausentismo.objects.update_or_create(
                            empleado=empl,
                            tipo_ausentismo=tipoa,
                            aus_fcrondesde=aus_fcrondesde,
                            aus_fcronhasta=aus_fcronhasta,
                            defaults={
                                "aus_control": aus_control,
                                "aus_fcontrol": aus_fcontrol,
                                "aus_fentrega_certif": aus_fentrega_certif,
                                "aus_diascaidos": aus_diascaidos,
                                "aus_diasjustif": aus_diasjustif,
                                "aus_freintegro": aus_freintegro,
                                "aus_falta": aus_falta,
                                "aus_tipo_alta": aus_tipo_alta,
                                "aus_medico": aus_medico,
                                "aus_grupop": aus_grupop,
                                "aus_diagn": aus_diagn,
                                "art_tipo_accidente": art_tipo_accidente,
                                "art_ndenuncia": art_ndenuncia,
                                "art_faccidente": art_faccidente,
                                "art_fdenuncia": art_fdenuncia,
                                "observaciones": observaciones,
                                "descr_altaparc": descr_altaparc,
                                "detalle_acc_art": detalle_acc_art,
                                "estudios_partic": estudios_partic,
                                "estudios_art": estudios_art,
                                "recalificac_art": recalificac_art,
                            },
                        )
                        if created:
                            cant += 1
                    except Exception as e:
                        error = "Línea:%s -> %s " % (index, e)
                        messages.error(request, error)

                messages.success(
                    request,
                    "Se importó el archivo con éxito!<br>(%s ausentismos creados)"
                    % cant,
                )
            except Exception as e:
                print(e)
                messages.error(request, "Línea:%s -> %s" % (index, e))
    else:
        form = ImportarAusentismosForm(None, None, request=request)
    context["form"] = form
    return render(request, "ausentismos/importar_ausentismos.html", context)


# ************* EMAIL **************


def _enviar_informe_en_thread(request, ausencias, fecha, asunto, destinatarios, observaciones):
    """El PDF y el SMTP corren fuera del request HTTP."""
    try:
        close_old_connections()
        mandarEmail(request, ausencias, fecha, asunto, destinatarios, observaciones)
        logger.info("Informe enviado a %s", destinatarios)
    except Exception as e:
        logger.error(
            "Error enviando informe en background: %s" % str(e), exc_info=True
        )
    finally:
        connections.close_all()


def enviar_informe_async(request, ausencias, fecha, asunto, destinatarios, observaciones):
    thread = threading.Thread(
        target=_enviar_informe_en_thread,
        args=(request, ausencias, fecha, asunto, destinatarios, observaciones),
    )
    thread.daemon = True
    thread.start()
    return thread


@login_required
def mandarEmail(request, ausencias, fecha, asunto, destinatarios, observaciones):
    mail_destino = [str(d).strip() for d in destinatarios.split(",")]

    try:
        config = configuracion.objects.all().first()
    except configuracion.DoesNotExist:
        raise ValueError

    datos = config.get_datos_mail()
    mensaje_inicial = datos["mensaje_inicial"]
    mail_cuerpo = datos["mail_cuerpo"]
    mail_servidor = datos["mail_servidor"]
    mail_puerto = int(datos["mail_puerto"])
    mail_usuario = datos["mail_usuario"]
    mail_password = str(datos["mail_password"])
    mail_origen = datos["mail_origen"]
    observaciones_finales = observaciones

    context = getVariablesMixin(request)
    context["ausencias"] = ausencias
    context["observaciones_finales"] = observaciones_finales
    context["cant"] = len(ausencias)
    context["config"] = config
    context["fecha"] = fecha
    template = "ausentismos/informe_ausentismos.html"
    post_pdf = render_to_pdf(template, context)

    fecha = fecha
    nombre = "Informe_%s" % fecha

    html_content = get_template("general/email.html").render(
        {"mensaje_inicial": mensaje_inicial, "mail_cuerpo": mail_cuerpo}
    )

    backend = EmailBackend(
        host=mail_servidor,
        port=mail_puerto,
        username=mail_usuario,
        password=mail_password,
        fail_silently=False,
    )
    email = EmailMessage(
        subject="%s" % (asunto),
        body=html_content,
        from_email=mail_origen,
        to=mail_destino,
        connection=backend,
    )
    email.attach("%s.pdf" % nombre, post_pdf, "application/pdf")
    email.content_subtype = "html"
    email.send()
    return True


@login_required
def imprimir_ausentismo(request, id):
    template = "ausentismos/ausentismo_impresion.html"
    try:
        ausencia = ausentismo.objects.get(pk=id)
        controles = ausentismo_controles.objects.filter(ausentismo=ausencia).exclude(
            Q(fecha__isnull=True, detalle__isnull=True)
            | Q(fecha__isnull=True, detalle="")
        )
        controles_pat = ausentismo_controles_patologias.objects.filter(
            ausentismo=ausencia
        ).exclude(
            Q(fecha__isnull=True, detalle__isnull=True)
            | Q(fecha__isnull=True, detalle="")
        )
    except Exception as e:
        ausencia = None
        controles_pat = None
        controles = None
        messages.error(request, e)

    context = {}
    context = getVariablesMixin(request)
    try:
        config = configuracion.objects.all().first()
    except Exception as e:
        messages.error(request, e)
    context["a"] = ausencia
    context["controles"] = controles
    context["controles_pat"] = controles_pat
    context["config"] = config
    fecha = hoy()
    context["fecha"] = fecha
    return render_to_pdf_response(request, template, context)


@login_required
def imprimir_historial(request, id):
    template = "ausentismos/historia_clinica_impresion.html"
    empleado = ent_empleado.objects.get(pk=id)
    historial = ausentismo.objects.filter(
        empleado=empleado, empresa__pk__in=empresas_habilitadas(request)
    )
    context = getVariablesMixin(request)
    try:
        config = configuracion.objects.all().first()
    except Exception as e:
        messages.error(request, e)

    context["empleado"] = empleado
    context["historial"] = historial
    context["config"] = config
    fecha = hoy()
    context["fecha"] = fecha
    return render_to_pdf_response(request, template, context)


@login_required
def imprimir_informe(request):
    if request.method == "POST":
        form = ImprimirInformeAusenciasForm(request.POST or None)
        if form.is_valid():
            template = "ausentismos/informe_ausentismos.html"
            fecha = form.cleaned_data["fecha"]
            lista = request.session.get("lista_ausentismos", None)
            observaciones_finales = form.cleaned_data["observaciones"]
            ausencias = (
                ausentismo.objects.filter(
                    id__in=lista, empresa__pk__in=empresas_habilitadas(request)
                )
                .order_by(
                    "fecha_creacion", "aus_fcrondesde", "aus_fcronhasta", "empresa"
                )
                .select_related(
                    "empleado", "empresa", "aus_diagn", "empleado__trab_cargo"
                )
            )
            cant = len(ausencias)

            context = {}
            context = getVariablesMixin(request)
            try:
                config = configuracion.objects.all().first()
            except configuracion.DoesNotExist:
                raise ValueError
            context["ausencias"] = ausencias
            context["observaciones_finales"] = observaciones_finales
            context["cant"] = cant
            context["config"] = config
            context["fecha"] = fecha
            return render_to_pdf_response(request, template, context)
    else:
        lista = request.GET.getlist("id")
        request.session["lista_ausentismos"] = lista
        form = ImprimirInformeAusenciasForm(initial={"lista": lista})
        variables = locals()
        return render(
            request, "ausentismos/imprimir_informe_ausentismos_form.html", variables
        )


def generarInforme(request):
    if request.method == "POST" and request.is_ajax():
        form = InformeAusenciasForm(request.POST or None)
        lista = request.POST.getlist("id")
        if form.is_valid():
            fecha = form.cleaned_data["fecha"]
            asunto = form.cleaned_data["asunto"]
            destinatarios = str(form.cleaned_data["destinatario"])
            observaciones = form.cleaned_data["observaciones"]

            ausencias = (
                ausentismo.objects.filter(
                    id__in=lista, empresa__pk__in=empresas_habilitadas(request)
                )
                .order_by(
                    "fecha_creacion", "aus_fcrondesde", "aus_fcronhasta", "empresa"
                )
                .select_related(
                    "empleado", "empresa", "aus_diagn", "empleado__trab_cargo"
                )
            )
            cant = len(ausencias)
            if cant <= 0:
                response = {
                    "cant": 0,
                    "message": "¡Debe seleccionar al menos un Ausentismo!",
                }
                return HttpResponse(
                    json.dumps(response, default=default),
                    content_type="application/json",
                )
            # El PDF y el envio SMTP se hacen en un thread: la respuesta no
            # espera a que el servidor de correo responda.
            enviar_informe_async(
                request, ausencias, fecha, asunto, destinatarios, observaciones
            )
            response = {
                "cant": cant,
                "message": "¡El informe está siendo enviado! Recibirá el email cuando finalice.",
            }

        else:
            errores = ""
            for err in form.errors:
                errores += "<b>" + err + "</b><br>"
            response = {
                "cant": 0,
                "message": "¡Verifique los siguientes datos: <br>" + errores.strip(),
            }

        return HttpResponse(
            json.dumps(response, default=default), content_type="application/json"
        )
    else:
        lista = request.GET.getlist("id")
        ausencias = ausentismo.objects.filter(
            id__in=lista, empresa__pk__in=empresas_habilitadas(request)
        )
        emails_empresas = cleanup_email_empresas(ausencias)
        form = InformeAusenciasForm(
            None, initial={"ausentismo_id": "", "destinatario": emails_empresas}
        )
        variables = locals()
        return render(request, "ausentismos/informe_ausentismos_form.html", variables)


def cleanup_email_empresas(ausencias):
    emails_list = [
        a.empresa.contacto_email for a in ausencias if a.empresa.contacto_email
    ]
    if len(emails_list) == 0:
        return ""
    emails_str = ",".join(emails_list)
    cleaned_emails = ",".join(set(emails_str.split(",")))
    return cleaned_emails


def generarInformeIndividual(request, id):
    if request.method == "POST":
        form = InformeAusenciasForm(request.POST or None)
        if form.is_valid():
            fecha = form.cleaned_data["fecha"]
            asunto = form.cleaned_data["asunto"]
            destinatarios = form.cleaned_data["destinatario"]
            observaciones = form.cleaned_data["observaciones"]

            ausencias = ausentismo.objects.filter(id=id)
            cant = len(ausencias)
            if cant <= 0:
                response = {
                    "cant": 0,
                    "message": "¡Debe seleccionar al menos un Ausentismo!",
                }
                return HttpResponse(
                    json.dumps(response, default=default),
                    content_type="application/json",
                )
            enviar_informe_async(
                request, ausencias, fecha, asunto, destinatarios, observaciones
            )
            response = {
                "cant": cant,
                "message": "¡El informe está siendo enviado! Recibirá el email cuando finalice.",
            }

        else:
            errores = ""
            for err in form.errors:
                errores += "<b>" + err + "</b><br>"
            response = {
                "cant": 0,
                "message": "¡Verifique los siguientes datos: <br>" + errores.strip(),
            }

        return HttpResponse(
            json.dumps(response, default=default), content_type="application/json"
        )
    else:
        form = InformeAusenciasForm(None, initial={"ausentismo_id": id})
        ausencias = ausentismo.objects.filter(id=id)
        variables = locals()
        return render(request, "ausentismos/informe_ausentismos_form.html", variables)
