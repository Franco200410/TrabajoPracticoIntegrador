import pytest
from datetime import datetime

from app.avisos.schemas import AvisoCrearSchema, AceptacionSchema
from app.comun.domain import TipoSituacion, Gravedad, CatalogoInvalidoError, DatoInvalidoError, TipoMisionIncompatibleError
from app.comun.errores import PermisoDenegadoError, NoEncontradoError
from app.emergencias.domain import TransicionNoPermitidaError
from app.emergencias.schemas import MisionCrearSchema


def emergenciaAceptada(servicio_avisos, reportante, operador, tipo=TipoSituacion.INUNDACION,
                       gravedad=Gravedad.MEDIA):
    # Recorre el camino real: registrar el aviso y aceptarlo
    aviso = servicio_avisos.registrar_aviso(reportante, AvisoCrearSchema(
        ubicacion="Barrio Costanero", tipo=tipo, gravedad_estimada=gravedad, descripcion="Situacion"))
    aceptado = servicio_avisos.aceptar_aviso(operador, aviso.identificador, AceptacionSchema(
        tipo_confirmado=tipo, gravedad_confirmada=gravedad))
    return aceptado.evaluacion.emergencia_id

def operaciones(repositorios, recurso_id=None):
    return [registro.operacion for registro in repositorios.bitacora.consultar(recurso_id)]

#--------------------------------------  PV03 Priorizacion
def test_pv03_abiertas_por_gravedad_y_antiguedad(servicio_avisos, servicio_emergencias, reloj, ana, luis):
    reloj.avanzar_a(datetime(2026, 12, 1, 9, 0))
    media_temprana = emergenciaAceptada(servicio_avisos, ana, luis, gravedad=Gravedad.MEDIA)
    reloj.avanzar_a(datetime(2026, 12, 1, 10, 0))
    baja = emergenciaAceptada(servicio_avisos, ana, luis, gravedad=Gravedad.BAJA)
    reloj.avanzar_a(datetime(2026, 12, 1, 11, 0))
    alta = emergenciaAceptada(servicio_avisos, ana, luis, gravedad=Gravedad.ALTA)
    reloj.avanzar_a(datetime(2026, 12, 1, 12, 0))
    media_tardia = emergenciaAceptada(servicio_avisos, ana, luis, gravedad=Gravedad.MEDIA)
    orden = [e.identificador for e in servicio_emergencias.listar_abiertas(luis)]
    assert orden == [alta, media_temprana, media_tardia, baja]

def test_sin_emergencias_la_lista_es_vacia(servicio_emergencias, sofia):
    assert servicio_emergencias.listar_abiertas(sofia) == []

def test_un_reportante_no_lista_emergencias(servicio_emergencias, ana):
    with pytest.raises(PermisoDenegadoError):
        servicio_emergencias.listar_abiertas(ana)

#--------------------------------------  PV04 y PV05 Creacion de misiones
def test_pv04_inundacion_con_tres_misiones(servicio_avisos, servicio_emergencias, repositorios, ana, luis):
    emergencia_id = emergenciaAceptada(servicio_avisos, ana, luis)
    evacuacion = servicio_emergencias.crear_mision(luis, emergencia_id, MisionCrearSchema(
        tipo_mision="EVACUACION", objetivo="Evacuar barrio", cantidad_evacuados=8))
    servicio_emergencias.crear_mision(luis, emergencia_id, MisionCrearSchema(tipo_mision="RESCATE",
                                                                             objetivo="Rescatar aislados"))
    servicio_emergencias.crear_mision(luis, emergencia_id, MisionCrearSchema(tipo_mision="asistencia_sanitaria",
                                                                             objetivo="Atender heridos"))
    detalle = servicio_emergencias.obtener_emergencia(luis, emergencia_id)
    assert [m.tipo_mision for m in detalle.misiones] == ["EVACUACION", "RESCATE", "ASISTENCIA_SANITARIA"]
    assert evacuacion.cantidad_evacuados == 8
    assert evacuacion.estado == "Pendiente"
    assert operaciones(repositorios).count("CREAR_MISION") == 3

