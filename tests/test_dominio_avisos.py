import pytest
from datetime import datetime

from app.avisos.domain import (
    Aviso,
    Reportante,
    Operador,
    Nota,
    Pendiente,
    Descartado,
    Aceptado,
    TipoSituacion,
    Gravedad,
    CrceError,
    DatoInvalidoError,
    CatalogoInvalidoError,
    AvisoNoPendienteError,
    JustificacionVaciaError,
    ReportanteNoAutorizadoError,
)
from app.emergencias.domain import Emergencia, EstadoEmergencia

REGISTRO = datetime(2026, 11, 20, 10, 0)
FECHA_NOTA_1 = datetime(2026, 11, 20, 10, 30)
FECHA_NOTA_2 = datetime(2026, 11, 20, 11, 0)
FECHA_DESCARTE = datetime(2026, 11, 20, 12, 0)
FECHA_ACEPTACION = datetime(2026, 11, 20, 12, 30)


@pytest.fixture
def reportante():
    return Reportante("R1", "Ana")

@pytest.fixture
def operador():
    return Operador("O1", "Luis")

@pytest.fixture
def aviso(reportante):
    return Aviso.registrar("A1", "Ruta 8 km 40", TipoSituacion.INUNDACION,
                           Gravedad.MEDIA, "Agua en la calzada", reportante, REGISTRO)

@pytest.fixture
def aviso_aceptado(reportante):
    # Aceptado conserva los datos de la evaluacion: operador, fecha, tipo y gravedad confirmados
    aceptado = Aceptado("O1", FECHA_ACEPTACION, TipoSituacion.INCENDIO, Gravedad.ALTA, "E9")
    return Aviso.reconstituir("A2", "Ruta 8 km 40", TipoSituacion.INCENDIO,
                              Gravedad.ALTA, "Fuego en galpon", reportante,
                              REGISTRO, aceptado, ())

def datosOriginales(aviso):
    return (aviso.identificador, aviso.ubicacion, aviso.tipo,
            aviso.gravedad_estimada, aviso.descripcion,
            aviso.reportante, aviso.fecha_registro)

#--------------------------------------  R1
def test_r1_aviso_registrado_nace_pendiente_sin_notas_ni_descarte(aviso):
    assert aviso.esta_pendiente()
    assert isinstance(aviso.estado, Pendiente)
    assert aviso.notas == ()
    assert not isinstance(aviso.estado, Descartado)

def test_r1_aviso_registrado_conserva_todos_los_datos(aviso, reportante):
    assert aviso.identificador == "A1"
    assert aviso.ubicacion == "Ruta 8 km 40"
    assert aviso.tipo == TipoSituacion.INUNDACION
    assert aviso.gravedad_estimada == Gravedad.MEDIA
    assert aviso.descripcion == "Agua en la calzada"
    assert aviso.reportante is reportante
    assert aviso.fecha_registro == REGISTRO

def test_r1_aviso_rechaza_tipo_fuera_del_catalogo(reportante):
    with pytest.raises(DatoInvalidoError):
        Aviso.registrar("A1", "Ruta 8", "TORNADO", Gravedad.BAJA, "desc", reportante, REGISTRO)

def test_r1_aviso_rechaza_gravedad_fuera_del_catalogo(reportante):
    with pytest.raises(DatoInvalidoError):
        Aviso.registrar("A1", "Ruta 8", TipoSituacion.INCENDIO, "ALTISIMA", "desc", reportante, REGISTRO)

def test_r1_aviso_rechaza_descripcion_vacia(reportante):
    with pytest.raises(DatoInvalidoError):
        Aviso.registrar("A1", "Ruta 8", TipoSituacion.INCENDIO, Gravedad.BAJA, "  ", reportante, REGISTRO)

def test_r1_aviso_rechaza_fecha_que_no_es_datetime(reportante):
    with pytest.raises(DatoInvalidoError):
        Aviso.registrar("A1", "Ruta 8", TipoSituacion.INCENDIO, Gravedad.BAJA, "desc", reportante, "ayer")

#--------------------------------------  R2
def test_r2_aviso_pendiente_acepta_nota_con_autor_fecha_y_hora(aviso):
    aviso.agregar_nota("R1", "Sube el nivel del agua", FECHA_NOTA_1)
    assert len(aviso.notas) == 1
    assert aviso.notas[0] == Nota("R1", "Sube el nivel del agua", FECHA_NOTA_1)
    assert aviso.notas[0].autor == "R1"
    assert aviso.notas[0].fecha_hora == FECHA_NOTA_1

