# -*- coding: utf-8 -*-
from __future__ import unicode_literals

import datetime

from django.contrib.auth.models import User
from django.core.urlresolvers import reverse
from django.test import RequestFactory, TestCase

from ausentismos.forms import AusentismoForm
from ausentismos.models import ausentismo
from entidades.models import ent_empleado, ent_empresa
from usuarios.models import UsuPermiso, UsuUsuario, UserProfile


class AusentismoFormTipoProxControlTests(TestCase):
    def setUp(self):
        self.empresa = ent_empresa.objects.create(
            razon_social="Empresa Test", baja=False
        )
        self.empleado = ent_empleado.objects.create(
            apellido_y_nombre="EMPLEADO TEST",
            nro_doc="12345678",
            legajo="1",
            empresa=self.empresa,
            baja=False,
        )
        permiso = UsuPermiso.objects.create(
            permiso="Ausentismos ABM", permiso_name="aus_abm"
        )
        self.usuario = UsuUsuario.objects.create(
            nombre="Usuario Test",
            usuario="usuariotest",
            password="x",
            tipoUsr=0,
            email="test@example.com",
            baja=False,
        )
        self.usuario.permisos.add(permiso)
        self.user = User.objects.create_user(
            username="usuariotest", password="password"
        )
        UserProfile.objects.create(user=self.user, id_usuario=self.usuario)

        self.request = RequestFactory().get("/ausentismos/nuevo/")
        self.request.user = self.user

    def _form_data(self, **kwargs):
        data = {
            "empleado": self.empleado.pk,
            "tipo_ausentismo": "8",
            "aus_fcrondesde": "01/12/2026",
            "aus_fcronhasta": "05/12/2026",
            "aus_tipo_alta": "0",
            "tipo_form": "ALTA",
        }
        data.update(kwargs)
        return data

    def _form(self, **kwargs):
        return AusentismoForm(
            data=self._form_data(**kwargs), request=self.request, tipo_form="ALTA"
        )

    def test_formulario_valido_con_fecha_y_tipo(self):
        form = self._form(
            aus_fcontrol="10/12/2026", aus_tipo_proxcontrol="C"
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["aus_fcontrol"], datetime.date(2026, 12, 10))
        self.assertEqual(form.cleaned_data["aus_tipo_proxcontrol"], "C")

    def test_formulario_invalido_con_fecha_y_sin_tipo(self):
        form = self._form(aus_fcontrol="10/12/2026", aus_tipo_proxcontrol="")
        self.assertFalse(form.is_valid())
        self.assertIn("aus_tipo_proxcontrol", form.errors)
        self.assertIn(
            "Debe seleccionar el Tipo Próx.Control cuando carga una Fecha Próx.Control.",
            form.errors["aus_tipo_proxcontrol"],
        )

    def test_formulario_invalido_con_tipo_y_sin_fecha(self):
        form = self._form(aus_fcontrol="", aus_tipo_proxcontrol="C")
        self.assertFalse(form.is_valid())
        self.assertIn("aus_fcontrol", form.errors)
        self.assertIn(
            "Debe cargar Fecha Próx.Control cuando selecciona un Tipo Próx.Control.",
            form.errors["aus_fcontrol"],
        )

    def test_formulario_valido_con_ambos_vacios(self):
        form = self._form(aus_fcontrol="", aus_tipo_proxcontrol="")
        self.assertTrue(form.is_valid(), form.errors)


class AusentismoTipoProxControlPersistenciaTests(TestCase):
    def setUp(self):
        self.empresa = ent_empresa.objects.create(
            razon_social="Empresa Test", baja=False
        )
        self.empleado = ent_empleado.objects.create(
            apellido_y_nombre="EMPLEADO TEST",
            nro_doc="12345678",
            legajo="1",
            empresa=self.empresa,
            baja=False,
        )
        permiso = UsuPermiso.objects.create(
            permiso="Ausentismos ABM", permiso_name="aus_abm"
        )
        self.usuario = UsuUsuario.objects.create(
            nombre="Usuario Test",
            usuario="usuariotest",
            password="x",
            tipoUsr=0,
            email="test@example.com",
            baja=False,
        )
        self.usuario.permisos.add(permiso)
        self.user = User.objects.create_user(
            username="usuariotest", password="password"
        )
        UserProfile.objects.create(user=self.user, id_usuario=self.usuario)
        self.client.force_login(self.user)

        self.formset_data = {
            "formDetalle-TOTAL_FORMS": "0",
            "formDetalle-INITIAL_FORMS": "0",
            "formDetalle-MIN_NUM_FORMS": "100",
            "formDetalle-MAX_NUM_FORMS": "1000",
        }

    def _data(self, **kwargs):
        data = {
            "empleado": self.empleado.pk,
            "tipo_ausentismo": "8",
            "aus_fcrondesde": "01/12/2026",
            "aus_fcronhasta": "05/12/2026",
            "aus_falta": "",
            "aus_freintegro": "",
            "aus_tipo_alta": "0",
            "tipo_form": "ALTA",
        }
        data.update(self.formset_data)
        data.update(kwargs)
        return data

    def test_alta_persiste_tipo_proximo_control(self):
        response = self.client.post(
            reverse("ausentismo_nuevo"),
            self._data(
                aus_fcontrol="10/12/2026",
                aus_tipo_proxcontrol="C",
            ),
        )
        self.assertEqual(response.status_code, 302)
        aus = ausentismo.objects.get(empleado=self.empleado)
        self.assertEqual(aus.aus_tipo_proxcontrol, "C")
        self.assertEqual(aus.aus_fcontrol, datetime.date(2026, 12, 10))

    def test_edicion_persiste_tipo_proximo_control_sin_modificar_tipo_control(self):
        aus = ausentismo.objects.create(
            empleado=self.empleado,
            empresa=self.empresa,
            tipo_ausentismo=8,
            tipo_control="S",
            aus_fcrondesde=datetime.date(2026, 12, 1),
            aus_fcronhasta=datetime.date(2026, 12, 5),
            aus_fcontrol=datetime.date(2026, 12, 10),
            aus_tipo_proxcontrol="C",
        )
        response = self.client.post(
            reverse("ausentismo_editar", kwargs={"id": aus.pk}),
            self._data(
                tipo_form="EDICION",
                tipo_control="S",
                aus_fcontrol="20/12/2026",
                aus_tipo_proxcontrol="D",
            ),
        )
        self.assertEqual(response.status_code, 302)
        aus = ausentismo.objects.get(pk=aus.pk)
        self.assertEqual(aus.aus_tipo_proxcontrol, "D")
        self.assertEqual(aus.aus_fcontrol, datetime.date(2026, 12, 20))
        self.assertEqual(aus.tipo_control, "S")
