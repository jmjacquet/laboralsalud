# Plan de implementación — Tipo Próx.Control

Fecha: 21/12/2026  
Origen: `REQUERIMIENTO SISTEMA - Tipo de próximo control.pdf`

## Objetivo

Agregar el tipo de próximo control en la ficha de ausentismo, junto a la fecha de próximo control, y usarlo en la pestaña **Controles programados** para mostrar, filtrar y ordenar el control que corresponde al día.

## Decisiones confirmadas

- El nuevo desplegable reutiliza exactamente las opciones de `TIPO_CONTROL` (`laboralsalud/utilidades.py`). No se agrega una opción nueva como “Solo consulta”.
- El campo se carga únicamente en la ficha de ausentismo (alta y edición), junto a **Fecha Próx.Control**.
- El modal **Cargar Control** no se modifica: sigue registrando únicamente el control realizado.
- Validación cruzada entre fecha y tipo:
  - Fecha cargada sin tipo: inválido.
  - Tipo cargado sin fecha: inválido.
  - Ambos vacíos: válido.
  - Ambos cargados: válido.
- Los registros históricos con fecha de próximo control quedan sin tipo. Al editarlos y guardarlos se exigirá seleccionar un tipo.
- El campo usa el permiso actual de edición de ausentismos (`aus_abm`). No se crean permisos nuevos.
- La importación CSV no incorpora esta columna.
- La pestaña **Ausentismos/Controles del día** y las demás pantallas que muestran “Tipo de control” siguen mostrando el último control realizado.
- La agenda automática con turnos cada 10 minutos para sede presencial queda fuera de alcance de esta etapa.

## 1. Modelo y esquema

Archivo: `ausentismos/models.py`

Agregar en `ausentismo`:

```python
aus_tipo_proxcontrol = models.CharField(
    "Tipo Próx.Control",
    choices=TIPO_CONTROL,
    max_length=1,
    blank=True,
    null=True,
)
```

No modificar:

- `tipo_control`
- `aus_fcontrol`
- `guardar_ultimo_tipo_ausentismo_y_fcontrol`

El proyecto no usa migrations de Django (las carpetas `migrations/` están vacías). El cambio de esquema se documenta y aplica mediante SQL manual.

Crear `docs/sql/003_tipo_proximo_control.sql` siguiendo el formato de `docs/sql/001_ausentismo_auditado.sql`:

```sql
-- Tipo de próximo control en ausentismo.
-- El proyecto no usa migraciones de Django, por lo que el cambio de esquema
-- se aplica manualmente en cada entorno (MariaDB/MySQL).
ALTER TABLE ausentismo
    ADD COLUMN aus_tipo_proxcontrol VARCHAR(1) NULL DEFAULT NULL;

-- Rollback:
-- ALTER TABLE ausentismo
--     DROP COLUMN aus_tipo_proxcontrol;
```

Sin backfill: los ausentismos existentes quedan con `aus_tipo_proxcontrol` vacío.

## 2. Formulario y validación

Archivo: `ausentismos/forms.py`

En `AusentismoForm`:

- Agregar el campo `aus_tipo_proxcontrol` con label **“Tipo Próx.Control”** y choices `TIPO_CONTROL`.
- Mantener el campo como no obligatorio a nivel de campo para permitir el caso ambos vacíos.
- En `clean()` validar:
  - Si hay `aus_fcontrol` y no hay `aus_tipo_proxcontrol`: error en el tipo con mensaje claro, por ejemplo “Debe seleccionar el Tipo Próx.Control cuando carga una Fecha Próx.Control.”
  - Si hay `aus_tipo_proxcontrol` y no hay `aus_fcontrol`: error en la fecha con mensaje claro, por ejemplo “Debe cargar Fecha Próx.Control cuando selecciona un Tipo Próx.Control.”

Archivo: `templates/ausentismos/ausentismo_form.html`

- Ubicar el nuevo desplegable al lado de `aus_fcontrol`, ajustando las columnas de la fila para que ambos campos se vean juntos.

Las vistas `AusentismoCreateView` y `AusentismoEditView` ya guardan el `ModelForm`, por lo que persisten el nuevo campo sin cambios adicionales de lógica de guardado.

## 3. Visualización

Etiqueta a usar en todas las pantallas: **“Tipo Próx.Control”**.  
Valor a mostrar: `get_aus_tipo_proxcontrol_display`.

### Ficha de ausentismo

Archivo: `templates/ausentismos/ausentismo_form.html`

- Mostrar el nuevo campo junto a **Fecha Próx.Control**.

### Controles programados

Archivo: `templates/general/ini_fcontrol.html`

- Renombrar la columna **“Tipo Control”** a **“Tipo Próx.Control”**.
- Reemplazar `a.get_tipo_control_display` por `a.get_aus_tipo_proxcontrol_display`.
- Si el registro no tiene tipo cargado, mostrar vacío.