def test_r2_aviso_conserva_dos_notas_en_orden_de_llegada(aviso):
    aviso.agregar_nota("R1", "primera", FECHA_NOTA_1)
    aviso.agregar_nota("R1", "segunda", FECHA_NOTA_2)
    assert [nota.texto for nota in aviso.notas] == ["primera", "segunda"]

def test_r2_reportante_agrega_nota_a_su_aviso_con_su_identificador(aviso, reportante):
    reportante.agregar_nota(aviso, "Hay personas aisladas", FECHA_NOTA_1)
    assert aviso.notas[0].autor == "R1"
    assert aviso.notas[0].texto == "Hay personas aisladas"

def test_r2_nota_sin_texto_se_rechaza_y_el_aviso_no_cambia(aviso):
    with pytest.raises(DatoInvalidoError):
        aviso.agregar_nota("R1", "   ", FECHA_NOTA_1)
    assert aviso.notas == ()
    assert aviso.esta_pendiente()

def test_r2_nota_sin_autor_se_rechaza_y_el_aviso_no_cambia(aviso):
    with pytest.raises(DatoInvalidoError):
        aviso.agregar_nota("", "texto", FECHA_NOTA_1)
    assert aviso.notas == ()

def test_r2_notas_no_se_pueden_modificar_desde_afuera(aviso):
    aviso.agregar_nota("R1", "primera", FECHA_NOTA_1)
    with pytest.raises(AttributeError):
        aviso.notas.append(Nota("R1", "colada", FECHA_NOTA_2))
    with pytest.raises(AttributeError):
        aviso.notas = ()
    assert len(aviso.notas) == 1

def test_r2_reportante_ajeno_no_puede_agregar_nota_y_el_aviso_no_cambia(aviso):
    otro = Reportante("R2", "Beto")
    with pytest.raises(ReportanteNoAutorizadoError):
        otro.agregar_nota(aviso, "intruso", FECHA_NOTA_1)
    assert aviso.notas == ()

#--------------------------------------  R3
def test_r3_agregar_nota_no_cambia_los_datos_originales(aviso):
    antes = datosOriginales(aviso)
    aviso.agregar_nota("R1", "nota", FECHA_NOTA_1)
    assert datosOriginales(aviso) == antes
    assert aviso.esta_pendiente()

#--------------------------------------  R4
def test_r4_descartar_aviso_pendiente_conserva_justificacion_y_fecha(aviso, operador):
    aviso.descartar(operador, "Falsa alarma", FECHA_DESCARTE)
    assert not aviso.esta_pendiente()
    assert isinstance(aviso.estado, Descartado)
    assert aviso.estado.justificacion == "Falsa alarma"
    assert aviso.estado.fecha_hora == FECHA_DESCARTE
    assert aviso.estado.operador == "O1"

def test_r4_operador_descarta_delegando_en_el_aviso(aviso, operador):
    operador.descartar(aviso, "Duplicado", FECHA_DESCARTE)
    assert isinstance(aviso.estado, Descartado)
    assert aviso.estado.justificacion == "Duplicado"

def test_r4_descartar_con_justificacion_vacia_se_rechaza_y_sigue_pendiente(aviso, operador):
    with pytest.raises(JustificacionVaciaError):
        aviso.descartar(operador, "", FECHA_DESCARTE)
    assert aviso.esta_pendiente()
    assert isinstance(aviso.estado, Pendiente)

def test_r4_descartar_con_solo_espacios_se_rechaza_y_sigue_pendiente(aviso, operador):
    with pytest.raises(JustificacionVaciaError):
        aviso.descartar(operador, "   \t ", FECHA_DESCARTE)
    assert aviso.esta_pendiente()

def test_r4_descartar_no_cambia_los_datos_originales(aviso, operador):
    antes = datosOriginales(aviso)
    aviso.descartar(operador, "Falsa alarma", FECHA_DESCARTE)
    assert datosOriginales(aviso) == antes

