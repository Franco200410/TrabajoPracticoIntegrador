from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class DatoInvalidoError(Exception):
    pass

class AvisoNoPendienteError(Exception):
    pass

class JustificacionVaciaError(Exception):
    pass

class ReportanteNoAutorizadoError(Exception):
    pass


def _validarTexto(valor, nombre):
    if not isinstance(valor, str) or valor.strip() == "":
        raise DatoInvalidoError(f"{nombre} no puede estar vacio")

def _validarFecha(valor, nombre):
    if not isinstance(valor, datetime):
        raise DatoInvalidoError(f"{nombre} debe ser una fecha y hora")
#--------------------------------------
class TipoSituacion(Enum):
    INUNDACION = "INUNDACION"
    INCENDIO = "INCENDIO"
    ACCIDENTE_VIAL = "ACCIDENTE_VIAL"

class Gravedad(Enum):
    BAJA = "BAJA"
    MEDIA = "MEDIA"
    ALTA = "ALTA"
#--------------------------------------
@dataclass(frozen=True)
class Nota:
    autor: str
    texto: str
    fecha_hora: datetime

    def __post_init__(self):
        _validarTexto(self.autor, "El autor")
        _validarTexto(self.texto, "El texto")
        _validarFecha(self.fecha_hora, "La fecha y hora")
#--------------------------------------
class EstadoAviso(ABC):
    nombre = None

    @abstractmethod
    def agregar_nota(self, aviso, autor, texto, fecha_hora):
        pass

    @abstractmethod
    def descartar(self, aviso, operador, justificacion, fecha_hora):
        pass

class Pendiente(EstadoAviso):
    nombre = "Pendiente"

    def agregar_nota(self, aviso, autor, texto, fecha_hora):
        nota = Nota(autor, texto, fecha_hora)
        aviso._incorporar_nota(nota)

    def descartar(self, aviso, operador, justificacion, fecha_hora):
        # El Descartado se construye (y valida) antes de tocar el aviso
        descartado = Descartado(operador.identificador, justificacion, fecha_hora)
        aviso._cambiar_estado(descartado)

class Descartado(EstadoAviso):
    nombre = "Descartado"

    def __init__(self, operador, justificacion, fecha_hora):
        _validarTexto(operador, "El operador")
        if not isinstance(justificacion, str) or justificacion.strip() == "":
            raise JustificacionVaciaError("El descarte exige una justificacion")
        _validarFecha(fecha_hora, "La fecha y hora")
        self._operador = operador
        self._justificacion = justificacion
        self._fecha_hora = fecha_hora

    @property
    def operador(self):
        return self._operador

    @property
    def justificacion(self):
        return self._justificacion

    @property
    def fecha_hora(self):
        return self._fecha_hora

    def agregar_nota(self, aviso, autor, texto, fecha_hora):
        raise AvisoNoPendienteError("El aviso descartado no admite notas")

    def descartar(self, aviso, operador, justificacion, fecha_hora):
        raise AvisoNoPendienteError("El aviso ya se encuentra descartado")

class Aceptado(EstadoAviso):
    nombre = "Aceptado"

    def agregar_nota(self, aviso, autor, texto, fecha_hora):
        raise AvisoNoPendienteError("El aviso aceptado no admite notas")

    def descartar(self, aviso, operador, justificacion, fecha_hora):
        raise AvisoNoPendienteError("El aviso aceptado no puede descartarse")
