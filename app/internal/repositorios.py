from app.identidad.repository import (
    RepositorioCuentasEnMemoria,
    RepositorioCuentasMongo,
    RepositorioSesionesEnMemoria,
    RepositorioSesionesMongo,
)
from app.avisos.repository import RepositorioAvisosEnMemoria, RepositorioAvisosMongo
from app.emergencias.repository import RepositorioEmergenciasEnMemoria, RepositorioEmergenciasMongo
from app.recursos.repository import RepositorioRecursosEnMemoria, RepositorioRecursosMongo
from app.bitacora.repository import RepositorioBitacoraEnMemoria, RepositorioBitacoraMongo


class Repositorios:
    # Agrupa los repositorios que se inyectan en los services
    def __init__(self, cuentas, sesiones, avisos, emergencias, recursos, bitacora):
        self._cuentas = cuentas
        self._sesiones = sesiones
        self._avisos = avisos
        self._emergencias = emergencias
        self._recursos = recursos
        self._bitacora = bitacora

    @property
    def cuentas(self):
        return self._cuentas

    @property
    def sesiones(self):
        return self._sesiones

    @property
    def avisos(self):
        return self._avisos

    @property
    def emergencias(self):
        return self._emergencias

    @property
    def recursos(self):
        return self._recursos

    @property
    def bitacora(self):
        return self._bitacora


def crearRepositoriosEnMemoria():
    # Mismos contratos, sin base: para los tests de services y para correr la API sin Docker.
    # Se crean una sola vez y se comparten, porque los datos viven en estos objetos
    return Repositorios(RepositorioCuentasEnMemoria(), RepositorioSesionesEnMemoria(), RepositorioAvisosEnMemoria(),
                        RepositorioEmergenciasEnMemoria(), RepositorioRecursosEnMemoria(),
                        RepositorioBitacoraEnMemoria())

def crearRepositoriosMongo(database):
    # Se crean por solicitud: cada juego trae su propio mapa de identidad (ver RepositorioRecursosMongo)
    avisos = RepositorioAvisosMongo(database)
    recursos = RepositorioRecursosMongo(database)
    emergencias = RepositorioEmergenciasMongo(database, avisos, recursos)
    recursos.vincular_emergencias(emergencias)
    return Repositorios(RepositorioCuentasMongo(database), RepositorioSesionesMongo(database), avisos,
                        emergencias, recursos, RepositorioBitacoraMongo(database))

def crearIndicesMongo(database):
    # Se llama una vez al arrancar la API; create_index no duplica un indice que ya existe
    repositorios = crearRepositoriosMongo(database)
    repositorios.sesiones.crear_indices()
    repositorios.avisos.crear_indices()
    repositorios.emergencias.crear_indices()
    repositorios.recursos.crear_indices()
    repositorios.bitacora.crear_indices()