#--------------------------------------  R5
def test_r5_aviso_descartado_rechaza_nuevas_notas(aviso, operador):
    aviso.agregar_nota("R1", "antes del descarte", FECHA_NOTA_1)
    aviso.descartar(operador, "Falsa alarma", FECHA_DESCARTE)
    with pytest.raises(AvisoNoPendienteError):
        aviso.agregar_nota("R1", "despues", FECHA_NOTA_2)
    assert len(aviso.notas) == 1
    assert aviso.notas[0].texto == "antes del descarte"

def test_r5_aviso_descartado_rechaza_segundo_descarte_y_conserva_el_original(aviso, operador):
    aviso.descartar(operador, "Justificacion original", FECHA_DESCARTE)
    otro = Operador("O2", "Marta")
    with pytest.raises(AvisoNoPendienteError):
        aviso.descartar(otro, "Otra justificacion", datetime(2026, 11, 21, 9, 0))
    assert aviso.estado.justificacion == "Justificacion original"
    assert aviso.estado.fecha_hora == FECHA_DESCARTE
    assert aviso.estado.operador == "O1"

def test_r5_aviso_aceptado_rechaza_nuevas_notas(aviso_aceptado):
    with pytest.raises(AvisoNoPendienteError):
        aviso_aceptado.agregar_nota("R1", "tarde", FECHA_NOTA_1)
    assert aviso_aceptado.notas == ()
    assert isinstance(aviso_aceptado.estado, Aceptado)

def test_r5_aviso_aceptado_rechaza_descarte(aviso_aceptado, operador):
    with pytest.raises(AvisoNoPendienteError):
        aviso_aceptado.descartar(operador, "Justificacion", FECHA_DESCARTE)
    assert isinstance(aviso_aceptado.estado, Aceptado)

def test_r5_reportante_no_puede_agregar_nota_a_aviso_descartado(aviso, operador, reportante):
    operador.descartar(aviso, "Falsa alarma", FECHA_DESCARTE)
    with pytest.raises(AvisoNoPendienteError):
        reportante.agregar_nota(aviso, "tarde", FECHA_NOTA_1)
    assert aviso.notas == ()

#--------------------------------------  R6
def test_r6_descarte_rechazado_no_deja_cambios_en_notas_ni_datos(aviso, operador):
    aviso.agregar_nota("R1", "nota", FECHA_NOTA_1)
    antes = datosOriginales(aviso)
    notasAntes = aviso.notas
    with pytest.raises(JustificacionVaciaError):
        aviso.descartar(operador, " ", FECHA_DESCARTE)
    assert aviso.notas == notasAntes
    assert datosOriginales(aviso) == antes
    assert aviso.esta_pendiente()

def test_r6_descarte_con_fecha_invalida_se_rechaza_y_sigue_pendiente(aviso, operador):
    with pytest.raises(DatoInvalidoError):
        aviso.descartar(operador, "Falsa alarma", "hoy")
    assert aviso.esta_pendiente()

def test_r6_nota_rechazada_en_aviso_descartado_no_cambia_el_estado(aviso, operador):
    aviso.descartar(operador, "Falsa alarma", FECHA_DESCARTE)
    estadoAntes = aviso.estado
    with pytest.raises(AvisoNoPendienteError):
        aviso.agregar_nota("R1", "tarde", FECHA_NOTA_1)
    assert aviso.estado is estadoAntes
    assert aviso.estado.justificacion == "Falsa alarma"

#--------------------------------------  Reconstitucion
def test_reconstituir_conserva_estado_y_notas(reportante):
    notas = (Nota("R1", "uno", FECHA_NOTA_1), Nota("R1", "dos", FECHA_NOTA_2))
    aviso = Aviso.reconstituir("A3", "Calle 1", TipoSituacion.ACCIDENTE_VIAL, Gravedad.BAJA,
                               "Choque leve", reportante, REGISTRO, Pendiente(), notas)
    assert aviso.esta_pendiente()
    assert aviso.notas == notas
#--------------------------------------  Registro por el reportante (CU-01)
def test_reportante_registra_aviso_pendiente_a_su_nombre(reportante):
    aviso = reportante.registrar_aviso("A5", "Calle 9", TipoSituacion.INCENDIO,
                                       Gravedad.ALTA, "Humo en deposito", REGISTRO)
    assert aviso.reportante is reportante
    assert aviso.esta_pendiente()
    assert aviso.notas == ()

