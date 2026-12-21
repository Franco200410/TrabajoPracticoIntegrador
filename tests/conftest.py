import pytest
from datetime import datetime

from app.avisos.service import ServicioAvisos
from app.bitacora.domain import PerfilUsuario
from app.bitacora.service import ServicioBitacora
from app.emergencias.service import ServicioEmergencias
from app.identidad.domain import Usuario
from app.internal.repositorios import crearRepositoriosEnMemoria

# Fixtures compartidas por los tests de services: repositorios en memoria, sin MongoDB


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
    return crearRepositoriosEnMemoria()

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
def bruno_jefe():
    return Usuario("J1", "Bruno", PerfilUsuario.JEFE_UNIDAD, "P1")
