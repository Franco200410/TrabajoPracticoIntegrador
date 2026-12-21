import pytest

from app.bitacora.domain import PerfilUsuario
from app.comun.domain import DatoInvalidoError, CatalogoInvalidoError
from app.comun.errores import PermisoDenegadoError, NoEncontradoError
from app.identidad.domain import Usuario
from app.recursos.domain import (
    Competencia,
    CondicionServicio,
    RecursoYaAsignadoError,
    ComposicionInvalidaError,
)
from app.recursos.schemas import (
    PersonalCrearSchema,
    VehiculoCrearSchema,
    UnidadCrearSchema,
    IntegranteSchema,
    VehiculoAsignarSchema,
    CondicionSchema,
    CompetenciaSchema,
)


def operaciones(repositorios, recurso_id=None):
    return [registro.operacion for registro in repositorios.bitacora.consultar(recurso_id)]

def unidadDe(repositorios, recurso):
    # Se relee el recurso para comprobar a que unidad quedo vinculado
    if recurso.unidad is None:
        return None
    return recurso.unidad.identificador

#--------------------------------------  Consultas
def test_el_operador_ve_las_unidades_de_demo_libres(servicio_recursos, luis):
    unidades = servicio_recursos.listar_unidades(luis)
    assert [u.identificador for u in unidades] == ["U1", "U2", "U3", "U4", "U5", "U6"]
    assert {u.compromiso for u in unidades} == {"Libre"}
    assert {u.condicion_servicio for u in unidades} == {CondicionServicio.HABILITADA}

def test_un_reportante_no_consulta_unidades(servicio_recursos, ana):
    with pytest.raises(PermisoDenegadoError):
        servicio_recursos.listar_unidades(ana)

def test_el_jefe_consulta_su_unidad(servicio_recursos, bruno_jefe):
    unidad = servicio_recursos.obtener_mi_unidad(bruno_jefe)
    assert unidad.identificador == "U1"
    assert unidad.jefe_id == "P1"

def test_un_jefe_sin_unidad_no_tiene_vista(servicio_recursos):
    sin_unidad = Usuario("J9", "Sin unidad", PerfilUsuario.JEFE_UNIDAD, "P99")
    with pytest.raises(PermisoDenegadoError):
        servicio_recursos.obtener_mi_unidad(sin_unidad)

#--------------------------------------  CU-19 Catalogo
def test_registrar_personal_y_agregar_competencia(servicio_recursos, repositorios, marta):
    nuevo = servicio_recursos.registrar_personal(marta, PersonalCrearSchema(nombre="Olga",
                                                                            competencias=[Competencia.RESCATE]))
    servicio_recursos.agregar_competencia(marta, nuevo.identificador,
                                          CompetenciaSchema(competencia=Competencia.CONDUCCION))
    guardado = repositorios.recursos.obtener_personal(nuevo.identificador)
    assert guardado.competencias == frozenset({Competencia.RESCATE, Competencia.CONDUCCION})
    assert unidadDe(repositorios, guardado) is None
    assert operaciones(repositorios, nuevo.identificador) == ["REGISTRAR_PERSONAL", "AGREGAR_COMPETENCIA"]

def test_transporte_sin_capacidad_y_categoria_desconocida(servicio_recursos, marta):
    with pytest.raises(DatoInvalidoError):
        servicio_recursos.registrar_vehiculo(marta, VehiculoCrearSchema(categoria="TRANSPORTE_PERSONAS"))
    with pytest.raises(CatalogoInvalidoError):
        servicio_recursos.registrar_vehiculo(marta, VehiculoCrearSchema(categoria="HELICOPTERO"))

def test_crear_unidad_con_recursos_libres(servicio_recursos, repositorios, marta):
    jefe = servicio_recursos.registrar_personal(marta, PersonalCrearSchema(nombre="Olga",
                                                                           competencias=[Competencia.CONDUCCION]))
    unidad = servicio_recursos.crear_unidad(marta, UnidadCrearSchema(
        base_id="B1", jefe_id=jefe.identificador, vehiculo_id="V7", dotacion_ids=["P8"], equipamiento_ids=["EQ7"]))
    guardada = repositorios.recursos.obtener_unidad(unidad.identificador)
    assert {p.identificador for p in guardada.dotacion} == {jefe.identificador, "P8"}
    assert guardada.vehiculo.identificador == "V7"
    assert unidadDe(repositorios, repositorios.recursos.obtener_vehiculo("V7")) == unidad.identificador
    assert guardada.compromiso_actual() == "Libre"

