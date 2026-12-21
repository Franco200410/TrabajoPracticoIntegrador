import pytest
from datetime import datetime

from app.comun.domain import DatoInvalidoError, CatalogoInvalidoError
from app.recursos.domain import BaseOperativa, Personal, Competencia, VehiculoRescate, UnidadRespuesta
from app.bitacora.domain import Bitacora, RegistroOperacion, ReferenciaRecurso, DetalleCambio, PerfilUsuario

ASIGNACION = datetime(2026, 12, 1, 10, 0)
REASIGNACION = datetime(2026, 12, 1, 10, 30)
FINALIZACION = datetime(2026, 12, 1, 12, 0)


def registroReasignacion(identificador="REG2"):
    # Una reasignacion identifica la unidad anterior y la nueva
    return RegistroOperacion(identificador, "O1", PerfilUsuario.OPERADOR, REASIGNACION, "REASIGNAR_MISION",
                             (ReferenciaRecurso("MISION", "M1"), ReferenciaRecurso("UNIDAD", "U1"),
                              ReferenciaRecurso("UNIDAD", "U2")),
                             (DetalleCambio("unidad", "U1", "U2"),),
                             "", "OK")

@pytest.fixture
def bitacora():
    bitacora = Bitacora()
    bitacora.agregar(RegistroOperacion("REG3", "J1", PerfilUsuario.JEFE_UNIDAD, FINALIZACION, "FINALIZAR_MISION",
                                       (ReferenciaRecurso("MISION", "M1"),),
                                       (DetalleCambio("estado", "EnEjecucion", "Finalizada"),),
                                       "", "SATISFACTORIO"))
    bitacora.agregar(RegistroOperacion("REG1", "O1", PerfilUsuario.OPERADOR, ASIGNACION, "ASIGNAR_MISION",
                                       (ReferenciaRecurso("MISION", "M1"), ReferenciaRecurso("UNIDAD", "U1")),
                                       (DetalleCambio("unidad", "", "U1"),),
                                       "", "OK"))
    bitacora.agregar(registroReasignacion())
    return bitacora

#--------------------------------------  AU-03 Contenido del registro
def test_registro_conserva_actor_fecha_operacion_recursos_y_cambios():
    registro = registroReasignacion()
    assert registro.actor_id == "O1"
    assert registro.perfil_actor == PerfilUsuario.OPERADOR
    assert registro.fecha_hora == REASIGNACION
    assert registro.operacion == "REASIGNAR_MISION"
    assert registro.cambios == (DetalleCambio("unidad", "U1", "U2"),)
    assert registro.afecta_a("U1") and registro.afecta_a("U2")

def test_registro_exige_datos_validos():
    with pytest.raises(CatalogoInvalidoError):
        RegistroOperacion("R1", "O1", "ADMIN", ASIGNACION, "ASIGNAR_MISION",
                          (ReferenciaRecurso("MISION", "M1"),), (), "", "OK")
    with pytest.raises(DatoInvalidoError):
        RegistroOperacion("R1", "O1", PerfilUsuario.OPERADOR, ASIGNACION, "ASIGNAR_MISION",
                          (), (), "", "OK")
    with pytest.raises(DatoInvalidoError):
        RegistroOperacion("R1", "O1", PerfilUsuario.OPERADOR, "ayer", "ASIGNAR_MISION",
                          (ReferenciaRecurso("MISION", "M1"),), (), "", "OK")

#--------------------------------------  Inmutabilidad y solo agregado
def test_registro_no_se_modifica_despues_de_creado():
    registro = registroReasignacion()
    with pytest.raises(AttributeError):
        registro.motivo = "cambiado"
    with pytest.raises(AttributeError):
        registro.cambios[0].valor_nuevo = "U9"

def test_bitacora_no_permite_tocar_sus_registros_desde_afuera(bitacora):
    with pytest.raises(AttributeError):
        bitacora.registros.append(registroReasignacion("REG9"))
    with pytest.raises(AttributeError):
        bitacora.registros = ()
    assert len(bitacora.registros) == 3

def test_bitacora_rechaza_registro_duplicado(bitacora):
    with pytest.raises(DatoInvalidoError):
        bitacora.agregar(registroReasignacion("REG2"))
    assert len(bitacora.registros) == 3

#--------------------------------------  Consultas
def test_consultar_por_recurso_devuelve_orden_cronologico(bitacora):
    registros = bitacora.consultar(recurso_id="M1")
    assert [r.identificador for r in registros] == ["REG1", "REG2", "REG3"]

def test_consultar_por_operacion_y_por_intervalo(bitacora):
    assert [r.identificador for r in bitacora.consultar(operacion="REASIGNAR_MISION")] == ["REG2"]
    assert [r.identificador for r in bitacora.consultar(desde=REASIGNACION)] == ["REG2", "REG3"]
    assert [r.identificador for r in bitacora.consultar(recurso_id="U2", hasta=REASIGNACION)] == ["REG2"]

#--------------------------------------  PV17 Historial independiente de la composicion actual
def test_pv17_cambiar_la_unidad_despues_no_altera_el_historial(bitacora):
    jefe = Personal("P1", "Ana", {Competencia.CONDUCCION})
    unidad = UnidadRespuesta("U2", BaseOperativa("B1", "Base Norte"), jefe, VehiculoRescate("V2"))
    antes = bitacora.consultar(recurso_id="U2")
    unidad.agregar_integrante(Personal("P2", "Beto", {Competencia.RESCATE}))
    unidad.reemplazar_vehiculo(VehiculoRescate("V3"))
    assert bitacora.consultar(recurso_id="U2") == antes
    assert antes[0].cambios == (DetalleCambio("unidad", "U1", "U2"),)
