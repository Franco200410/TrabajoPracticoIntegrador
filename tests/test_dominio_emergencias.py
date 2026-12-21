import pytest
from datetime import datetime

from app.avisos.domain import Aviso, Reportante, Operador, TipoSituacion, Gravedad, DatoInvalidoError, JustificacionVaciaError
from app.comun.domain import TipoMisionIncompatibleError
from app.recursos.domain import (
    BaseOperativa,
    Personal,
    Competencia,
    VehiculoTransportePersonas,
    VehiculoRescate,
    Ambulancia,
    Equipamiento,
    CategoriaEquipo,
    EstadoRecurso,
    CondicionServicio,
    UnidadRespuesta,
    ResponsableRecursos,
    UnidadNoDisponibleError,
)
from app.emergencias.domain import (
    Emergencia,
    EstadoEmergencia,
    MisionRescate,
    MisionPendiente,
    MisionAsignada,
    MisionEnEjecucion,
    MisionFinalizada,
    MisionCancelada,
    ResultadoMision,
    Novedad,
    JefeUnidad,
    Supervisor,
    EmergenciaCerradaError,
    EmergenciaNoCerrableError,
    TransicionNoPermitidaError,
    JefeNoResponsableError,
    UnidadIgualError,
    RequisitosNoSatisfechosError,
    emergenciasAbiertasPorPrioridad,
)

REGISTRO = datetime(2026, 12, 1, 8, 0)
ACEPTACION = datetime(2026, 12, 1, 9, 0)
CREACION = datetime(2026, 12, 1, 9, 30)
ASIGNACION = datetime(2026, 12, 1, 10, 0)
INICIO = datetime(2026, 12, 1, 10, 30)
NOVEDAD = datetime(2026, 12, 1, 11, 0)
FIN = datetime(2026, 12, 1, 12, 0)
CIERRE = datetime(2026, 12, 1, 13, 0)

C = Competencia.CONDUCCION
E = Competencia.EVACUACION
R = Competencia.RESCATE
P = Competencia.PRIMEROS_AUXILIOS


def emergenciaDe(tipo, gravedad=Gravedad.MEDIA, identificador="E1", fecha=ACEPTACION):
    # Recorre el camino real: aviso registrado y aceptado por un operador
    reportante = Reportante("R1", "Ana")
    aviso = Aviso.registrar("A-" + identificador, "Ruta 8 km 40", tipo, gravedad,
                            "Situacion reportada", reportante, REGISTRO)
    return aviso.aceptar(Operador("O1", "Luis"), tipo, gravedad, fecha, identificador)

def armarUnidad(identificador, vehiculo, integrantes, equipos=()):
    # integrantes: lista de (nombre, competencias); el primero es el jefe
    personas = [Personal(identificador + "-" + nombre, nombre, competencias)
                for nombre, competencias in integrantes]
    return UnidadRespuesta(identificador, BaseOperativa("B-" + identificador, "Base Norte"),
                           personas[0], vehiculo, personas, equipos)

def jefeDe(unidad):
    return JefeUnidad("J-" + unidad.identificador, "Jefe " + unidad.identificador, unidad.jefe)

def misionEnEjecucion(emergencia, unidad):
    mision = emergencia.crear_mision_rescate("M1", "Rescatar personas", CREACION)
    mision.asignar(unidad, ASIGNACION)
    mision.iniciar(jefeDe(unidad), INICIO)
    return mision


@pytest.fixture
def operador():
    return Operador("O1", "Luis")

@pytest.fixture
def supervisor():
    return Supervisor("S1", "Sofia")

@pytest.fixture
def inundacion():
    return emergenciaDe(TipoSituacion.INUNDACION)

@pytest.fixture
def unidad_evacuacion():
    return armarUnidad("UE", VehiculoTransportePersonas("VE", 10), [("Ana", {C}), ("Beto", {E})])

@pytest.fixture
def unidad_rescate():
    return armarUnidad("UR", VehiculoRescate("VR"), [("Ana", {C}), ("Beto", {R}), ("Caro", {R})],
                       [Equipamiento("EQR", CategoriaEquipo.EQUIPO_RESCATE)])