def test_crear_unidad_con_un_vehiculo_ocupado(servicio_recursos, repositorios, marta):
    with pytest.raises(RecursoYaAsignadoError):
        servicio_recursos.crear_unidad(marta, UnidadCrearSchema(base_id="B1", jefe_id="P8", vehiculo_id="V1"))
    assert unidadDe(repositorios, repositorios.recursos.obtener_personal("P8")) is None

#--------------------------------------  CU-17 Composicion
def test_agregar_integrante_libre(servicio_recursos, repositorios, marta):
    servicio_recursos.agregar_integrante(marta, "U2", IntegranteSchema(personal_id="P8"))
    assert unidadDe(repositorios, repositorios.recursos.obtener_personal("P8")) == "U2"
    assert "P8" in [p.identificador for p in repositorios.recursos.obtener_unidad("U2").dotacion]
    assert operaciones(repositorios, "P8") == ["AGREGAR_INTEGRANTE"]

def test_un_integrante_de_otra_unidad_se_rechaza(servicio_recursos, repositorios, marta):
    with pytest.raises(RecursoYaAsignadoError):
        servicio_recursos.agregar_integrante(marta, "U2", IntegranteSchema(personal_id="P2"))
    assert unidadDe(repositorios, repositorios.recursos.obtener_personal("P2")) == "U1"

def test_el_jefe_no_se_retira(servicio_recursos, marta):
    with pytest.raises(ComposicionInvalidaError):
        servicio_recursos.retirar_integrante(marta, "U1", "P1")

def test_retirar_integrante_lo_deja_libre(servicio_recursos, repositorios, marta):
    servicio_recursos.retirar_integrante(marta, "U1", "P3")
    assert unidadDe(repositorios, repositorios.recursos.obtener_personal("P3")) is None
    assert "P3" not in [p.identificador for p in repositorios.recursos.obtener_unidad("U1").dotacion]

def test_reemplazar_vehiculo_libera_el_anterior(servicio_recursos, repositorios, marta):
    unidad = servicio_recursos.reemplazar_vehiculo(marta, "U1", VehiculoAsignarSchema(vehiculo_id="V7"))
    assert unidad.vehiculo.identificador == "V7"
    assert unidadDe(repositorios, repositorios.recursos.obtener_vehiculo("V1")) is None
    assert unidadDe(repositorios, repositorios.recursos.obtener_vehiculo("V7")) == "U1"
    registro = repositorios.bitacora.consultar(operacion="REEMPLAZAR_VEHICULO")[0]
    assert [(c.valor_anterior, c.valor_nuevo) for c in registro.cambios] == [("V1", "V7")]

#--------------------------------------  CU-18 Condicion de servicio
def test_cambiar_condicion_de_unidad_libre(servicio_recursos, repositorios, marta):
    servicio_recursos.cambiar_condicion(marta, "U3", CondicionSchema(condicion=CondicionServicio.MANTENIMIENTO))
    assert repositorios.recursos.obtener_unidad("U3").condicion_servicio == CondicionServicio.MANTENIMIENTO
    registro = repositorios.bitacora.consultar(operacion="CAMBIAR_CONDICION_UNIDAD")[0]
    assert [(c.valor_anterior, c.valor_nuevo) for c in registro.cambios] == [("HABILITADA", "MANTENIMIENTO")]

#--------------------------------------  Autorizacion
def test_el_operador_no_modifica_recursos(servicio_recursos, luis):
    with pytest.raises(PermisoDenegadoError):
        servicio_recursos.agregar_integrante(luis, "U2", IntegranteSchema(personal_id="P8"))

def test_modificar_una_unidad_inexistente(servicio_recursos, marta):
    with pytest.raises(NoEncontradoError):
        servicio_recursos.agregar_integrante(marta, "U99", IntegranteSchema(personal_id="P8"))
