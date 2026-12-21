import pytest

from app.avisos.schemas import AvisoCrearSchema, AceptacionSchema
from app.comun.domain import TipoSituacion, Gravedad, DatoInvalidoError
from app.comun.errores import PermisoDenegadoError, NoEncontradoError
from app.emergencias.domain import (
    EmergenciaNoCerrableError,
    EmergenciaCerradaError,
    EstadoEmergencia,
    ResultadoMision,
)
from app.emergencias.schemas import MisionCrearSchema, AsignacionSchema, FinalizacionSchema


def emergenciaInundacion(servicio_avisos, reportante, operador, gravedad=Gravedad.ALTA):
    aviso = servicio_avisos.registrar_aviso(reportante, AvisoCrearSchema(
        ubicacion="Barrio Ribera", tipo=TipoSituacion.INUNDACION, gravedad_estimada=gravedad,
        descripcion="Agua en las viviendas"))
    aceptado = servicio_avisos.aceptar_aviso(operador, aviso.identificador, AceptacionSchema(
        tipo_confirmado=TipoSituacion.INUNDACION, gravedad_confirmada=gravedad))
    return aceptado.evaluacion.emergencia_id

def crearRescate(servicio_emergencias, operador, emergencia_id):
    mision = servicio_emergencias.crear_mision(operador, emergencia_id, MisionCrearSchema(
        tipo_mision="RESCATE", objetivo="Rescatar vecinos"))
    return mision.identificador

def finalizar(servicio_misiones, jefe, mision_id, resultado):
    servicio_misiones.finalizar_mision(jefe, mision_id, FinalizacionSchema(
        resultado=resultado, tareas_realizadas="Tareas del rescate"))

def rescateFinalizado(servicio_emergencias, servicio_misiones, operador, jefe, emergencia_id, resultado):
    # Ciclo completo con U1: crear, asignar, iniciar y finalizar
    mision = crearRescate(servicio_emergencias, operador, emergencia_id)
    servicio_misiones.asignar_unidad(operador, mision, AsignacionSchema(unidad_id="U1"))
    servicio_misiones.iniciar_mision(jefe, mision)
    finalizar(servicio_misiones, jefe, mision, resultado)
    return mision

def estadoDe(servicio_emergencias, usuario, emergencia_id):
    return servicio_emergencias.obtener_emergencia(usuario, emergencia_id).estado


@pytest.fixture
def emergencia(servicio_avisos, ana, luis):
    return emergenciaInundacion(servicio_avisos, ana, luis)

#--------------------------------------  PV16 Cierres rechazados
def test_pv16_sin_misiones_no_se_cierra(servicio_emergencias, emergencia, sofia):
    with pytest.raises(EmergenciaNoCerrableError):
        servicio_emergencias.cerrar_emergencia(sofia, emergencia)
    assert estadoDe(servicio_emergencias, sofia, emergencia) == "ABIERTA"

def test_pv16_con_mision_pendiente_no_se_cierra(servicio_emergencias, emergencia, luis, sofia):
    crearRescate(servicio_emergencias, luis, emergencia)
    with pytest.raises(EmergenciaNoCerrableError):
        servicio_emergencias.cerrar_emergencia(sofia, emergencia)

def test_pv16_con_mision_asignada_no_se_cierra(servicio_emergencias, servicio_misiones, emergencia, luis, sofia):
    mision = crearRescate(servicio_emergencias, luis, emergencia)
    servicio_misiones.asignar_unidad(luis, mision, AsignacionSchema(unidad_id="U1"))
    with pytest.raises(EmergenciaNoCerrableError):
        servicio_emergencias.cerrar_emergencia(sofia, emergencia)

def test_pv16_con_mision_en_ejecucion_no_se_cierra(servicio_emergencias, servicio_misiones, emergencia,
                                                   luis, sofia, bruno_jefe):
    mision = crearRescate(servicio_emergencias, luis, emergencia)
    servicio_misiones.asignar_unidad(luis, mision, AsignacionSchema(unidad_id="U1"))
    servicio_misiones.iniciar_mision(bruno_jefe, mision)
    with pytest.raises(EmergenciaNoCerrableError):
        servicio_emergencias.cerrar_emergencia(sofia, emergencia)

def test_pv16_con_todas_canceladas_no_se_cierra(servicio_emergencias, servicio_misiones, emergencia, luis, sofia):
    servicio_misiones.cancelar_mision(luis, crearRescate(servicio_emergencias, luis, emergencia))
    with pytest.raises(EmergenciaNoCerrableError):
        servicio_emergencias.cerrar_emergencia(sofia, emergencia)

def test_pv16_sin_resultado_satisfactorio_no_se_cierra_y_admite_misiones(servicio_emergencias, servicio_misiones,
                                                                         repositorios, emergencia, luis, sofia,
                                                                         bruno_jefe):
    rescateFinalizado(servicio_emergencias, servicio_misiones, luis, bruno_jefe, emergencia,
                      ResultadoMision.NO_SATISFACTORIO)
    with pytest.raises(EmergenciaNoCerrableError):
        servicio_emergencias.cerrar_emergencia(sofia, emergencia)
    assert estadoDe(servicio_emergencias, sofia, emergencia) == "ABIERTA"
    crearRescate(servicio_emergencias, luis, emergencia)
    assert len(servicio_emergencias.obtener_emergencia(luis, emergencia).misiones) == 2
    assert repositorios.bitacora.consultar(operacion="CERRAR_EMERGENCIA") == ()