@pytest.fixture
def otra_unidad_rescate():
    return armarUnidad("UR2", VehiculoRescate("VR2"), [("Dani", {C}), ("Eva", {R}), ("Fede", {R})],
                       [Equipamiento("EQR2", CategoriaEquipo.EQUIPO_RESCATE)])

@pytest.fixture
def unidad_sanitaria():
    return armarUnidad("US", Ambulancia("VA"), [("Gabi", {C}), ("Hugo", {P})],
                       [Equipamiento("EQS", CategoriaEquipo.EQUIPO_SANITARIO)])

#--------------------------------------  PV03 Priorizacion
def test_pv03_emergencias_abiertas_salen_por_gravedad_y_luego_por_antiguedad():
    media_tarde = emergenciaDe(TipoSituacion.INCENDIO, Gravedad.MEDIA, "E1", datetime(2026, 12, 1, 11, 0))
    baja = emergenciaDe(TipoSituacion.INCENDIO, Gravedad.BAJA, "E2", datetime(2026, 12, 1, 8, 0))
    alta = emergenciaDe(TipoSituacion.INCENDIO, Gravedad.ALTA, "E3", datetime(2026, 12, 1, 12, 0))
    media_temprana = emergenciaDe(TipoSituacion.INCENDIO, Gravedad.MEDIA, "E4", datetime(2026, 12, 1, 9, 0))
    orden = emergenciasAbiertasPorPrioridad([media_tarde, baja, alta, media_temprana])
    assert [e.identificador for e in orden] == ["E3", "E4", "E1", "E2"]

def test_pv03_las_emergencias_cerradas_no_se_listan(supervisor):
    abierta = emergenciaDe(TipoSituacion.INCENDIO, Gravedad.BAJA, "E1")
    cerrada = Emergencia.reconstituir("E2", "Calle 1", TipoSituacion.INCENDIO, Gravedad.ALTA, ACEPTACION,
                                      abierta.aviso_origen, EstadoEmergencia.CERRADA, (), CIERRE, supervisor)
    assert emergenciasAbiertasPorPrioridad([cerrada, abierta]) == (abierta,)

def test_pv03_gravedad_expone_su_prioridad():
    assert Gravedad.ALTA.prioridad() < Gravedad.MEDIA.prioridad() < Gravedad.BAJA.prioridad()

#--------------------------------------  PV04 Multiples misiones
def test_pv04_inundacion_con_evacuacion_rescate_y_asistencia(inundacion, operador):
    evacuacion = operador.crear_mision_evacuacion(inundacion, "M1", "Evacuar barrio", 8, CREACION)
    rescate = operador.crear_mision_rescate(inundacion, "M2", "Rescatar aislados", CREACION)
    asistencia = operador.crear_mision_asistencia(inundacion, "M3", "Atender heridos", CREACION)
    assert inundacion.misiones == (evacuacion, rescate, asistencia)
    for mision in inundacion.misiones:
        assert mision.emergencia is inundacion
        assert isinstance(mision.estado, MisionPendiente)
    assert evacuacion.cantidad_evacuados == 8

def test_pv04_cada_mision_conserva_su_propio_estado(inundacion, unidad_evacuacion):
    evacuacion = inundacion.crear_mision_evacuacion("M1", "Evacuar barrio", 8, CREACION)
    rescate = inundacion.crear_mision_rescate("M2", "Rescatar aislados", CREACION)
    evacuacion.asignar(unidad_evacuacion, ASIGNACION)
    assert isinstance(evacuacion.estado, MisionAsignada)
    assert isinstance(rescate.estado, MisionPendiente)

def test_pv04_se_admiten_dos_misiones_del_mismo_tipo(inundacion):
    inundacion.crear_mision_rescate("M1", "Rescate zona norte", CREACION)
    inundacion.crear_mision_rescate("M2", "Rescate zona sur", CREACION)
    assert len(inundacion.misiones) == 2

def test_pv04_datos_invalidos_no_agregan_la_mision(inundacion):
    with pytest.raises(DatoInvalidoError):
        inundacion.crear_mision_evacuacion("M1", "Evacuar", 0, CREACION)
    with pytest.raises(DatoInvalidoError):
        inundacion.crear_mision_rescate("M1", "  ", CREACION)
    inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    with pytest.raises(DatoInvalidoError):
        inundacion.crear_mision_rescate("M1", "Identificador repetido", CREACION)
    assert len(inundacion.misiones) == 1

