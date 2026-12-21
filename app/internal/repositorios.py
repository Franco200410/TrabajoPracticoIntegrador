from app.identidad.repository import RepositorioCuentasEnMemoria, RepositorioCuentasMongo
from app.avisos.repository import RepositorioAvisosEnMemoria, RepositorioAvisosMongo
from app.emergencias.repository import RepositorioEmergenciasEnMemoria, RepositorioEmergenciasMongo
from app.bitacora.repository import RepositorioBitacoraEnMemoria, RepositorioBitacoraMongo


class Repositorios:
    # Agrupa los repositorios que se crean al arrancar la API y se inyectan en los services
    def __init__(self, cuentas, avisos, emergencias, bitacora):
        self._cuentas = cuentas
        self._avisos = avisos
        self._emergencias = emergencias
        self._bitacora = bitacora

    @property
    def cuentas(self):
        return self._cuentas

    @property
    def avisos(self):
        return self._avisos

    @property
    def emergencias(self):
        return self._emergencias

    @property
    def bitacora(self):
        return self._bitacora


def crearRepositoriosEnMemoria():
    # Mismos contratos, sin base: para los tests de services y para correr la API sin Docker
    return Repositorios(RepositorioCuentasEnMemoria(), RepositorioAvisosEnMemoria(),
                        RepositorioEmergenciasEnMemoria(), RepositorioBitacoraEnMemoria())

def crearRepositoriosMongo(database):
    avisos = RepositorioAvisosMongo(database)
    emergencias = RepositorioEmergenciasMongo(database, avisos)
    bitacora = RepositorioBitacoraMongo(database)
    avisos.crear_indices()
    emergencias.crear_indices()
    bitacora.crear_indices()
    return Repositorios(RepositorioCuentasMongo(database), avisos, emergencias, bitacora)