#--------------------------------------  PV16 Cierre permitido
def test_pv16_cierre_con_una_finalizada_satisfactoria(servicio_emergencias, servicio_misiones, repositorios,
                                                      emergencia, luis, sofia, bruno_jefe, reloj):
    servicio_misiones.cancelar_mision(luis, crearRescate(servicio_emergencias, luis, emergencia))
    rescateFinalizado(servicio_emergencias, servicio_misiones, luis, bruno_jefe, emergencia,
                      ResultadoMision.SATISFACTORIO)
    assert servicio_emergencias.obtener_emergencia(sofia, emergencia).puede_cerrarse

    cerrada = servicio_emergencias.cerrar_emergencia(sofia, emergencia)
    assert cerrada.estado == "CERRADA"
    detalle = servicio_emergencias.obtener_emergencia(sofia, emergencia)
    assert detalle.estado == "CERRADA"
    assert detalle.supervisor_cierre_id == "S1"
    assert detalle.fecha_cierre == reloj.ahora()
    registro = repositorios.bitacora.consultar(operacion="CERRAR_EMERGENCIA")[0]
    assert registro.actor_id == "S1"
    assert [(c.valor_anterior, c.valor_nuevo) for c in registro.cambios] == [("ABIERTA", "CERRADA")]

def test_pv16_cerrada_no_admite_nuevas_misiones_ni_otro_cierre(servicio_emergencias, servicio_misiones,
                                                                emergencia, luis, sofia, bruno_jefe):
    rescateFinalizado(servicio_emergencias, servicio_misiones, luis, bruno_jefe, emergencia,
                      ResultadoMision.SATISFACTORIO)
    servicio_emergencias.cerrar_emergencia(sofia, emergencia)
    with pytest.raises(EmergenciaCerradaError):
        crearRescate(servicio_emergencias, luis, emergencia)
    with pytest.raises(EmergenciaCerradaError):
        servicio_emergencias.cerrar_emergencia(sofia, emergencia)
    assert len(servicio_emergencias.obtener_emergencia(sofia, emergencia).misiones) == 1

def test_solo_el_supervisor_cierra(servicio_emergencias, servicio_misiones, emergencia, luis, bruno_jefe):
    rescateFinalizado(servicio_emergencias, servicio_misiones, luis, bruno_jefe, emergencia,
                      ResultadoMision.SATISFACTORIO)
    with pytest.raises(PermisoDenegadoError):
        servicio_emergencias.cerrar_emergencia(luis, emergencia)
    assert estadoDe(servicio_emergencias, luis, emergencia) == "ABIERTA"

def test_cerrar_una_emergencia_inexistente(servicio_emergencias, sofia):
    with pytest.raises(NoEncontradoError):
        servicio_emergencias.cerrar_emergencia(sofia, "EM-99")

#--------------------------------------  CU-21 Supervision general
def test_el_supervisor_lista_abiertas_por_prioridad_y_luego_cerradas(servicio_avisos, servicio_emergencias,
                                                                     servicio_misiones, ana, luis, sofia,
                                                                     bruno_jefe):
    baja = emergenciaInundacion(servicio_avisos, ana, luis, Gravedad.BAJA)
    alta = emergenciaInundacion(servicio_avisos, ana, luis, Gravedad.ALTA)
    cerrada = emergenciaInundacion(servicio_avisos, ana, luis, Gravedad.ALTA)
    rescateFinalizado(servicio_emergencias, servicio_misiones, luis, bruno_jefe, cerrada,
                      ResultadoMision.SATISFACTORIO)
    servicio_emergencias.cerrar_emergencia(sofia, cerrada)

    todas = servicio_emergencias.listar_emergencias(sofia)
    assert [e.identificador for e in todas] == [alta, baja, cerrada]
    assert [e.identificador for e in servicio_emergencias.listar_emergencias(sofia, EstadoEmergencia.CERRADA)] == [cerrada]
    abiertas = servicio_emergencias.listar_emergencias(sofia, EstadoEmergencia.ABIERTA)
    assert [e.identificador for e in abiertas] == [alta, baja]

def test_el_operador_no_usa_la_vista_de_supervision(servicio_emergencias, luis):
    with pytest.raises(PermisoDenegadoError):
        servicio_emergencias.listar_emergencias(luis)

def test_listar_misiones_con_filtros(servicio_emergencias, servicio_misiones, emergencia, luis, sofia, bruno_jefe):
    finalizada = rescateFinalizado(servicio_emergencias, servicio_misiones, luis, bruno_jefe, emergencia,
                                   ResultadoMision.SATISFACTORIO)
    pendiente = crearRescate(servicio_emergencias, luis, emergencia)

    assert {m.identificador for m in servicio_misiones.listar_misiones(sofia)} == {finalizada, pendiente}
    assert [m.identificador for m in servicio_misiones.listar_misiones(sofia, estado="Pendiente")] == [pendiente]
    de_u1 = servicio_misiones.listar_misiones(sofia, estado="Finalizada", unidad_id="U1")
    assert [m.identificador for m in de_u1] == [finalizada]
    assert servicio_misiones.listar_misiones(sofia, unidad_id="U2") == []

def test_estado_de_mision_desconocido(servicio_misiones, sofia):
    with pytest.raises(DatoInvalidoError):
        servicio_misiones.listar_misiones(sofia, estado="Perdida")

def test_un_jefe_no_lista_todas_las_misiones(servicio_misiones, bruno_jefe):
    with pytest.raises(PermisoDenegadoError):
        servicio_misiones.listar_misiones(bruno_jefe)