#--------------------------------------  PV05 Compatibilidad situacion-mision
def test_pv05_accidente_vial_rechaza_evacuacion_y_acepta_rescate_y_asistencia(operador):
    accidente = emergenciaDe(TipoSituacion.ACCIDENTE_VIAL)
    with pytest.raises(TipoMisionIncompatibleError):
        operador.crear_mision_evacuacion(accidente, "M1", "Evacuar", 3, CREACION)
    assert accidente.misiones == ()
    operador.crear_mision_rescate(accidente, "M2", "Rescatar atrapados", CREACION)
    operador.crear_mision_asistencia(accidente, "M3", "Atender lesionados", CREACION)
    assert [m.identificador for m in accidente.misiones] == ["M2", "M3"]

def test_pv05_matriz_de_compatibilidad():
    TipoSituacion.INCENDIO.verificarMision("EVACUACION")
    TipoSituacion.INUNDACION.verificarMision("ASISTENCIA_SANITARIA")
    with pytest.raises(TipoMisionIncompatibleError):
        TipoSituacion.ACCIDENTE_VIAL.verificarMision("EVACUACION")

#--------------------------------------  PV06 Capacidad de transporte
def test_pv06_vehiculo_de_seis_plazas_no_evacua_ocho_personas(inundacion, operador):
    chica = armarUnidad("U6", VehiculoTransportePersonas("V6", 6), [("Ana", {C}), ("Beto", {E})])
    mision = inundacion.crear_mision_evacuacion("M1", "Evacuar barrio", 8, CREACION)
    with pytest.raises(RequisitosNoSatisfechosError) as error:
        operador.asignar_unidad(mision, chica, ASIGNACION)
    assert "capacidad" in str(error.value)
    assert isinstance(mision.estado, MisionPendiente)
    assert chica.compromiso_actual() == "Libre"

def test_pv06_unidad_con_capacidad_suficiente_y_personal_competente_se_acepta(inundacion, operador, unidad_evacuacion):
    mision = inundacion.crear_mision_evacuacion("M1", "Evacuar barrio", 8, CREACION)
    operador.asignar_unidad(mision, unidad_evacuacion, ASIGNACION)
    assert mision.unidad_asignada() is unidad_evacuacion
    assert unidad_evacuacion.compromiso_actual() == "Reservada"

#--------------------------------------  PV07 Competencias y cantidad de integrantes
def test_pv07_conductor_y_un_solo_rescatista_se_rechaza_y_luego_se_acepta(inundacion, operador):
    unidad = armarUnidad("U1", VehiculoRescate("V1"), [("Ana", {C}), ("Beto", {R})],
                         [Equipamiento("EQ1", CategoriaEquipo.EQUIPO_RESCATE)])
    mision = inundacion.crear_mision_rescate("M1", "Rescatar aislados", CREACION)
    with pytest.raises(RequisitosNoSatisfechosError):
        operador.asignar_unidad(mision, unidad, ASIGNACION)
    ResponsableRecursos("RR1", "Marta").agregar_integrante(unidad, Personal("U1-Caro", "Caro", {R}))
    operador.asignar_unidad(mision, unidad, ASIGNACION)
    assert mision.unidad_asignada() is unidad

def test_pv07_una_persona_con_dos_competencias_no_cuenta_como_dos(inundacion):
    unidad = armarUnidad("U1", VehiculoRescate("V1"), [("Ana", {C, R}), ("Beto", {R})],
                         [Equipamiento("EQ1", CategoriaEquipo.EQUIPO_RESCATE)])
    mision = inundacion.crear_mision_rescate("M1", "Rescatar aislados", CREACION)
    with pytest.raises(RequisitosNoSatisfechosError):
        mision.asignar(unidad, ASIGNACION)

