import pytest
from datetime import datetime

from app.avisos.domain import Aviso, Reportante, Operador, TipoSituacion, Gravedad, DatoInvalidoError, CatalogoInvalidoError
from app.recursos.domain import (
    BaseOperativa,
    Personal,
    Competencia,
    Vehiculo,
    VehiculoTransportePersonas,
    VehiculoRescate,
    Ambulancia,
    Equipamiento,
    CategoriaEquipo,
    EstadoRecurso,
    CondicionServicio,
    UnidadRespuesta,
    ResponsableRecursos,
    UnidadComprometidaError,
    RecursoYaAsignadoError,
    ComposicionInvalidaError,
)

REGISTRO = datetime(2026, 12, 1, 8, 0)
ACEPTACION = datetime(2026, 12, 1, 9, 0)
ASIGNACION = datetime(2026, 12, 1, 9, 30)

C = Competencia.CONDUCCION
E = Competencia.EVACUACION
R = Competencia.RESCATE
P = Competencia.PRIMEROS_AUXILIOS


@pytest.fixture
def base():
    return BaseOperativa("B1", "Base Norte")

@pytest.fixture
def responsable():
    return ResponsableRecursos("RR1", "Marta")

@pytest.fixture
def unidad(base):
    jefe = Personal("P1", "Ana", {C})
    evacuador = Personal("P2", "Beto", {E})
    return UnidadRespuesta("U1", base, jefe, VehiculoTransportePersonas("V1", 10), [evacuador])

def emergenciaInundacion():
    reportante = Reportante("R1", "Ana")
    aviso = Aviso.registrar("A1", "Ruta 8", TipoSituacion.INUNDACION, Gravedad.MEDIA,
                            "Agua en la calzada", reportante, REGISTRO)
    return aviso.aceptar(Operador("O1", "Luis"), TipoSituacion.INUNDACION, Gravedad.MEDIA, ACEPTACION, "E1")

def asignarEvacuacion(unidad):
    # Deja la unidad reservada por una mision de evacuacion apta
    emergencia = emergenciaInundacion()
    mision = emergencia.crear_mision_evacuacion("M1", "Evacuar barrio", 5, ASIGNACION)
    mision.asignar(unidad, ASIGNACION)
    return mision

#--------------------------------------  UN-01 Composicion minima
def test_un01_el_jefe_integra_la_dotacion_y_se_cuenta_una_vez(base):
    jefe = Personal("P1", "Ana", {C})
    unidad = UnidadRespuesta("U1", base, jefe, VehiculoRescate("V1"), [jefe])
    assert jefe in unidad.dotacion
    assert len(unidad.dotacion) == 1
    assert jefe.unidad is unidad

def test_un01_una_unidad_nueva_queda_habilitada_y_libre(unidad):
    assert unidad.esta_habilitada()
    assert unidad.condicion_servicio == CondicionServicio.HABILITADA
    assert unidad.compromiso_actual() == "Libre"

def test_un01_la_unidad_exige_base_jefe_y_vehiculo(base):
    jefe = Personal("P1", "Ana", {C})
    with pytest.raises(DatoInvalidoError):
        UnidadRespuesta("U1", "Base Norte", jefe, VehiculoRescate("V1"))
    with pytest.raises(DatoInvalidoError):
        UnidadRespuesta("U1", base, "Ana", VehiculoRescate("V1"))
    with pytest.raises(DatoInvalidoError):
        UnidadRespuesta("U1", base, jefe, None)

def test_un01_el_jefe_no_puede_retirarse(unidad):
    with pytest.raises(ComposicionInvalidaError):
        unidad.retirar_integrante(unidad.jefe)
    assert unidad.jefe in unidad.dotacion

#--------------------------------------  UN-02 Exclusividad de recursos
def test_un02_una_persona_no_integra_dos_unidades(base, unidad):
    beto = [p for p in unidad.dotacion if p.identificador == "P2"][0]
    with pytest.raises(RecursoYaAsignadoError):
        UnidadRespuesta("U2", base, beto, VehiculoRescate("V2"))
    otra = UnidadRespuesta("U2", base, Personal("P9", "Zoe", {C}), VehiculoRescate("V2"))
    with pytest.raises(RecursoYaAsignadoError):
        otra.agregar_integrante(beto)
    assert beto.unidad is unidad

def test_un02_un_vehiculo_no_integra_dos_unidades(base, unidad):
    with pytest.raises(RecursoYaAsignadoError):
        UnidadRespuesta("U2", base, Personal("P9", "Zoe", {C}), unidad.vehiculo)

