$(document).ready(function() {


    
$.fn.datepicker.dates['es'] = {
    days: ["Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"],
    daysShort: ["Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"],
    daysMin: ["Do", "Lu", "Ma", "Mi", "Ju", "Vi", "Sa", "Do"],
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

    var tabInicioGuardado = null;
    try {
        tabInicioGuardado = sessionStorage.getItem('inicioTabActivo');
    } catch (e) {}

    if (tabInicioGuardado) {
        var $tabInicio = $('#tabs a[data-toggle="tab"]').filter(function() {
            return $(this).attr('href') === tabInicioGuardado;
        });
        if ($tabInicio.length) {
            $tabInicio.tab('show');
        }
    }

    $('#tabs a[data-toggle="tab"]').on('shown.bs.tab', function(e) {
        var tabHref = $(e.target).attr('href');
        try {
            sessionStorage.setItem('inicioTabActivo', tabHref);
        } catch (err) {}
    });

   $("#cargando").hide();


});