def test_pv07_bruno_conduce_y_ana_y_carla_rescatan(inundacion):
    unidad = armarUnidad("U1", VehiculoRescate("V1"), [("Ana", {C, R}), ("Bruno", {C}), ("Carla", {R})],
                         [Equipamiento("EQ1", CategoriaEquipo.EQUIPO_RESCATE)])
    mision = inundacion.crear_mision_rescate("M1", "Rescatar aislados", CREACION)
    mision.asignar(unidad, ASIGNACION)
    assert isinstance(mision.estado, MisionAsignada)

#--------------------------------------  PV08 Compatibilidad de vehiculos
def test_pv08_asistencia_sanitaria_rechaza_transporte_de_personas(inundacion):
    unidad = armarUnidad("U1", VehiculoTransportePersonas("V1", 10), [("Ana", {C}), ("Beto", {P})],
                         [Equipamiento("EQ1", CategoriaEquipo.EQUIPO_SANITARIO)])
    mision = inundacion.crear_mision_asistencia("M1", "Atender heridos", CREACION)
    with pytest.raises(RequisitosNoSatisfechosError) as error:
        mision.asignar(unidad, ASIGNACION)
    assert error.value.motivos == ("Se requiere un vehiculo AMBULANCIA y la unidad tiene TRANSPORTE_PERSONAS",)
    assert isinstance(mision.estado, MisionPendiente)

def test_pv08_vehiculo_fuera_de_servicio_no_satisface_el_requisito(inundacion, unidad_sanitaria):
    unidad_sanitaria.vehiculo.cambiar_estado(EstadoRecurso.FUERA_DE_SERVICIO)
    mision = inundacion.crear_mision_asistencia("M1", "Atender heridos", CREACION)
    with pytest.raises(RequisitosNoSatisfechosError):
        mision.asignar(unidad_sanitaria, ASIGNACION)

def test_pv08_el_rechazo_informa_todos_los_motivos(inundacion):
    unidad = armarUnidad("U1", VehiculoTransportePersonas("V1", 10), [("Ana", {C})])
    mision = inundacion.crear_mision_rescate("M1", "Rescatar", CREACION)
    with pytest.raises(RequisitosNoSatisfechosError) as error:
        mision.asignar(unidad, ASIGNACION)
    assert len(error.value.motivos) == 3

#--------------------------------------  PV09 Equipamiento no operativo
def test_pv09_equipo_de_rescate_fuera_de_servicio_y_luego_restablecido(inundacion, unidad_rescate):
    equipo = list(unidad_rescate.equipamiento)[0]
    responsable = ResponsableRecursos("RR1", "Marta")
    responsable.cambiar_estado_recurso(equipo, EstadoRecurso.FUERA_DE_SERVICIO)
    mision = inundacion.crear_mision_rescate("M1", "Rescatar aislados", CREACION)
    with pytest.raises(RequisitosNoSatisfechosError):
        mision.asignar(unidad_rescate, ASIGNACION)
    responsable.cambiar_estado_recurso(equipo, EstadoRecurso.OPERATIVO)
    mision.asignar(unidad_rescate, ASIGNACION)
    assert mision.unidad_asignada() is unidad_rescate

#--------------------------------------  PV10 Exclusividad de asignacion
def test_pv10_unidad_asignada_no_recibe_otra_mision(inundacion, unidad_rescate):
    primera = inundacion.crear_mision_rescate("M1", "Rescate norte", CREACION)
    segunda = inundacion.crear_mision_rescate("M2", "Rescate sur", CREACION)
    primera.asignar(unidad_rescate, ASIGNACION)
    with pytest.raises(UnidadNoDisponibleError):
        segunda.asignar(unidad_rescate, ASIGNACION)
    assert primera.unidad_asignada() is unidad_rescate
    assert isinstance(segunda.estado, MisionPendiente)

def test_pv10_unidad_en_mantenimiento_no_recibe_asignaciones(inundacion, unidad_rescate):
    unidad_rescate.cambiar_condicion(CondicionServicio.MANTENIMIENTO)
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    with pytest.raises(UnidadNoDisponibleError):
        mision.asignar(unidad_rescate, ASIGNACION)
    assert isinstance(mision.estado, MisionPendiente)

