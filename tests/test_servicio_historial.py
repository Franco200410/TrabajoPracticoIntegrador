import pytest
from datetime import datetime, timezone, timedelta

from app.avisos.schemas import AvisoCrearSchema, AceptacionSchema
from app.comun.domain import TipoSituacion, Gravedad, DatoInvalidoError
from app.comun.errores import PermisoDenegadoError
from app.emergencias.domain import ResultadoMision
from app.emergencias.schemas import MisionCrearSchema, AsignacionSchema, NovedadCrearSchema, FinalizacionSchema
from app.recursos.schemas import IntegranteSchema

INICIO = datetime(2026, 12, 1, 9, 0)


def operaciones(registros):
    return [registro.operacion for registro in registros]

def momento(minutos):
    return INICIO + timedelta(minutes=minutos)


@pytest.fixture
def escenario(servicio_avisos, servicio_emergencias, servicio_misiones, reloj, ana, luis, bruno_jefe):
    # PV17: una emergencia con creacion de misiones, asignacion, reasignacion y finalizacion.
    # El reloj avanza un minuto por paso para poder filtrar por intervalo
    reloj.avanzar_a(momento(0))
    aviso = servicio_avisos.registrar_aviso(ana, AvisoCrearSchema(
        ubicacion="Barrio Ribera", tipo=TipoSituacion.INUNDACION, gravedad_estimada=Gravedad.ALTA,
        descripcion="Agua en las viviendas"))
    reloj.avanzar_a(momento(1))
    emergencia = servicio_avisos.aceptar_aviso(luis, aviso.identificador, AceptacionSchema(
        tipo_confirmado=TipoSituacion.INUNDACION, gravedad_confirmada=Gravedad.ALTA)).evaluacion.emergencia_id
    reloj.avanzar_a(momento(2))
    evacuacion = servicio_emergencias.crear_mision(luis, emergencia, MisionCrearSchema(
        tipo_mision="EVACUACION", objetivo="Evacuar vecinos", cantidad_evacuados=4)).identificador
    reloj.avanzar_a(momento(3))
    servicio_misiones.asignar_unidad(luis, evacuacion, AsignacionSchema(unidad_id="U3"))
    reloj.avanzar_a(momento(4))
    servicio_misiones.reasignar_unidad(luis, evacuacion, AsignacionSchema(unidad_id="U4"))
    reloj.avanzar_a(momento(5))
    servicio_misiones.cancelar_mision(luis, evacuacion)
    reloj.avanzar_a(momento(6))
    rescate = servicio_emergencias.crear_mision(luis, emergencia, MisionCrearSchema(
        tipo_mision="RESCATE", objetivo="Rescatar vecinos")).identificador
    reloj.avanzar_a(momento(7))
    servicio_misiones.asignar_unidad(luis, rescate, AsignacionSchema(unidad_id="U1"))
    reloj.avanzar_a(momento(8))
    servicio_misiones.iniciar_mision(bruno_jefe, rescate)
    reloj.avanzar_a(momento(9))
    servicio_misiones.registrar_novedad(bruno_jefe, rescate, NovedadCrearSchema(texto="Dos personas rescatadas"))
    reloj.avanzar_a(momento(10))
    servicio_misiones.finalizar_mision(bruno_jefe, rescate, FinalizacionSchema(
        resultado=ResultadoMision.SATISFACTORIO, tareas_realizadas="Rescate de cinco vecinos"))
    return {"aviso": aviso.identificador, "emergencia": emergencia, "evacuacion": evacuacion, "rescate": rescate}

#--------------------------------------  PV17 Historial de una emergencia
def test_pv17_historial_completo_de_la_emergencia(servicio_historial, escenario, sofia):
    registros = servicio_historial.consultar(sofia, recurso_id=escenario["emergencia"])
    assert operaciones(registros) == ["ACEPTAR_AVISO", "CREAR_EMERGENCIA", "CREAR_MISION", "ASIGNAR_MISION",
                                      "REASIGNAR_MISION", "CANCELAR_MISION", "CREAR_MISION", "ASIGNAR_MISION",
                                      "INICIAR_MISION", "REGISTRAR_NOVEDAD", "FINALIZAR_MISION"]
    for registro in registros:
        assert registro.actor_id != ""
        assert registro.resultado == "OK"
        assert len(registro.recursos) > 0