#--------------------------------------
class Aviso:
    def __init__(self, identificador, ubicacion, tipo, gravedad_estimada,
                 descripcion, reportante, fecha_registro, estado, notas):
        _validarTexto(identificador, "El identificador")
        _validarTexto(ubicacion, "La ubicacion")
        _validarTexto(descripcion, "La descripcion")
        _validarFecha(fecha_registro, "La fecha de registro")
        if not isinstance(tipo, TipoSituacion):
            raise DatoInvalidoError("El tipo de situacion no pertenece al catalogo")
        if not isinstance(gravedad_estimada, Gravedad):
            raise DatoInvalidoError("La gravedad no pertenece al catalogo")
        if not isinstance(reportante, Reportante):
            raise DatoInvalidoError("Debe ingresar un reportante")
        if not isinstance(estado, EstadoAviso):
            raise DatoInvalidoError("Debe ingresar un estado de aviso")
        notas = tuple(notas)


        self._identificador = identificador
        self._ubicacion = ubicacion
        self._tipo = tipo
        self._gravedad_estimada = gravedad_estimada
        self._descripcion = descripcion
        self._reportante = reportante
        self._fecha_registro = fecha_registro
        self._estado = estado
        self._notas = notas

    @staticmethod
    def registrar(identificador, ubicacion, tipo, gravedad_estimada,
                  descripcion, reportante, fecha_registro):
        return Aviso(identificador, ubicacion, tipo, gravedad_estimada,
                     descripcion, reportante, fecha_registro, Pendiente(), ())

    @staticmethod
    def reconstituir(identificador, ubicacion, tipo, gravedad_estimada,
                     descripcion, reportante, fecha_registro, estado, notas):
        return Aviso(identificador, ubicacion, tipo, gravedad_estimada,
                     descripcion, reportante, fecha_registro, estado, notas)

    @property
    def identificador(self):
        return self._identificador

    @property
    def ubicacion(self):
        return self._ubicacion

    @property
    def tipo(self):
        return self._tipo

    @property
    def gravedad_estimada(self):
        return self._gravedad_estimada

    @property
    def descripcion(self):
        return self._descripcion

    @property
    def reportante(self):
        return self._reportante

    @property
    def fecha_registro(self):
        return self._fecha_registro

    @property
    def estado(self):
        return self._estado

    @property
    def notas(self):
        return self._notas

    def agregar_nota(self, autor, texto, fecha_hora):
        self._estado.agregar_nota(self, autor, texto, fecha_hora)

    def descartar(self, operador, justificacion, fecha_hora):
        if not isinstance(operador, Operador):
            raise DatoInvalidoError("Debe ingresar un operador")
        self._estado.descartar(self, operador, justificacion, fecha_hora)

    def esta_pendiente(self):
        return isinstance(self._estado, Pendiente)

    # Uso interno: solo los estados llaman a estos metodos, despues de validar
    def _incorporar_nota(self, nota):
        self._notas = self._notas + (nota,)

    def _cambiar_estado(self, estado):
        self._estado = estado
#--------------------------------------
class Reportante:
    def __init__(self, identificador, nombre):
        _validarTexto(identificador, "El identificador")
        _validarTexto(nombre, "El nombre")
        self._identificador = identificador
        self._nombre = nombre

    @property
    def identificador(self):
        return self._identificador

    @property
    def nombre(self):
        return self._nombre

    def agregar_nota(self, aviso, texto, fecha_hora):
        if not isinstance(aviso, Aviso):
            raise DatoInvalidoError("Debe ingresar un aviso")
        if aviso.reportante.identificador != self._identificador:
            raise ReportanteNoAutorizadoError("Solo el reportante del aviso puede agregar notas")
        aviso.agregar_nota(self._identificador, texto, fecha_hora)

class Operador:
    def __init__(self, identificador, nombre):
        _validarTexto(identificador, "El identificador")
        _validarTexto(nombre, "El nombre")
        self._identificador = identificador
        self._nombre = nombre

    @property
    def identificador(self):
        return self._identificador

    @property
    def nombre(self):
        return self._nombre

    def descartar(self, aviso, justificacion, fecha_hora):
        if not isinstance(aviso, Aviso):
            raise DatoInvalidoError("Debe ingresar un aviso")
        aviso.descartar(self, justificacion, fecha_hora)
#--------------------------------------