def test_pv10_mision_asignada_no_admite_una_segunda_asignacion(inundacion, unidad_rescate, otra_unidad_rescate):
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    mision.asignar(unidad_rescate, ASIGNACION)
    with pytest.raises(TransicionNoPermitidaError):
        mision.asignar(otra_unidad_rescate, ASIGNACION)
    assert otra_unidad_rescate.compromiso_actual() == "Libre"

#--------------------------------------  PV11 Ejecucion de una mision
def test_pv11_inicio_novedad_y_finalizacion_liberan_la_unidad(inundacion, unidad_rescate):
    jefe = jefeDe(unidad_rescate)
    mision = inundacion.crear_mision_rescate("M1", "Rescatar aislados", CREACION)
    mision.asignar(unidad_rescate, ASIGNACION)
    assert unidad_rescate.compromiso_actual() == "Reservada"

    jefe.iniciar_mision(mision, INICIO)
    assert isinstance(mision.estado, MisionEnEjecucion)
    assert mision.estado.fecha_inicio == INICIO
    assert unidad_rescate.compromiso_actual() == "EnEjecucion"

    jefe.agregar_novedad(mision, "Se rescataron dos personas", NOVEDAD)
    assert mision.novedades == (Novedad(jefe.identificador, "Se rescataron dos personas", NOVEDAD),)
    assert isinstance(mision.estado, MisionEnEjecucion)

    jefe.finalizar_mision(mision, ResultadoMision.SATISFACTORIO, "Rescate de cuatro personas", FIN)
    assert isinstance(mision.estado, MisionFinalizada)
    assert mision.estado.unidad_id == "UR"
    assert mision.estado.tareas_realizadas == "Rescate de cuatro personas"
    assert mision.unidad_asignada() is None
    assert unidad_rescate.compromiso_actual() == "Libre"

def test_pv11_resultado_no_satisfactorio_tambien_finaliza_y_libera(inundacion, unidad_rescate):
    mision = misionEnEjecucion(inundacion, unidad_rescate)
    mision.finalizar(jefeDe(unidad_rescate), ResultadoMision.NO_SATISFACTORIO, "No se pudo acceder", FIN)
    assert isinstance(mision.estado, MisionFinalizada)
    assert not mision.fue_satisfactoria()
    assert unidad_rescate.compromiso_actual() == "Libre"

def test_pv11_finalizar_sin_tareas_o_con_resultado_invalido_no_cambia_nada(inundacion, unidad_rescate):
    mision = misionEnEjecucion(inundacion, unidad_rescate)
    jefe = jefeDe(unidad_rescate)
    with pytest.raises(DatoInvalidoError):
        mision.finalizar(jefe, ResultadoMision.SATISFACTORIO, "   ", FIN)
    with pytest.raises(DatoInvalidoError):
        mision.finalizar(jefe, "EXCELENTE", "Tareas", FIN)
    assert isinstance(mision.estado, MisionEnEjecucion)
    assert unidad_rescate.compromiso_actual() == "EnEjecucion"

def test_pv11_novedad_solo_durante_la_ejecucion(inundacion, unidad_rescate):
    jefe = jefeDe(unidad_rescate)
    mision = inundacion.crear_mision_rescate("M1", "Rescatar", CREACION)
    mision.asignar(unidad_rescate, ASIGNACION)
    with pytest.raises(TransicionNoPermitidaError):
        mision.agregar_novedad(jefe, "Antes de iniciar", NOVEDAD)
    mision.iniciar(jefe, INICIO)
    with pytest.raises(DatoInvalidoError):
        mision.agregar_novedad(jefe, "  ", NOVEDAD)
    assert mision.novedades == ()

def test_pv11_la_mision_finalizada_no_se_reabre(inundacion, unidad_rescate, operador):
    mision = misionEnEjecucion(inundacion, unidad_rescate)
    jefe = jefeDe(unidad_rescate)
    mision.finalizar(jefe, ResultadoMision.SATISFACTORIO, "Tareas", FIN)
    with pytest.raises(TransicionNoPermitidaError):
        mision.iniciar(jefe, FIN)
    with pytest.raises(TransicionNoPermitidaError):
        operador.cancelar_mision(mision, FIN)
    with pytest.raises(TransicionNoPermitidaError):
        mision.asignar(unidad_rescate, FIN)
    assert isinstance(mision.estado, MisionFinalizada)

