import pytest

from app.avisos.schemas import AvisoCrearSchema, AceptacionSchema
from app.comun.domain import TipoSituacion, Gravedad, JustificacionVaciaError
from app.comun.errores import PermisoDenegadoError, NoEncontradoError
from app.emergencias.domain import (
    RequisitosNoSatisfechosError,
    TransicionNoPermitidaError,
    JefeNoResponsableError,
    UnidadIgualError,
    ResultadoMision,
)
from app.emergencias.schemas import (
    MisionCrearSchema,
    AsignacionSchema,
    RechazoSchema,
    NovedadCrearSchema,
    FinalizacionSchema,
)
from app.recursos.domain import UnidadNoDisponibleError, UnidadComprometidaError, EstadoRecurso, CondicionServicio
from app.recursos.schemas import IntegranteSchema, CondicionSchema, EstadoRecursoSchema


def emergenciaInundacion(servicio_avisos, reportante, operador):
    aviso = servicio_avisos.registrar_aviso(reportante, AvisoCrearSchema(
        ubicacion="Barrio Costanero", tipo=TipoSituacion.INUNDACION, gravedad_estimada=Gravedad.ALTA,
        descripcion="Agua en las viviendas"))
    aceptado = servicio_avisos.aceptar_aviso(operador, aviso.identificador, AceptacionSchema(
        tipo_confirmado=TipoSituacion.INUNDACION, gravedad_confirmada=Gravedad.ALTA))
    return aceptado.evaluacion.emergencia_id

def crearMision(servicio_emergencias, operador, emergencia_id, tipo, cantidad=None):
    mision = servicio_emergencias.crear_mision(operador, emergencia_id, MisionCrearSchema(
        tipo_mision=tipo, objetivo=f"Mision de {tipo}", cantidad_evacuados=cantidad))
    return mision.identificador

def compromiso(repositorios, unidad_id):
    # Se relee la unidad: el compromiso se deriva de la mision activa guardada
    return repositorios.recursos.obtener_unidad(unidad_id).compromiso_actual()

def asignar(servicio_misiones, operador, mision_id, unidad_id):
    return servicio_misiones.asignar_unidad(operador, mision_id, AsignacionSchema(unidad_id=unidad_id))

def operaciones(repositorios, recurso_id=None):
    return [registro.operacion for registro in repositorios.bitacora.consultar(recurso_id)]


@pytest.fixture
def emergencia(servicio_avisos, ana, luis):
    return emergenciaInundacion(servicio_avisos, ana, luis)

#--------------------------------------  PV06 Capacidad de transporte
def test_pv06_transporte_chico_se_rechaza_sin_dejar_cambios(servicio_emergencias, servicio_misiones,
                                                            repositorios, emergencia, luis):
    mision = crearMision(servicio_emergencias, luis, emergencia, "EVACUACION", 8)
    with pytest.raises(RequisitosNoSatisfechosError) as error:
        asignar(servicio_misiones, luis, mision, "U3")
    assert any("capacidad" in motivo for motivo in error.value.motivos)
    assert servicio_misiones.obtener_mision(luis, mision).estado == "Pendiente"
    assert compromiso(repositorios, "U3") == "Libre"
    assert "ASIGNAR_MISION" not in operaciones(repositorios)

def test_pv06_transporte_grande_se_asigna_y_queda_registrado(servicio_emergencias, servicio_misiones,
                                                             repositorios, emergencia, luis):
    mision = crearMision(servicio_emergencias, luis, emergencia, "EVACUACION", 8)
    asignada = asignar(servicio_misiones, luis, mision, "U4")
    assert asignada.estado == "Asignada"
    assert servicio_misiones.obtener_mision(luis, mision).unidad_id == "U4"
    assert compromiso(repositorios, "U4") == "Reservada"
    registro = repositorios.bitacora.consultar(operacion="ASIGNAR_MISION")[0]
    assert [(c.atributo, c.valor_anterior, c.valor_nuevo) for c in registro.cambios][1] == ("unidad", "", "U4")

#--------------------------------------  PV10 Exclusividad
def test_pv10_unidad_reservada_no_recibe_otra_mision(servicio_emergencias, servicio_misiones, repositorios,
                                                     emergencia, luis):
    primera = crearMision(servicio_emergencias, luis, emergencia, "EVACUACION", 5)
    segunda = crearMision(servicio_emergencias, luis, emergencia, "EVACUACION", 5)
    asignar(servicio_misiones, luis, primera, "U4")
    with pytest.raises(UnidadNoDisponibleError):
        asignar(servicio_misiones, luis, segunda, "U4")
    assert servicio_misiones.obtener_mision(luis, primera).unidad_id == "U4"
    assert servicio_misiones.obtener_mision(luis, segunda).estado == "Pendiente"

def test_pv10_la_exclusividad_vale_entre_emergencias(servicio_avisos, servicio_emergencias, servicio_misiones,
                                                     emergencia, ana, luis):
    otra = emergenciaInundacion(servicio_avisos, ana, luis)
    asignar(servicio_misiones, luis, crearMision(servicio_emergencias, luis, emergencia, "RESCATE"), "U1")
    with pytest.raises(UnidadNoDisponibleError):
        asignar(servicio_misiones, luis, crearMision(servicio_emergencias, luis, otra, "RESCATE"), "U1")