def test_pv05_accidente_vial_rechaza_evacuacion_sin_dejar_rastros(servicio_avisos, servicio_emergencias,
                                                                  repositorios, ana, luis):
    emergencia_id = emergenciaAceptada(servicio_avisos, ana, luis, tipo=TipoSituacion.ACCIDENTE_VIAL)
    with pytest.raises(TipoMisionIncompatibleError):
        servicio_emergencias.crear_mision(luis, emergencia_id, MisionCrearSchema(
            tipo_mision="EVACUACION", objetivo="Evacuar", cantidad_evacuados=3))
    assert servicio_emergencias.obtener_emergencia(luis, emergencia_id).misiones == []
    assert "CREAR_MISION" not in operaciones(repositorios)

def test_tipo_de_mision_desconocido(servicio_avisos, servicio_emergencias, ana, luis):
    emergencia_id = emergenciaAceptada(servicio_avisos, ana, luis)
    with pytest.raises(CatalogoInvalidoError):
        servicio_emergencias.crear_mision(luis, emergencia_id, MisionCrearSchema(tipo_mision="BUCEO",
                                                                                 objetivo="x"))

def test_evacuacion_sin_cantidad_se_rechaza(servicio_avisos, servicio_emergencias, ana, luis):
    emergencia_id = emergenciaAceptada(servicio_avisos, ana, luis)
    with pytest.raises(DatoInvalidoError):
        servicio_emergencias.crear_mision(luis, emergencia_id, MisionCrearSchema(tipo_mision="EVACUACION",
                                                                                 objetivo="Evacuar"))

def test_mision_en_emergencia_inexistente(servicio_emergencias, luis):
    with pytest.raises(NoEncontradoError):
        servicio_emergencias.crear_mision(luis, "EM-999", MisionCrearSchema(tipo_mision="RESCATE",
                                                                            objetivo="x"))

#--------------------------------------  CU-11 Cancelacion
def test_cancelar_mision_pendiente(servicio_avisos, servicio_emergencias, servicio_misiones, repositorios, ana, luis):
    emergencia_id = emergenciaAceptada(servicio_avisos, ana, luis)
    mision = servicio_emergencias.crear_mision(luis, emergencia_id, MisionCrearSchema(tipo_mision="RESCATE",
                                                                                      objetivo="Rescate"))
    cancelada = servicio_misiones.cancelar_mision(luis, mision.identificador)
    assert cancelada.estado == "Cancelada"
    assert cancelada.fecha_cancelacion is not None
    assert servicio_misiones.obtener_mision(luis, mision.identificador).estado == "Cancelada"
    assert operaciones(repositorios, mision.identificador) == ["CREAR_MISION", "CANCELAR_MISION"]

def test_una_mision_cancelada_no_se_cancela_de_nuevo(servicio_avisos, servicio_emergencias, servicio_misiones,
                                                    repositorios, ana, luis):
    emergencia_id = emergenciaAceptada(servicio_avisos, ana, luis)
    mision = servicio_emergencias.crear_mision(luis, emergencia_id, MisionCrearSchema(tipo_mision="RESCATE",
                                                                                      objetivo="Rescate"))
    servicio_misiones.cancelar_mision(luis, mision.identificador)
    with pytest.raises(TransicionNoPermitidaError):
        servicio_misiones.cancelar_mision(luis, mision.identificador)
    assert operaciones(repositorios).count("CANCELAR_MISION") == 1

def test_el_supervisor_consulta_pero_no_cancela(servicio_avisos, servicio_emergencias, servicio_misiones,
                                               ana, luis, sofia):
    emergencia_id = emergenciaAceptada(servicio_avisos, ana, luis)
    mision = servicio_emergencias.crear_mision(luis, emergencia_id, MisionCrearSchema(tipo_mision="RESCATE",
                                                                                      objetivo="Rescate"))
    assert servicio_misiones.obtener_mision(sofia, mision.identificador).estado == "Pendiente"
    with pytest.raises(PermisoDenegadoError):
        servicio_misiones.cancelar_mision(sofia, mision.identificador)

def test_un_jefe_no_consulta_emergencias_completas(servicio_avisos, servicio_emergencias, ana, luis, bruno_jefe):
    emergencia_id = emergenciaAceptada(servicio_avisos, ana, luis)
    with pytest.raises(PermisoDenegadoError):
        servicio_emergencias.obtener_emergencia(bruno_jefe, emergencia_id)