#--------------------------------------  PV12 Restricciones de responsabilidad (parte de dominio)
def test_pv12_jefe_de_otra_unidad_no_puede_finalizar(inundacion, unidad_rescate, otra_unidad_rescate):
    mision = misionEnEjecucion(inundacion, unidad_rescate)
    ajeno = jefeDe(otra_unidad_rescate)
    with pytest.raises(JefeNoResponsableError):
        ajeno.finalizar_mision(mision, ResultadoMision.SATISFACTORIO, "Tareas", FIN)
    assert isinstance(mision.estado, MisionEnEjecucion)
    assert unidad_rescate.compromiso_actual() == "EnEjecucion"

def test_pv12_jefe_de_otra_unidad_no_puede_iniciar_ni_rechazar(inundacion, unidad_rescate, otra_unidad_rescate):
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    mision.asignar(unidad_rescate, ASIGNACION)
    ajeno = jefeDe(otra_unidad_rescate)
    with pytest.raises(JefeNoResponsableError):
        ajeno.iniciar_mision(mision, INICIO)
    with pytest.raises(JefeNoResponsableError):
        ajeno.rechazar_mision(mision, "No corresponde", INICIO)
    assert isinstance(mision.estado, MisionAsignada)

def test_pv12_el_operador_no_puede_iniciar_ni_finalizar_en_nombre_de_la_unidad(inundacion, unidad_rescate, operador):
    # Solo un JefeUnidad puede declarar el inicio o el fin de una mision
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    mision.asignar(unidad_rescate, ASIGNACION)
    with pytest.raises(DatoInvalidoError):
        mision.iniciar(operador, INICIO)
    with pytest.raises(DatoInvalidoError):
        mision.finalizar(operador, ResultadoMision.SATISFACTORIO, "Tareas", FIN)
    assert isinstance(mision.estado, MisionAsignada)

#--------------------------------------  PV13 Rechazo y reasignacion
def test_pv13_rechazo_justificado_vuelve_a_pendiente_y_se_asigna_a_otra(inundacion, unidad_rescate, otra_unidad_rescate, operador):
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    operador.asignar_unidad(mision, unidad_rescate, ASIGNACION)
    jefeDe(unidad_rescate).rechazar_mision(mision, "Camino cortado", INICIO)
    assert isinstance(mision.estado, MisionPendiente)
    assert unidad_rescate.compromiso_actual() == "Libre"
    operador.asignar_unidad(mision, otra_unidad_rescate, INICIO)
    assert mision.unidad_asignada() is otra_unidad_rescate

def test_pv13_rechazo_sin_justificacion_no_cambia_nada(inundacion, unidad_rescate):
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    mision.asignar(unidad_rescate, ASIGNACION)
    with pytest.raises(JustificacionVaciaError):
        mision.rechazar(jefeDe(unidad_rescate), "  ", INICIO)
    assert mision.unidad_asignada() is unidad_rescate
    assert unidad_rescate.compromiso_actual() == "Reservada"

def test_pv13_reasignacion_directa_libera_la_anterior_y_compromete_la_nueva(inundacion, unidad_rescate, otra_unidad_rescate, operador):
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    operador.asignar_unidad(mision, unidad_rescate, ASIGNACION)
    operador.reasignar_unidad(mision, otra_unidad_rescate, INICIO)
    assert mision.unidad_asignada() is otra_unidad_rescate
    assert unidad_rescate.compromiso_actual() == "Libre"
    assert otra_unidad_rescate.compromiso_actual() == "Reservada"

def test_pv13_reasignar_a_la_misma_unidad_se_rechaza(inundacion, unidad_rescate):
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    mision.asignar(unidad_rescate, ASIGNACION)
    with pytest.raises(UnidadIgualError):
        mision.reasignar(unidad_rescate, INICIO)
    assert mision.unidad_asignada() is unidad_rescate

def test_pv13_mision_pendiente_no_se_reasigna(inundacion, unidad_rescate):
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    with pytest.raises(TransicionNoPermitidaError):
        mision.reasignar(unidad_rescate, ASIGNACION)