#--------------------------------------  PV07, PV08 y PV09 Requisitos
def test_pv07_u2_necesita_un_segundo_rescatista(servicio_emergencias, servicio_misiones, servicio_recursos,
                                                emergencia, luis, marta):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    with pytest.raises(RequisitosNoSatisfechosError):
        asignar(servicio_misiones, luis, mision, "U2")
    servicio_recursos.agregar_integrante(marta, "U2", IntegranteSchema(personal_id="P8"))
    assert asignar(servicio_misiones, luis, mision, "U2").unidad_id == "U2"

def test_pv08_asistencia_sanitaria_exige_ambulancia(servicio_emergencias, servicio_misiones, emergencia, luis):
    mision = crearMision(servicio_emergencias, luis, emergencia, "ASISTENCIA_SANITARIA")
    with pytest.raises(RequisitosNoSatisfechosError) as error:
        asignar(servicio_misiones, luis, mision, "U6")
    assert error.value.motivos == ("Se requiere un vehiculo AMBULANCIA y la unidad tiene TRANSPORTE_PERSONAS",)
    assert asignar(servicio_misiones, luis, mision, "U5").unidad_id == "U5"

def test_pv09_equipo_fuera_de_servicio_y_luego_restablecido(servicio_emergencias, servicio_misiones,
                                                            servicio_recursos, emergencia, luis, marta):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    servicio_recursos.cambiar_estado_equipamiento(marta, "EQ1", EstadoRecursoSchema(estado=EstadoRecurso.FUERA_DE_SERVICIO))
    with pytest.raises(RequisitosNoSatisfechosError):
        asignar(servicio_misiones, luis, mision, "U1")
    servicio_recursos.cambiar_estado_equipamiento(marta, "EQ1", EstadoRecursoSchema(estado=EstadoRecurso.OPERATIVO))
    assert asignar(servicio_misiones, luis, mision, "U1").unidad_id == "U1"

#--------------------------------------  PV11 Ejecucion por el jefe
def test_pv11_inicio_novedad_y_finalizacion(servicio_emergencias, servicio_misiones, repositorios,
                                            emergencia, luis, bruno_jefe):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    assert [m.identificador for m in servicio_misiones.listar_misiones_de_mi_unidad(bruno_jefe)] == [mision]

    servicio_misiones.iniciar_mision(bruno_jefe, mision)
    assert compromiso(repositorios, "U1") == "EnEjecucion"
    servicio_misiones.registrar_novedad(bruno_jefe, mision, NovedadCrearSchema(texto="Dos personas rescatadas"))
    finalizada = servicio_misiones.finalizar_mision(bruno_jefe, mision, FinalizacionSchema(
        resultado=ResultadoMision.SATISFACTORIO, tareas_realizadas="Rescate de cinco vecinos"))

    assert finalizada.estado == "Finalizada"
    detalle = servicio_misiones.obtener_mision(luis, mision)
    assert detalle.resultado == "SATISFACTORIO"
    assert [n.texto for n in detalle.novedades] == ["Dos personas rescatadas"]
    assert detalle.unidad_id == "U1"
    assert compromiso(repositorios, "U1") == "Libre"
    assert servicio_misiones.listar_misiones_de_mi_unidad(bruno_jefe) == []
    assert operaciones(repositorios, mision)[-3:] == ["INICIAR_MISION", "REGISTRAR_NOVEDAD", "FINALIZAR_MISION"]

def test_pv11_el_operador_no_inicia_misiones(servicio_emergencias, servicio_misiones, emergencia, luis):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    with pytest.raises(PermisoDenegadoError):
        servicio_misiones.iniciar_mision(luis, mision)

#--------------------------------------  PV12 Responsabilidad del jefe
def test_pv12_jefe_de_otra_unidad_no_inicia_ni_finaliza(servicio_emergencias, servicio_misiones, emergencia,
                                                        luis, bruno_jefe, dani_jefe):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    with pytest.raises(JefeNoResponsableError):
        servicio_misiones.iniciar_mision(dani_jefe, mision)
    servicio_misiones.iniciar_mision(bruno_jefe, mision)
    with pytest.raises(JefeNoResponsableError):
        servicio_misiones.finalizar_mision(dani_jefe, mision, FinalizacionSchema(
            resultado=ResultadoMision.SATISFACTORIO, tareas_realizadas="Tareas"))
    assert servicio_misiones.obtener_mision(luis, mision).estado == "EnEjecucion"

def test_pv12_un_jefe_no_ve_misiones_de_otra_unidad(servicio_emergencias, servicio_misiones, emergencia,
                                                    luis, bruno_jefe, dani_jefe):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    assert servicio_misiones.obtener_mision(bruno_jefe, mision).unidad_id == "U1"
    assert servicio_misiones.obtener_mision(dani_jefe, mision) is None

