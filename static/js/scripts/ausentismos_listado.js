
$(document).ready(function() {

moment.locale('es');
$.fn.dataTable.moment('DD/MM/YYYY');

$.fn.datepicker.dates['es'] = {
    days: ["Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"],
    daysShort: ["Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"],
    daysMin: ["Do", "Lu", "Ma", "Mi", "Jue", "Vie", "Sá", "Do"],
    months: ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"],
    monthsShort: ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"],
    today: "Hoy"
  };

$('.datepicker').datepicker({
      format: "dd/mm/yyyy",
      language: "es",
      autoclose: true,
      todayHighlight: true
});

$('.datepicker').each(function(){
    $(this).datepicker();
});

var userAgent = navigator.userAgent.toLowerCase();
var isTablet = /(ipad|tablet|(android(?!.*mobile))|(windows(?!.*phone)(.*touch))|kindle|playbook|silk|(puffin(?!.*(IP|AP|WP))))/.test(userAgent);
if (isTablet == false) {
  $("#id_empresa").chosen({
      no_results_text: "Empresa inexistente...",
      placeholder_text_single: "Seleccione una Empresa",
      allow_single_deselect: true,
      width: "100%",
  });
}

var $tabla = $('#ausentismos');
var conAudit = $tabla.attr('data-audit') === '1';

// Los ids de las claves coinciden con fila_ausentismo_data() en el servidor.
var claves = ['c0', 'c1'];
if (conAudit) { claves.push('c2'); }
claves = claves.concat([
  'c3', 'c4', 'c5', 'c6', 'c7', 'c8', 'c9', 'c10', 'c11', 'c12',
  'c13', 'c14', 'c15', 'c16', 'c17', 'c18'
]);
if (conAudit) { claves = claves.concat(['c19', 'c20']); }

var sortPorClave = {
  c2: 'auditado', c3: 'fcrondesde', c4: 'fcronhasta', c5: 'dias',
  c6: 'documento', c7: 'empleado', c8: 'fcontrol', c9: 'empresa',
  c10: 'tipo', c11: 'grupop', c12: 'diagn', c13: 'modif',
  c14: 'reintele', c15: 'creacion', c16: 'accidente', c18: 'legajo',
  c19: 'auditado'
};

var columnas = [];
$tabla.find('thead th').each(function(i) {
  var clase = $(this).attr('class') || '';
  columnas.push({
    data: claves[i],
    className: clase,
    orderable: clase.indexOf('no-sort') === -1,
    render: function(data, type, row, meta) {
      if (type === 'display') { return data || ''; }
      return $(data || '').text();
    }
  });
});

// El tildado se guarda por id: sigue funcionando al cambiar de pagina.
var listado = [];
var opcionesCargadas = false;
var ultimasOpciones = null;

function actualizarBotones() {
  var str2 = '';
  for (var i = 0; i < listado.length; i++) {
    str2 += (str2 === '' ? '' : '&') + 'id=' + listado[i];
  }
  $('#btnInforme').val(str2);
  $('#btnEliminar').val(str2);
}

function estaTildado(id) {
  return listado.indexOf(String(id)) !== -1 || listado.indexOf(id) !== -1;
}

function sincronizarChecks() {
  $tabla.find('tbody input.tildado').each(function() {
    var checked = estaTildado($(this).val());
    $(this).prop('checked', checked);
    $(this).closest('tr').toggleClass('selected', checked);
  });
  var visibles = $tabla.find('tbody input.tildado');
  var todos = visibles.length > 0 && visibles.filter(':checked').length === visibles.length;
  $('#checkall').prop('checked', todos);
}

var nombresFiltros = ['empresa', 'tipo', 'grupop', 'diagn'];

function cargarOpciones(opciones) {
  if (!opciones) { return; }
  ultimasOpciones = opciones;
  $tabla.find('tfoot th[data-filtro]').each(function() {
    var nombre = $(this).attr('data-filtro');
    var select = $('#filtro_' + nombre);
    if (!select.length || !opciones[nombre]) { return; }
    var seleccionado = select.val();
    select.empty().append('<option value="">Todos</option>');
    $.each(opciones[nombre], function(i, opcion) {
      var valor = $.isArray(opcion) ? opcion[0] : opcion;
      var texto = $.isArray(opcion) ? opcion[1] : opcion;
      select.append($('<option></option>').val(valor).text(texto));
    });
    if (seleccionado) { select.val(seleccionado); }
  });
  var listos = true;
  $.each(nombresFiltros, function(i, nombre) {
    if (!$('#filtro_' + nombre).length) { listos = false; }
  });
  if (listos) { opcionesCargadas = true; }
}

var tabla = $tabla.DataTable({
  "language": {
      "decimal": ",",
      "thousands": ".",
      "sProcessing": "Procesando...",
      "sLengthMenu": "Mostrar _MENU_ registros",
      "sZeroRecords": "No se encontraron resultados",
      "sEmptyTable": "No hay registros en esta tabla",
      "sInfo": "Mostrando registros del _START_ al _END_ de un total de _TOTAL_ registros",
      "sInfoEmpty": "Mostrando registros del 0 al 0 de un total de 0 registros",
      "sInfoFiltered": "(filtrado de un total de _MAX_ registros)",
      "sInfoPostFix": "",
      "sSearch": "Buscar:",
      "sUrl": "",
      "sInfoThousands": ",",
      "sLoadingRecords": "Cargando...",
      "oPaginate": {
          "sFirst": "Primero",
          "sLast": "Último",
          "sNext": "Siguiente",
          "sPrevious": "Anterior"
      },
      "oAria": {
          "sSortAscending": ": Activar para ordenar la columna de manera ascendente",
          "sSortDescending": ": Activar para ordenar la columna de manera descendente"
      }
  },
  "processing": true,
  "serverSide": true,
  "deferRender": true,
  "ajax": {
      "url": "/ausentismos/listado_datos/",
      "dataSrc": "data",
      "data": function(d) {
          var orden = d.order && d.order.length ? d.order[0] : null;
          d.sort_field = orden ? (sortPorClave[claves[orden.column]] || '') : '';
          d.sort_dir = orden ? orden.dir : '';
          d.f_empresa = ($('#filtro_empresa').val() || '');
          d.f_tipo = ($('#filtro_tipo').val() || '');
          d.f_grupop = ($('#filtro_grupop').val() || '');
          d.f_diagn = ($('#filtro_diagn').val() || '');
      }
  },
  "columns": columnas,
  "columnDefs": [{
      "targets": 'audit-detalle',
      "visible": false
  }],
  "paging": true,
  "lengthMenu": [[20, 50, -1], [20, 50, "Todos"]],
  "autoWidth": false,
  "order": [],
  "colReorder": false,
  "searching": true,
  fixedHeader: { header: false, footer: false },
  responsive: true,
  dom: "Bf<'row'<'col-sm-12'tr>>" + "<'row'<'col-sm-3'l><'col-sm-9'ip>>",
  buttons: [
      {
          extend: 'colvis',
          text: '<i class="fa fa-list"></i>',
          titleAttr: 'Ver/Ocultar',
          className: 'btnToolbar',
      },
      {
          extend: 'copyHtml5',
          text: '<i class="fa fa-files-o"></i>',
          titleAttr: 'Copiar',
          exportOptions: { columns: ':visible' },
          className: 'btnToolbar',
      },
      {
          extend: 'excel',
          text: '<i class="fa fa-file-excel-o"></i>',
          titleAttr: 'Excel',
          filename: 'AUSENTISMOS',
          exportOptions: {
              modifier: { page: 'current' },
              columns: '.imprimir',
              format: {
                  body: function(data, row, column, node) {
                      var floatVal = function(i) {
                          if (typeof i === "number") { return i; }
                          if (typeof i === "string") {
                              i = i.replace(/\$/g, "").replace(/\,/g, "").replace(/\./g, "");
                              var result = parseFloat(i) / 100;
                              if (isNaN(result)) {
                                  result = parseFloat($('<p>' + i + '</p>').text());
                                  return isNaN(result) ? 0 : result * 1;
                              }
                              return result * 1;
                          }
                          return 0;
                      };
                      data = $('<p>' + data + '</p>').text();
                      return (node.className === 'importe') ? floatVal(data) : data;
                  }
              }
          },
          className: 'btnToolbar',
      },
      {
          extend: 'pdfHtml5',
          text: '<i class="fa fa-file-pdf-o"></i>',
          titleAttr: 'PDF',
          footer: true,
          exportOptions: { columns: '.imprimir' },
          orientation: 'landscape',
          className: 'btnToolbar',
      },
      {
          extend: 'print',
          text: '<i class="fa fa-print"></i>',
          titleAttr: 'Imprimir',
          exportOptions: { columns: '.imprimir' },
          className: 'btnToolbar',
      }
  ],
  "initComplete": function() {
      $tabla.find('tfoot th[data-filtro]').each(function() {
          var nombre = $(this).attr('data-filtro');
          $(this).empty().append(
              $('<select class="form-control"></select>')
                  .attr('id', 'filtro_' + nombre)
                  .append('<option value="">Todos</option>')
          );
      });
      $tabla.find('tfoot select').on('change', function() {
          tabla.ajax.reload();
      });
      cargarOpciones(ultimasOpciones);
      $tabla.show();
      this.fnAdjustColumnSizing();
      $("#cargando").hide();
  },
  "drawCallback": function(settings, json) {
      if (json && json.opciones) {
          ultimasOpciones = json.opciones;
          cargarOpciones(ultimasOpciones);
      }
      sincronizarChecks();
  },
  "footerCallback": function(row, data, start, end, display) {
      var api = this.api();
      var pageTotal = api.column('.total-dias', { page: 'current' })
          .data().reduce(function(a, b) {
              return parseFloat(a) + parseFloat(b);
          }, 0);
      $(api.column('.total-dias').footer()).html(
          pageTotal.toLocaleString(undefined, { minimumFractionDigits: 0 })
      );
  }
});

$tabla.on('change', 'input.tildado', function() {
  var id = $(this).val();
  if (this.checked) {
    if (!estaTildado(id)) { listado.push(id); }
    $(this).closest('tr').addClass('selected');
  } else {
    listado = listado.filter(function(value) { return String(value) !== String(id); });
    $(this).closest('tr').removeClass('selected');
  }
  actualizarBotones();
  var visibles = $tabla.find('tbody input.tildado');
  $('#checkall').prop('checked',
      visibles.length > 0 && visibles.filter(':checked').length === visibles.length);
});

$('#checkall').click(function() {
  var checkedStatus = this.checked;
  var params = tabla.ajax.params() || {};
  var query = $.param({
      search: { value: params.search ? params.search.value : '' },
      f_empresa: $('#filtro_empresa').val() || '',
      f_tipo: $('#filtro_tipo').val() || '',
      f_grupop: $('#filtro_grupop').val() || '',
      f_diagn: $('#filtro_diagn').val() || ''
  });
  $.ajax({
      url: '/ausentismos/listado_ids/?' + query,
      dataType: 'json',
      success: function(data) {
          if (checkedStatus) {
              var vistos = {};
              $.each(listado.concat(data.ids), function(i, id) {
                  vistos[String(id)] = id;
              });
              listado = [];
              $.each(vistos, function(key, id) { listado.push(id); });
          } else {
              listado = [];
          }
          actualizarBotones();
          tabla.draw(false);
      },
      error: function() {
          $('#checkall').prop('checked', !checkedStatus);
          alertify.errorAlert("No se pudo seleccionar todas las filas.");
      }
  });
});

$('#btnEliminar').click(function() {
  if (listado.length === 0) {
      alertify.errorAlert("¡Debe seleccionar algún Ausentismo!");
  } else {
      alerta = alertify.dialog('confirm').set({
          labels: { ok: 'Aceptar', cancel: 'Cancelar' },
          message: '¿Desea Eliminar los Ausentismos seleccionados?',
          transition: 'fade',
          onok: function() {
              $.ajax({
                  url: "/ausentismos/ausentismo_eliminar_masivo/?" + $('#btnEliminar').val(),
                  type: "get",
                  dataType: 'json',
                  success: function() { window.location.href = window.location.href; }
              });
          },
          oncancel: function() { return true; }
      });
      alerta.setting('modal', true);
      alerta.setHeader('ELIMINAR AUSENTISMOS');
      alerta.show();
  }
});

$('#btnInforme').click(function() {
  if (listado.length === 0) {
      alertify.errorAlert("¡Debe seleccionar algún Ausentismo!");
  } else {
      return abrir_modal('/ausentismos/generar_informe/?' + $('#btnInforme').val());
  }
});

$('#btnAuditado').click(function() {
  if (listado.length === 0) {
      alertify.errorAlert("¡Debe seleccionar algún Ausentismo!");
  } else {
      $.ajax({
          url: "/ausentismos/marcar_auditado/",
          type: "post",
          dataType: "json",
          traditional: true,
          data: {
              id: listado,
              csrfmiddlewaretoken: $("input[name='csrfmiddlewaretoken']").first().val()
          },
          success: function() { window.location.href = window.location.href; },
          error: function() { alertify.errorAlert("¡No se pudo marcar como Auditado!"); }
      });
  }
});

$('#btnImprimirInforme').click(function() {
  if (listado.length === 0) {
      alertify.errorAlert("¡Debe seleccionar algún Ausentismo!");
  } else {
      return abrir_modal('/ausentismos/imprimir_informe/?' + $('#btnInforme').val());
  }
});

});