### Detalle de ausentismo

Archivo: `templates/ausentismos/ausentismo_detalle.html`

- Mostrar **“Tipo Próx.Control”** junto a **Fecha Próx.Control** en ambas variantes del detalle:
  - Ausentismo común / tipo 1 / tipos >= 4.
  - Accidente / ART.

### Listado de ausentismos

Archivo: `templates/ausentismos/ausentismo_listado.html`

- Agregar la columna **“Tipo Próx.Control”** junto a **“F.Próx.Control”**.
- Marcar la columna con clase `imprimir` para que se incluya en exportaciones e impresión.
- Evaluar agregar `filtro-select` si se desea filtrar también en el listado general, manteniendo el patrón existente de la tabla.

### Impresión PDF de ausentismo

Archivo: `templates/ausentismos/ausentismo_impresion.html`

- Agregar **“Tipo Próx.Control”** junto a **“Fecha Próx.Control”**.

### Sin cambios

- `templates/general/ini_ausentismos.html` (pestaña Ausentismos/Controles del día).
- `templates/ausentismos/historia_clinica.html`.
- `templates/ausentismos/historia_clinica_impresion.html`.
- `templates/ausentismos/informe_ausentismos.html`.
- Turnos y formularios de turnos.
- Modal **Cargar Control** (`SeguimControlForm`, `SeguimControlCreateView`).
- Cualquier otro uso actual de `get_tipo_control_display`.

## 4. Filtro y orden en Controles programados

Archivo: `templates/general/ini_fcontrol.html`

- Mantener el ordenamiento por columna de DataTables. El orden será alfabético según el texto visible del tipo.
- Agregar un filtro desplegable por la columna **Tipo Próx.Control** con opción **Todos**, siguiendo el patrón `.filtro-select` usado en `static/js/scripts/ausentismos_listado.js`.
  - Si existen filas históricas sin tipo, incluir la opción **“Sin definir”** para filtrar esos registros.
  - El filtro debe aplicarse a la búsqueda de DataTables para que la tabla muestre solo los registros del tipo seleccionado.
- La tabla de Controles programados actualmente no tiene botones de exportación/impresión. Agregar el mismo juego de botones que usa el listado (copiar, Excel, PDF, imprimir) sobre las columnas `.imprimir`, para que la lista filtrada se pueda exportar o imprimir respetando el filtro activo.
- Si se modifica JavaScript dentro de `static/js/scripts/`, reflejar el cambio en `staticfiles/js/scripts/` y ejecutar `collectstatic` según corresponda.

## 5. Permisos, importación y alcance

- Sin permisos nuevos: el acceso a la edición del campo sigue controlado por `aus_abm`.
- Sin cambios en la importación CSV de ausentismos.
- Sin cambios en turnos, reportes ni informes.
- No se crean reportes nuevos de “lista de llamados” o “agenda de consultorio”; se usa el filtro, orden y exportación/impresión de la tabla existente.

## 6. Pruebas y verificación

Archivo: `ausentismos/tests.py`

Agregar pruebas con `TestCase`:

- Formulario válido con fecha y tipo cargados.
- Formulario inválido con fecha cargada y tipo vacío.
- Formulario inválido con tipo cargado y fecha vacía.
- Formulario válido con ambos campos vacíos.
- Persistencia del nuevo campo en alta y edición de ausentismo.
- Verificar que el campo existente `tipo_control` no se modifica por el nuevo campo ni por la lógica de próximo control.

Verificación manual:

- Alta y edición de ausentismo con fecha + tipo / sin próximo control.
- Registro histórico con fecha y sin tipo: se muestra vacío, y al editarlo exige tipo antes de guardar.
- Controles programados muestra el nuevo tipo, permite filtrar, ordenar y exportar/imprimir respetando el filtro.
- Detalle, listado e impresión PDF muestran **Tipo Próx.Control**.
- La pestaña **Ausentismos/Controles del día** sigue mostrando el último control realizado.
- Modal **Cargar Control** funciona igual que antes.

Comando de pruebas:

```bash
python manage.py test ausentismos
```

Ejecutar con el entorno/settings locales correspondientes.

## 7. Despliegue

1. Ejecutar `docs/sql/003_tipo_proximo_control.sql` en cada entorno antes de desplegar el código nuevo.
2. Desplegar la aplicación.
3. Ejecutar `collectstatic` si se modificaron archivos estáticos.
4. Rollback de emergencia: revertir el código y luego eliminar la columna con el SQL de rollback documentado en `docs/sql/003_tipo_proximo_control.sql`.

## Fuera de alcance

- Despliegue automático de turnos cada 10 minutos dentro de una franja horaria cuando se elige sede presencial.
- Integración de esos turnos con los controles programados para armar una agenda diaria presencial automática.
- Estos puntos corresponden a una mejora futura no bloqueante según el documento de requerimiento.
