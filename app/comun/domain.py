from datetime import datetime
from enum import Enum


# Base de todos los errores de negocio del CRCE: quien llama puede capturar
# cualquier regla violada con un solo except, o una subclase para un caso puntual
class CrceError(Exception):
    pass

class DatoInvalidoError(CrceError):
    pass

class CatalogoInvalidoError(DatoInvalidoError):
    pass

class JustificacionVaciaError(CrceError):
    pass

class TipoMisionIncompatibleError(CrceError):
    pass


# Validaciones compartidas por todos los modulos del dominio
def validarTexto(valor, nombre):
    if not isinstance(valor, str) or valor.strip() == "":
        raise DatoInvalidoError(f"{nombre} no puede estar vacio")

def validarFecha(valor, nombre):
    if not isinstance(valor, datetime):
        raise DatoInvalidoError(f"{nombre} debe ser una fecha y hora")

def validarEnteroPositivo(valor, nombre):
    # bool hereda de int: se excluye para que True no cuente como 1
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise DatoInvalidoError(f"{nombre} debe ser un entero positivo")

def validarCatalogo(valor, catalogo, nombre):
    if not isinstance(valor, catalogo):
        raise CatalogoInvalidoError(f"{nombre} no pertenece al catalogo")

def validarJustificacion(valor, mensaje):
    # Vacia o compuesta solo por espacios cuenta como ausente
    if not isinstance(valor, str) or valor.strip() == "":
        raise JustificacionVaciaError(mensaje)
#--------------------------------------
class TipoSituacion(Enum):
    INUNDACION = "INUNDACION"
    INCENDIO = "INCENDIO"
    ACCIDENTE_VIAL = "ACCIDENTE_VIAL"

    def verificarMision(self, tipo_mision):
        # Matriz de compatibilidad del enunciado (seccion 6.4)
        if tipo_mision not in _MISIONES_ADMITIDAS[self]:
            raise TipoMisionIncompatibleError(
                f"Una situacion de {self.value} no admite misiones de {tipo_mision}")

class Gravedad(Enum):
    BAJA = "BAJA"
    MEDIA = "MEDIA"
    ALTA = "ALTA"

    def prioridad(self):
        # 1 es la mas urgente: ordenar en forma ascendente da Alta, Media, Baja
        return _PRIORIDADES[self]


# Datos de los catalogos: los consultan los metodos de cada enumeracion
_MISIONES_ADMITIDAS = {
    TipoSituacion.INUNDACION: ("EVACUACION", "RESCATE", "ASISTENCIA_SANITARIA"),
    TipoSituacion.INCENDIO: ("EVACUACION", "RESCATE", "ASISTENCIA_SANITARIA"),
    TipoSituacion.ACCIDENTE_VIAL: ("RESCATE", "ASISTENCIA_SANITARIA"),
}

_PRIORIDADES = {
    Gravedad.ALTA: 1,
    Gravedad.MEDIA: 2,
    Gravedad.BAJA: 3,
}
#--------------------------------------