def test_un02_un_equipo_no_integra_dos_unidades(base):
    equipo = Equipamiento("EQ1", CategoriaEquipo.EQUIPO_RESCATE)
    UnidadRespuesta("U1", base, Personal("P1", "Ana", {C}), VehiculoRescate("V1"), [], [equipo])
    with pytest.raises(RecursoYaAsignadoError):
        UnidadRespuesta("U2", base, Personal("P2", "Beto", {C}), VehiculoRescate("V2"), [], [equipo])

def test_un02_un_integrante_retirado_puede_sumarse_a_otra_unidad(base, unidad):
    beto = [p for p in unidad.dotacion if p.identificador == "P2"][0]
    unidad.retirar_integrante(beto)
    otra = UnidadRespuesta("U2", base, Personal("P9", "Zoe", {C}), VehiculoRescate("V2"))
    otra.agregar_integrante(beto)
    assert beto.unidad is otra
    assert beto not in unidad.dotacion

def test_un02_reemplazar_vehiculo_libera_el_anterior(unidad):
    anterior = unidad.vehiculo
    nuevo = VehiculoTransportePersonas("V2", 20)
    unidad.reemplazar_vehiculo(nuevo)
    assert unidad.vehiculo is nuevo
    assert nuevo.unidad is unidad
    assert anterior.unidad is None

def test_un02_rechazo_en_el_constructor_no_vincula_ningun_recurso(base, unidad):
    # Ana es libre, pero el vehiculo ya pertenece a U1: no debe quedar vinculada a medias
    libre = Personal("P7", "Ana", {C})
    with pytest.raises(RecursoYaAsignadoError):
        UnidadRespuesta("U2", base, libre, unidad.vehiculo)
    assert libre.unidad is None

#--------------------------------------  Colecciones protegidas
def test_dotacion_y_equipamiento_no_se_modifican_desde_afuera(unidad):
    with pytest.raises(AttributeError):
        unidad.dotacion.add(Personal("P9", "Colado", {R}))
    with pytest.raises(AttributeError):
        unidad.equipamiento.add(Equipamiento("EQ9", CategoriaEquipo.EQUIPO_RESCATE))
    with pytest.raises(AttributeError):
        unidad.dotacion = frozenset()
    assert len(unidad.dotacion) == 2

def test_competencias_no_se_modifican_desde_afuera():
    persona = Personal("P1", "Ana", {C})
    with pytest.raises(AttributeError):
        persona.competencias.add(R)
    assert not persona.tiene_competencia(R)

#--------------------------------------  Personal, vehiculos y equipamiento
def test_personal_exige_al_menos_una_competencia_del_catalogo():
    with pytest.raises(DatoInvalidoError):
        Personal("P1", "Ana", set())
    with pytest.raises(CatalogoInvalidoError):
        Personal("P1", "Ana", {"BUCEO"})

def test_personal_no_puede_quedar_sin_competencias():
    persona = Personal("P1", "Ana", {C})
    with pytest.raises(DatoInvalidoError):
        persona.quitar_competencia(C)
    persona.agregar_competencia(R)
    persona.quitar_competencia(C)
    assert persona.competencias == frozenset({R})

def test_vehiculo_es_abstracto():
    with pytest.raises(TypeError):
        Vehiculo("V1")

def test_vehiculos_responden_su_categoria():
    assert VehiculoTransportePersonas("V1", 6).categoria() == "TRANSPORTE_PERSONAS"
    assert VehiculoRescate("V2").categoria() == "RESCATE"
    assert Ambulancia("V3").categoria() == "AMBULANCIA"

def test_capacidad_de_transporte_debe_ser_entero_positivo():
    with pytest.raises(DatoInvalidoError):
        VehiculoTransportePersonas("V1", 0)
    with pytest.raises(DatoInvalidoError):
        VehiculoTransportePersonas("V1", True)

def test_solo_el_transporte_traslada_evacuados_y_sin_superar_su_capacidad():
    transporte = VehiculoTransportePersonas("V1", 6)
    assert transporte.puede_trasladar(6)
    assert not transporte.puede_trasladar(8)
    assert not VehiculoRescate("V2").puede_trasladar(1)