def test_pv13_mision_en_ejecucion_no_se_reasigna_ni_se_rechaza(inundacion, unidad_rescate, otra_unidad_rescate):
    mision = misionEnEjecucion(inundacion, unidad_rescate)
    with pytest.raises(TransicionNoPermitidaError):
        mision.reasignar(otra_unidad_rescate, NOVEDAD)
    with pytest.raises(TransicionNoPermitidaError):
        mision.rechazar(jefeDe(unidad_rescate), "Ya no", NOVEDAD)
    assert mision.unidad_asignada() is unidad_rescate
    assert otra_unidad_rescate.compromiso_actual() == "Libre"

#--------------------------------------  PV15 Cancelacion
def test_pv15_cancelar_mision_asignada_libera_la_unidad_y_no_se_inicia(inundacion, unidad_rescate, operador):
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    operador.asignar_unidad(mision, unidad_rescate, ASIGNACION)
    operador.cancelar_mision(mision, INICIO)
    assert isinstance(mision.estado, MisionCancelada)
    assert mision.estado.fecha_cancelacion == INICIO
    assert unidad_rescate.compromiso_actual() == "Libre"
    with pytest.raises(TransicionNoPermitidaError):
        mision.iniciar(jefeDe(unidad_rescate), NOVEDAD)
    assert isinstance(mision.estado, MisionCancelada)

def test_pv15_cancelar_mision_pendiente(inundacion):
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    mision.cancelar(ASIGNACION)
    assert mision.esta_concluida()

def test_pv15_mision_en_ejecucion_no_se_cancela(inundacion, unidad_rescate):
    mision = misionEnEjecucion(inundacion, unidad_rescate)
    with pytest.raises(TransicionNoPermitidaError):
        mision.cancelar(NOVEDAD)
    assert isinstance(mision.estado, MisionEnEjecucion)

#--------------------------------------  PV16 Cierre de emergencia
def test_pv16_no_cierra_con_misiones_pendientes_asignadas_o_en_ejecucion(inundacion, unidad_rescate, supervisor):
    pendiente = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    with pytest.raises(EmergenciaNoCerrableError):
        supervisor.cerrar_emergencia(inundacion, CIERRE)
    pendiente.asignar(unidad_rescate, ASIGNACION)
    with pytest.raises(EmergenciaNoCerrableError):
        supervisor.cerrar_emergencia(inundacion, CIERRE)
    pendiente.iniciar(jefeDe(unidad_rescate), INICIO)
    with pytest.raises(EmergenciaNoCerrableError):
        supervisor.cerrar_emergencia(inundacion, CIERRE)
    assert inundacion.esta_abierta()

def test_pv16_no_cierra_sin_misiones(inundacion, supervisor):
    assert not inundacion.puede_cerrarse()
    with pytest.raises(EmergenciaNoCerrableError):
        supervisor.cerrar_emergencia(inundacion, CIERRE)
    assert inundacion.esta_abierta()

def test_pv16_no_cierra_si_todas_estan_canceladas(inundacion, supervisor):
    inundacion.crear_mision_rescate("M1", "Rescate", CREACION).cancelar(ASIGNACION)
    with pytest.raises(EmergenciaNoCerrableError):
        supervisor.cerrar_emergencia(inundacion, CIERRE)
    assert inundacion.esta_abierta()

def test_pv16_no_cierra_sin_resultado_satisfactorio_y_admite_nuevas_misiones(inundacion, unidad_rescate, supervisor):
    mision = misionEnEjecucion(inundacion, unidad_rescate)
    mision.finalizar(jefeDe(unidad_rescate), ResultadoMision.NO_SATISFACTORIO, "Sin acceso", FIN)
    with pytest.raises(EmergenciaNoCerrableError):
        supervisor.cerrar_emergencia(inundacion, CIERRE)
    assert inundacion.esta_abierta()
    inundacion.crear_mision_rescate("M2", "Segundo intento", FIN)
    assert len(inundacion.misiones) == 2