def test_pv17_la_reasignacion_conserva_unidad_anterior_y_nueva(servicio_historial, escenario, sofia):
    registro = servicio_historial.consultar(sofia, recurso_id=escenario["evacuacion"], operacion="REASIGNAR_MISION")[0]
    assert registro.actor_id == "O1"
    assert [(c.atributo, c.valor_anterior, c.valor_nuevo) for c in registro.cambios] == [("unidad", "U3", "U4")]
    unidades = [r.identificador for r in registro.recursos if r.tipo == "UNIDAD"]
    assert unidades == ["U3", "U4"]

def test_pv17_cambiar_la_composicion_no_altera_el_historial(servicio_historial, servicio_recursos, escenario,
                                                            sofia, marta):
    antes = servicio_historial.consultar(sofia, recurso_id=escenario["emergencia"])
    servicio_recursos.agregar_integrante(marta, "U4", IntegranteSchema(personal_id="P8"))
    servicio_recursos.retirar_integrante(marta, "U1", "P3")
    assert servicio_historial.consultar(sofia, recurso_id=escenario["emergencia"]) == antes

def test_la_finalizacion_registra_el_resultado(servicio_historial, escenario, sofia):
    registro = servicio_historial.consultar(sofia, recurso_id=escenario["rescate"], operacion="FINALIZAR_MISION")[0]
    assert ("resultado", "", "SATISFACTORIO") in [(c.atributo, c.valor_anterior, c.valor_nuevo)
                                                  for c in registro.cambios]

#--------------------------------------  Filtros
def test_filtro_por_intervalo(servicio_historial, escenario, sofia):
    registros = servicio_historial.consultar(sofia, recurso_id=escenario["emergencia"],
                                             desde=momento(3), hasta=momento(5))
    assert operaciones(registros) == ["ASIGNAR_MISION", "REASIGNAR_MISION", "CANCELAR_MISION"]

def test_fechas_con_zona_horaria(servicio_historial, escenario, sofia):
    # 06:03 en Argentina (UTC-3) son las 09:03 UTC
    argentina = timezone(timedelta(hours=-3))
    registros = servicio_historial.consultar(sofia, recurso_id=escenario["emergencia"],
                                             desde=datetime(2026, 12, 1, 6, 3, tzinfo=argentina),
                                             hasta=datetime(2026, 12, 1, 6, 3, tzinfo=argentina))
    assert operaciones(registros) == ["ASIGNAR_MISION"]

def test_filtro_por_operacion_sin_distinguir_mayusculas(servicio_historial, escenario, sofia):
    registros = servicio_historial.consultar(sofia, operacion=" asignar_mision ")
    assert operaciones(registros) == ["ASIGNAR_MISION", "ASIGNAR_MISION"]

def test_intervalo_invertido(servicio_historial, sofia):
    with pytest.raises(DatoInvalidoError):
        servicio_historial.consultar(sofia, desde=momento(5), hasta=momento(1))

#--------------------------------------  Alcance por perfil
def test_el_operador_no_ve_la_administracion_de_recursos(servicio_historial, servicio_recursos, escenario,
                                                         luis, marta):
    servicio_recursos.agregar_integrante(marta, "U4", IntegranteSchema(personal_id="P8"))
    assert servicio_historial.consultar(luis, operacion="AGREGAR_INTEGRANTE") == []
    registros = servicio_historial.consultar(luis)
    assert "REGISTRAR_AVISO" in operaciones(registros)
    assert "AGREGAR_INTEGRANTE" not in operaciones(registros)

def test_el_jefe_ve_las_actuaciones_de_su_unidad(servicio_historial, escenario, bruno_jefe):
    registros = servicio_historial.consultar(bruno_jefe)
    assert operaciones(registros) == ["ASIGNAR_MISION", "INICIAR_MISION", "REGISTRAR_NOVEDAD", "FINALIZAR_MISION"]

def test_un_jefe_no_ve_actuaciones_de_otra_unidad(servicio_historial, escenario, dani_jefe):
    assert servicio_historial.consultar(dani_jefe, recurso_id=escenario["rescate"]) == []

def test_perfiles_sin_acceso_al_historial(servicio_historial, ana, marta):
    with pytest.raises(PermisoDenegadoError):
        servicio_historial.consultar(ana)
    with pytest.raises(PermisoDenegadoError):
        servicio_historial.consultar(marta)