def test_equipo_fuera_de_servicio_no_cuenta_como_operativo(base):
    equipo = Equipamiento("EQ1", CategoriaEquipo.EQUIPO_RESCATE, EstadoRecurso.FUERA_DE_SERVICIO)
    unidad = UnidadRespuesta("U1", base, Personal("P1", "Ana", {C}), VehiculoRescate("V1"), [], [equipo])
    assert not unidad.tiene_equipo_operativo(CategoriaEquipo.EQUIPO_RESCATE)
    equipo.cambiar_estado(EstadoRecurso.OPERATIVO)
    assert unidad.tiene_equipo_operativo(CategoriaEquipo.EQUIPO_RESCATE)
    assert not unidad.tiene_equipo_operativo(CategoriaEquipo.EQUIPO_SANITARIO)

#--------------------------------------  Personas distintas por puesto (RE-04)
def test_re04_una_persona_con_dos_competencias_ocupa_un_solo_puesto(base):
    ana = Personal("P1", "Ana", {C, R})
    beto = Personal("P2", "Beto", {R})
    unidad = UnidadRespuesta("U1", base, ana, VehiculoRescate("V1"), [beto])
    assert not unidad.puede_cubrir_puestos((C, R, R))

def test_re04_ana_bruno_y_carla_cubren_conductor_y_dos_rescatistas(base):
    ana = Personal("P1", "Ana", {C, R})
    bruno = Personal("P2", "Bruno", {C})
    carla = Personal("P3", "Carla", {R})
    unidad = UnidadRespuesta("U1", base, ana, VehiculoRescate("V1"), [bruno, carla])
    assert unidad.puede_cubrir_puestos((C, R, R))

#--------------------------------------  PV14 Administracion de recursos
def test_pv14_incorporar_personal_a_unidad_libre_modifica_sus_capacidades(unidad, responsable):
    assert not unidad.puede_cubrir_puestos((C, P))
    responsable.agregar_integrante(unidad, Personal("P3", "Caro", {P}))
    assert unidad.puede_cubrir_puestos((C, P))

def test_pv14_incorporar_equipamiento_a_unidad_libre(unidad, responsable):
    responsable.agregar_equipamiento(unidad, Equipamiento("EQ1", CategoriaEquipo.EQUIPO_SANITARIO))
    assert unidad.tiene_equipo_operativo(CategoriaEquipo.EQUIPO_SANITARIO)

def test_pv14_unidad_asignada_rechaza_cambios_de_composicion(unidad, responsable):
    asignarEvacuacion(unidad)
    dotacionAntes = unidad.dotacion
    vehiculoAntes = unidad.vehiculo
    with pytest.raises(UnidadComprometidaError):
        responsable.agregar_integrante(unidad, Personal("P3", "Caro", {P}))
    with pytest.raises(UnidadComprometidaError):
        responsable.reemplazar_vehiculo(unidad, VehiculoTransportePersonas("V2", 20))
    with pytest.raises(UnidadComprometidaError):
        responsable.agregar_equipamiento(unidad, Equipamiento("EQ1", CategoriaEquipo.EQUIPO_SANITARIO))
    assert unidad.dotacion == dotacionAntes
    assert unidad.vehiculo is vehiculoAntes

def test_pv14_unidad_asignada_rechaza_cambio_de_condicion(unidad, responsable):
    asignarEvacuacion(unidad)
    with pytest.raises(UnidadComprometidaError):
        responsable.cambiar_condicion(unidad, CondicionServicio.MANTENIMIENTO)
    assert unidad.esta_habilitada()

def test_pv14_unidad_asignada_rechaza_cambios_en_sus_recursos(unidad, responsable):
    asignarEvacuacion(unidad)
    with pytest.raises(UnidadComprometidaError):
        responsable.cambiar_estado_recurso(unidad.vehiculo, EstadoRecurso.FUERA_DE_SERVICIO)
    with pytest.raises(UnidadComprometidaError):
        responsable.quitar_competencia(unidad.jefe, C)
    assert unidad.vehiculo.esta_operativo()
    assert unidad.jefe.tiene_competencia(C)

def test_pv14_la_unidad_liberada_vuelve_a_admitir_cambios(unidad, responsable):
    mision = asignarEvacuacion(unidad)
    mision.cancelar(ASIGNACION)
    responsable.cambiar_condicion(unidad, CondicionServicio.MANTENIMIENTO)
    assert unidad.condicion_servicio == CondicionServicio.MANTENIMIENTO

def test_cambiar_condicion_fuera_de_catalogo_se_rechaza(unidad, responsable):
    with pytest.raises(CatalogoInvalidoError):
        responsable.cambiar_condicion(unidad, "ROTA")
    assert unidad.esta_habilitada()