#--------------------------------------  PV02 Aceptacion
def test_pv02_aceptar_crea_emergencia_abierta_con_datos_confirmados(aviso, operador):
    emergencia = aviso.aceptar(operador, TipoSituacion.INUNDACION, Gravedad.ALTA,
                               FECHA_ACEPTACION, "E1")
    assert isinstance(emergencia, Emergencia)
    assert emergencia.identificador == "E1"
    assert emergencia.estado == EstadoEmergencia.ABIERTA
    assert emergencia.ubicacion == aviso.ubicacion
    assert emergencia.gravedad == Gravedad.ALTA
    assert emergencia.fecha_creacion == FECHA_ACEPTACION
    assert emergencia.aviso_origen is aviso
    assert emergencia.misiones == ()

def test_pv02_aceptar_conserva_la_evaluacion_en_el_aviso(aviso, operador):
    aviso.aceptar(operador, TipoSituacion.INCENDIO, Gravedad.BAJA, FECHA_ACEPTACION, "E1")
    assert not aviso.esta_pendiente()
    assert isinstance(aviso.estado, Aceptado)
    assert aviso.estado.operador == "O1"
    assert aviso.estado.fecha_hora == FECHA_ACEPTACION
    assert aviso.estado.tipo_confirmado == TipoSituacion.INCENDIO
    assert aviso.estado.gravedad_confirmada == Gravedad.BAJA
    assert aviso.estado.id_emergencia == "E1"

def test_pv02_aceptar_corrige_tipo_sin_cambiar_los_datos_originales(aviso, operador):
    antes = datosOriginales(aviso)
    emergencia = operador.aceptar(aviso, TipoSituacion.INCENDIO, Gravedad.ALTA,
                                  FECHA_ACEPTACION, "E1")
    assert emergencia.tipo == TipoSituacion.INCENDIO
    assert datosOriginales(aviso) == antes
    assert aviso.tipo == TipoSituacion.INUNDACION

def test_pv02_aceptar_con_tipo_fuera_de_catalogo_se_rechaza_y_sigue_pendiente(aviso, operador):
    with pytest.raises(CatalogoInvalidoError):
        aviso.aceptar(operador, "TORNADO", Gravedad.ALTA, FECHA_ACEPTACION, "E1")
    assert aviso.esta_pendiente()

def test_pv02_aceptar_con_gravedad_fuera_de_catalogo_se_rechaza_y_sigue_pendiente(aviso, operador):
    with pytest.raises(CatalogoInvalidoError):
        aviso.aceptar(operador, TipoSituacion.INUNDACION, "ALTISIMA", FECHA_ACEPTACION, "E1")
    assert aviso.esta_pendiente()

def test_pv02_aviso_aceptado_no_puede_evaluarse_nuevamente(aviso, operador):
    aviso.aceptar(operador, TipoSituacion.INUNDACION, Gravedad.MEDIA, FECHA_ACEPTACION, "E1")
    with pytest.raises(AvisoNoPendienteError):
        aviso.aceptar(operador, TipoSituacion.INUNDACION, Gravedad.ALTA, FECHA_ACEPTACION, "E2")
    with pytest.raises(AvisoNoPendienteError):
        aviso.descartar(operador, "Duplicado", FECHA_DESCARTE)
    assert aviso.estado.id_emergencia == "E1"

def test_pv02_aviso_descartado_no_puede_aceptarse(aviso, operador):
    aviso.descartar(operador, "Falsa alarma", FECHA_DESCARTE)
    with pytest.raises(AvisoNoPendienteError):
        aviso.aceptar(operador, TipoSituacion.INUNDACION, Gravedad.MEDIA, FECHA_ACEPTACION, "E1")
    assert aviso.estado.justificacion == "Falsa alarma"

def test_pv02_aviso_aceptado_rechaza_notas_del_reportante(aviso, operador, reportante):
    aviso.aceptar(operador, TipoSituacion.INUNDACION, Gravedad.MEDIA, FECHA_ACEPTACION, "E1")
    with pytest.raises(AvisoNoPendienteError):
        reportante.agregar_nota(aviso, "tarde", FECHA_NOTA_2)
    assert aviso.notas == ()

#--------------------------------------  Jerarquia de errores
def test_los_errores_de_negocio_comparten_la_base_crce_error():
    assert issubclass(CatalogoInvalidoError, DatoInvalidoError)
    for error in (DatoInvalidoError, AvisoNoPendienteError, JustificacionVaciaError,
                  ReportanteNoAutorizadoError):
        assert issubclass(error, CrceError)
