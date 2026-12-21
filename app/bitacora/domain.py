from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from app.comun.domain import DatoInvalidoError, validarTexto, validarFecha, validarCatalogo


class PerfilUsuario(Enum):
    REPORTANTE = "REPORTANTE"
    OPERADOR = "OPERADOR"
    JEFE_UNIDAD = "JEFE_UNIDAD"
    RESPONSABLE_RECURSOS = "RESPONSABLE_RECURSOS"
    SUPERVISOR = "SUPERVISOR"
#--------------------------------------
@dataclass(frozen=True)
class ReferenciaRecurso:
    tipo: str
    identificador: str

    def __post_init__(self):
        validarTexto(self.tipo, "El tipo de recurso")
        validarTexto(self.identificador, "El identificador del recurso")

@dataclass(frozen=True)
class DetalleCambio:
    atributo: str
    valor_anterior: str
    valor_nuevo: str

    def __post_init__(self):
        validarTexto(self.atributo, "El atributo")
        # Un alta no tiene valor anterior y una baja no tiene valor nuevo: se admite texto vacio
        if not isinstance(self.valor_anterior, str) or not isinstance(self.valor_nuevo, str):
            raise DatoInvalidoError("Los valores del cambio deben ser texto")
#--------------------------------------
@dataclass(frozen=True)
class RegistroOperacion:
    identificador: str
    actor_id: str
    perfil_actor: PerfilUsuario
    fecha_hora: datetime
    operacion: str
    recursos: tuple
    cambios: tuple
    motivo: str
    resultado: str

    def __post_init__(self):
        validarTexto(self.identificador, "El identificador del registro")
        validarTexto(self.actor_id, "El actor")
        validarCatalogo(self.perfil_actor, PerfilUsuario, "El perfil del actor")
        validarFecha(self.fecha_hora, "La fecha y hora")
        validarTexto(self.operacion, "La operacion")
        validarTexto(self.resultado, "El resultado")
        # Se exigen tuplas: ni el registro ni sus colecciones cambian despues de creado
        if not isinstance(self.recursos, tuple) or len(self.recursos) == 0:
            raise DatoInvalidoError("El registro debe identificar al menos un recurso afectado")
        for recurso in self.recursos:
            if not isinstance(recurso, ReferenciaRecurso):
                raise DatoInvalidoError("Los recursos deben ser objetos ReferenciaRecurso")
        if not isinstance(self.cambios, tuple):
            raise DatoInvalidoError("Los cambios deben informarse en una tupla")
        for cambio in self.cambios:
            if not isinstance(cambio, DetalleCambio):
                raise DatoInvalidoError("Los cambios deben ser objetos DetalleCambio")
        # El motivo puede estar vacio: no toda operacion lleva justificacion
        if not isinstance(self.motivo, str):
            raise DatoInvalidoError("El motivo debe ser texto")

    def afecta_a(self, recurso_id):
        for recurso in self.recursos:
            if recurso.identificador == recurso_id:
                return True
        return False
#--------------------------------------
class Bitacora:
    def __init__(self, registros=()):
        registros = tuple(registros)
        identificadores = []
        for registro in registros:
            if not isinstance(registro, RegistroOperacion):
                raise DatoInvalidoError("La bitacora solo admite registros de operacion")
            if registro.identificador in identificadores:
                raise DatoInvalidoError(f"Registro duplicado: {registro.identificador}")
            identificadores.append(registro.identificador)
        self._registros = registros

    @property
    def registros(self):
        return self._registros

    def agregar(self, registro):
        # Solo agregado: la bitacora no ofrece metodos para modificar ni eliminar registros
        if not isinstance(registro, RegistroOperacion):
            raise DatoInvalidoError("La bitacora solo admite registros de operacion")
        for existente in self._registros:
            if existente.identificador == registro.identificador:
                raise DatoInvalidoError(f"Registro duplicado: {registro.identificador}")
        self._registros = self._registros + (registro,)

    def consultar(self, recurso_id=None, operacion=None, desde=None, hasta=None):
        # Cada filtro es opcional; el resultado sale en orden cronologico
        encontrados = []
        for registro in self._registros:
            if recurso_id is not None and not registro.afecta_a(recurso_id):
                continue
            if operacion is not None and registro.operacion != operacion:
                continue
            if desde is not None and registro.fecha_hora < desde:
                continue
            if hasta is not None and registro.fecha_hora > hasta:
                continue
            encontrados.append(registro)
        return tuple(sorted(encontrados, key=lambda registro: registro.fecha_hora))
#--------------------------------------
