import pytest
from datetime import datetime

from app.avisos.service import ServicioAvisos
from app.bitacora.domain import PerfilUsuario
from app.bitacora.service import ServicioBitacora, ServicioHistorial
from app.emergencias.service import ServicioEmergencias, ServicioMisiones
from app.identidad.domain import Usuario
from app.identidad.service import ServicioIdentidad
from app.internal.carga_inicial import cargarRecursosDemo, cargarCuentasDemo
from app.internal.seguridad import HasheadorContrasenas
from app.internal.repositorios import crearRepositoriosEnMemoria
from app.recursos.service import ServicioRecursos

# Fixtures compartidas por los tests de services: repositorios en memoria, sin MongoDB

CLAVE_DEMO = "clave-de-prueba"


class RelojFijo:
    # Reemplaza al Reloj real para que las fechas de los tests sean predecibles
    def __init__(self, momento):
        self._momento = momento

    def ahora(self):
        return self._momento

    def avanzar_a(self, momento):
        self._momento = momento


class GeneradorSecuencial:
    # Reemplaza al generador real: AV-1, EM-2, ...
    def __init__(self):
        self._contador = 0

    def nuevo(self, prefijo):
        self._contador += 1
        return f"{prefijo}-{self._contador}"


@pytest.fixture
def repositorios():
    # Cada test arranca con las unidades de demo (U1 a U6) y los recursos libres (P8, V7, EQ7)
    repositorios = crearRepositoriosEnMemoria()
    cargarRecursosDemo(repositorios.recursos)
    return repositorios

@pytest.fixture
def reloj():
    return RelojFijo(datetime(2026, 12, 1, 9, 0))

@pytest.fixture
def ids():
    return GeneradorSecuencial()

@pytest.fixture
def servicio_avisos(repositorios, reloj, ids):
    bitacora = ServicioBitacora(repositorios.bitacora, ids)
    return ServicioAvisos(repositorios.avisos, repositorios.emergencias, bitacora, reloj, ids)

@pytest.fixture
def servicio_emergencias(repositorios, reloj, ids):
    bitacora = ServicioBitacora(repositorios.bitacora, ids)
    return ServicioEmergencias(repositorios.emergencias, repositorios.avisos, bitacora, reloj, ids)

@pytest.fixture
def servicio_misiones(repositorios, reloj, ids):
    bitacora = ServicioBitacora(repositorios.bitacora, ids)
    return ServicioMisiones(repositorios.emergencias, repositorios.recursos, bitacora, reloj)

@pytest.fixture
def servicio_recursos(repositorios, reloj, ids):
    bitacora = ServicioBitacora(repositorios.bitacora, ids)
    return ServicioRecursos(repositorios.recursos, bitacora, reloj, ids)

@pytest.fixture
def hasheador():
    # Pocas iteraciones: los tests verifican el mecanismo, no la demora del hash
    return HasheadorContrasenas(iteraciones=1000)

@pytest.fixture
def servicio_identidad(repositorios, hasheador, reloj):
    cargarCuentasDemo(repositorios.cuentas, hasheador, CLAVE_DEMO)
    return ServicioIdentidad(repositorios.cuentas, repositorios.sesiones, hasheador, reloj)

@pytest.fixture
def servicio_historial(repositorios):
    return ServicioHistorial(repositorios.bitacora, repositorios.recursos)

@pytest.fixture
def ana():
    return Usuario("R1", "Ana", PerfilUsuario.REPORTANTE)

@pytest.fixture
def beto():
    return Usuario("R2", "Beto", PerfilUsuario.REPORTANTE)

@pytest.fixture
def luis():
    return Usuario("O1", "Luis", PerfilUsuario.OPERADOR)

@pytest.fixture
def sofia():
    return Usuario("S1", "Sofia", PerfilUsuario.SUPERVISOR)

@pytest.fixture
def marta():
    return Usuario("RR1", "Marta", PerfilUsuario.RESPONSABLE_RECURSOS)

@pytest.fixture
def bruno_jefe():
    # Jefe de la unidad U1
    return Usuario("J1", "Bruno", PerfilUsuario.JEFE_UNIDAD, "P1")

@pytest.fixture
def dani_jefe():
    # Jefe de la unidad U2
    return Usuario("J2", "Dani", PerfilUsuario.JEFE_UNIDAD, "P4")