def test_pv16_cierra_con_una_satisfactoria_y_otra_cancelada(inundacion, unidad_rescate, supervisor):
    inundacion.crear_mision_evacuacion("M0", "Evacuar", 5, CREACION).cancelar(ASIGNACION)
    mision = misionEnEjecucion(inundacion, unidad_rescate)
    mision.finalizar(jefeDe(unidad_rescate), ResultadoMision.SATISFACTORIO, "Rescate completo", FIN)
    assert inundacion.puede_cerrarse()
    supervisor.cerrar_emergencia(inundacion, CIERRE)
    assert inundacion.estado == EstadoEmergencia.CERRADA
    assert inundacion.fecha_cierre == CIERRE
    assert inundacion.supervisor_cierre is supervisor

def test_pv16_emergencia_cerrada_no_admite_nuevas_misiones_ni_segundo_cierre(inundacion, unidad_rescate, supervisor):
    mision = misionEnEjecucion(inundacion, unidad_rescate)
    mision.finalizar(jefeDe(unidad_rescate), ResultadoMision.SATISFACTORIO, "Rescate completo", FIN)
    supervisor.cerrar_emergencia(inundacion, CIERRE)
    with pytest.raises(EmergenciaCerradaError):
        inundacion.crear_mision_rescate("M2", "Tarde", CIERRE)
    with pytest.raises(EmergenciaCerradaError):
        supervisor.cerrar_emergencia(inundacion, CIERRE)
    assert len(inundacion.misiones) == 1

#--------------------------------------  PV18 Consistencia ante errores
def test_pv18_reasignacion_a_unidad_no_apta_conserva_todo(inundacion, unidad_rescate, operador):
    no_apta = armarUnidad("U9", VehiculoRescate("V9"), [("Ivan", {C}), ("Juan", {R})])
    mision = inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    operador.asignar_unidad(mision, unidad_rescate, ASIGNACION)
    estadoAntes = mision.estado
    with pytest.raises(RequisitosNoSatisfechosError):
        operador.reasignar_unidad(mision, no_apta, INICIO)
    assert mision.estado is estadoAntes
    assert mision.unidad_asignada() is unidad_rescate
    assert unidad_rescate.compromiso_actual() == "Reservada"
    assert no_apta.compromiso_actual() == "Libre"

def test_pv18_reasignacion_a_unidad_comprometida_conserva_todo(inundacion, unidad_rescate, otra_unidad_rescate):
    primera = inundacion.crear_mision_rescate("M1", "Rescate norte", CREACION)
    segunda = inundacion.crear_mision_rescate("M2", "Rescate sur", CREACION)
    primera.asignar(unidad_rescate, ASIGNACION)
    segunda.asignar(otra_unidad_rescate, ASIGNACION)
    with pytest.raises(UnidadNoDisponibleError):
        primera.reasignar(otra_unidad_rescate, INICIO)
    assert primera.unidad_asignada() is unidad_rescate
    assert segunda.unidad_asignada() is otra_unidad_rescate

#--------------------------------------  Reconstitucion
def test_reconstituir_mision_asignada_vuelve_a_comprometer_la_unidad(unidad_rescate, supervisor):
    base = emergenciaDe(TipoSituacion.INCENDIO, Gravedad.ALTA, "E1")
    mision = MisionRescate("M1", "Rescate", CREACION, MisionAsignada(unidad_rescate))
    emergencia = Emergencia.reconstituir("E2", "Calle 1", TipoSituacion.INCENDIO, Gravedad.ALTA, ACEPTACION,
                                         base.aviso_origen, EstadoEmergencia.ABIERTA, (mision,), None, None)
    assert mision.emergencia is emergencia
    assert unidad_rescate.compromiso_actual() == "Reservada"

def test_reconstituir_emergencia_cerrada_exige_datos_de_cierre(inundacion):
    with pytest.raises(DatoInvalidoError):
        Emergencia.reconstituir("E2", "Calle 1", TipoSituacion.INCENDIO, Gravedad.ALTA, ACEPTACION,
                                inundacion.aviso_origen, EstadoEmergencia.CERRADA, (), None, None)

def test_misiones_de_la_emergencia_no_se_modifican_desde_afuera(inundacion):
    inundacion.crear_mision_rescate("M1", "Rescate", CREACION)
    with pytest.raises(AttributeError):
        inundacion.misiones.append(MisionRescate("M2", "Colada", CREACION))
    assert len(inundacion.misiones) == 1