#--------------------------------------  PV13 Rechazo y reasignacion
def test_pv13_rechazo_justificado_libera_la_unidad(servicio_emergencias, servicio_misiones, repositorios,
                                                   emergencia, luis, bruno_jefe):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    rechazada = servicio_misiones.rechazar_mision(bruno_jefe, mision, RechazoSchema(justificacion="Camino cortado"))
    assert rechazada.estado == "Pendiente"
    assert compromiso(repositorios, "U1") == "Libre"
    assert repositorios.bitacora.consultar(operacion="RECHAZAR_MISION")[0].motivo == "Camino cortado"

def test_pv13_rechazo_sin_justificacion_no_cambia_nada(servicio_emergencias, servicio_misiones, repositorios,
                                                       emergencia, luis, bruno_jefe):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    with pytest.raises(JustificacionVaciaError):
        servicio_misiones.rechazar_mision(bruno_jefe, mision, RechazoSchema(justificacion="  "))
    assert servicio_misiones.obtener_mision(luis, mision).estado == "Asignada"
    assert compromiso(repositorios, "U1") == "Reservada"

def test_pv13_reasignacion_directa_registra_ambas_unidades(servicio_emergencias, servicio_misiones,
                                                           servicio_recursos, repositorios, emergencia, luis, marta):
    servicio_recursos.agregar_integrante(marta, "U2", IntegranteSchema(personal_id="P8"))
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    reasignada = servicio_misiones.reasignar_unidad(luis, mision, AsignacionSchema(unidad_id="U2"))
    assert reasignada.unidad_id == "U2"
    assert compromiso(repositorios, "U1") == "Libre"
    assert compromiso(repositorios, "U2") == "Reservada"
    registro = repositorios.bitacora.consultar(operacion="REASIGNAR_MISION")[0]
    assert [(c.atributo, c.valor_anterior, c.valor_nuevo) for c in registro.cambios] == [("unidad", "U1", "U2")]

def test_pv13_reasignar_a_la_misma_unidad(servicio_emergencias, servicio_misiones, emergencia, luis):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    with pytest.raises(UnidadIgualError):
        servicio_misiones.reasignar_unidad(luis, mision, AsignacionSchema(unidad_id="U1"))

#--------------------------------------  PV14 Unidad comprometida
def test_pv14_unidad_reservada_no_admite_cambios_administrativos(servicio_emergencias, servicio_misiones,
                                                                 servicio_recursos, repositorios,
                                                                 emergencia, luis, marta):
    asignar(servicio_misiones, luis, crearMision(servicio_emergencias, luis, emergencia, "RESCATE"), "U1")
    with pytest.raises(UnidadComprometidaError):
        servicio_recursos.cambiar_condicion(marta, "U1", CondicionSchema(condicion=CondicionServicio.MANTENIMIENTO))
    with pytest.raises(UnidadComprometidaError):
        servicio_recursos.retirar_integrante(marta, "U1", "P2")
    with pytest.raises(UnidadComprometidaError):
        servicio_recursos.cambiar_estado_equipamiento(marta, "EQ1", EstadoRecursoSchema(estado=EstadoRecurso.FUERA_DE_SERVICIO))
    unidad = repositorios.recursos.obtener_unidad("U1")
    assert unidad.esta_habilitada()
    assert "P2" in [p.identificador for p in unidad.dotacion]

#--------------------------------------  PV15 Cancelacion
def test_pv15_cancelar_mision_asignada_libera_la_unidad(servicio_emergencias, servicio_misiones, repositorios,
                                                        emergencia, luis, bruno_jefe):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    servicio_misiones.cancelar_mision(luis, mision)
    assert compromiso(repositorios, "U1") == "Libre"
    with pytest.raises(TransicionNoPermitidaError):
        servicio_misiones.iniciar_mision(bruno_jefe, mision)

def test_pv15_mision_en_ejecucion_no_se_cancela(servicio_emergencias, servicio_misiones, emergencia, luis, bruno_jefe):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    servicio_misiones.iniciar_mision(bruno_jefe, mision)
    with pytest.raises(TransicionNoPermitidaError):
        servicio_misiones.cancelar_mision(luis, mision)

#--------------------------------------  PV18 Consistencia ante errores
def test_pv18_reasignacion_a_unidad_no_apta_conserva_todo(servicio_emergencias, servicio_misiones, repositorios,
                                                          emergencia, luis):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    asignar(servicio_misiones, luis, mision, "U1")
    with pytest.raises(RequisitosNoSatisfechosError):
        servicio_misiones.reasignar_unidad(luis, mision, AsignacionSchema(unidad_id="U3"))
    assert servicio_misiones.obtener_mision(luis, mision).unidad_id == "U1"
    assert compromiso(repositorios, "U1") == "Reservada"
    assert compromiso(repositorios, "U3") == "Libre"
    assert "REASIGNAR_MISION" not in operaciones(repositorios)

def test_asignar_unidad_inexistente(servicio_emergencias, servicio_misiones, emergencia, luis):
    mision = crearMision(servicio_emergencias, luis, emergencia, "RESCATE")
    with pytest.raises(NoEncontradoError):
        asignar(servicio_misiones, luis, mision, "U99")
