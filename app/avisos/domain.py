from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

# Los errores y catalogos compartidos viven en app.comun.domain; se importan aca para que
# los clientes del modulo Avisos los sigan encontrando en el mismo lugar
from app.comun.domain import (
    CrceError,
    DatoInvalidoError,
    CatalogoInvalidoError,
    JustificacionVaciaError,
    TipoSituacion,
    Gravedad,
    validarTexto,
    validarFecha,
    validarCatalogo,
    validarJustificacion,
)
from app.emergencias.domain import Emergencia, Mision


class AvisoNoPendienteError(CrceError):
    pass

class ReportanteNoAutorizadoError(CrceError):
    pass
#--------------------------------------
@dataclass(frozen=True)
class Nota:
    autor: str
    texto: str
    fecha_hora: datetime

    def __post_init__(self):
        validarTexto(self.autor, "El autor")
        validarTexto(self.texto, "El texto")
        validarFecha(self.fecha_hora, "La fecha y hora")
#--------------------------------------
class EstadoAviso(ABC):
    nombre = None

    @abstractmethod
    def agregar_nota(self, aviso, autor, texto, fecha_hora):
        pass

    @abstractmethod
    def aceptar(self, aviso, operador, tipo, gravedad, fecha_hora, id_emergencia):
        pass

    @abstractmethod
    def descartar(self, aviso, operador, justificacion, fecha_hora):
        pass

    # Default redefinible: solo Pendiente responde True
    def esta_pendiente(self):
        return False

class Pendiente(EstadoAviso):
    nombre = "Pendiente"

    def esta_pendiente(self):
        return True

    def agregar_nota(self, aviso, autor, texto, fecha_hora):
        nota = Nota(autor, texto, fecha_hora)
        aviso._incorporar_nota(nota)

    def aceptar(self, aviso, operador, tipo, gravedad, fecha_hora, id_emergencia):
        # La emergencia y el Aceptado se construyen (y validan) antes de tocar el aviso
        emergencia = Emergencia.abrir(id_emergencia, aviso.ubicacion, tipo, gravedad, fecha_hora, aviso)
        aceptado = Aceptado(operador.identificador, fecha_hora, tipo, gravedad, id_emergencia)
        aviso._cambiar_estado(aceptado)
        return emergencia

    def descartar(self, aviso, operador, justificacion, fecha_hora):
        # El Descartado se construye (y valida) antes de tocar el aviso
        descartado = Descartado(operador.identificador, justificacion, fecha_hora)
        aviso._cambiar_estado(descartado)

class Descartado(EstadoAviso):
    nombre = "Descartado"

    def __init__(self, operador, justificacion, fecha_hora):
        validarTexto(operador, "El operador")
        validarJustificacion(justificacion, "El descarte exige una justificacion")
        validarFecha(fecha_hora, "La fecha y hora")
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

    def aceptar(self, aviso, operador, tipo, gravedad, fecha_hora, id_emergencia):
        raise AvisoNoPendienteError("El aviso descartado no puede aceptarse")

    def descartar(self, aviso, operador, justificacion, fecha_hora):
        raise AvisoNoPendienteError("El aviso ya se encuentra descartado")

class Aceptado(EstadoAviso):
    nombre = "Aceptado"

    def __init__(self, operador, fecha_hora, tipo_confirmado, gravedad_confirmada, id_emergencia):
        validarTexto(operador, "El operador")
        validarFecha(fecha_hora, "La fecha y hora")
        validarCatalogo(tipo_confirmado, TipoSituacion, "El tipo de situacion")
        validarCatalogo(gravedad_confirmada, Gravedad, "La gravedad")
        validarTexto(id_emergencia, "El identificador de la emergencia")
        self._operador = operador
        self._fecha_hora = fecha_hora
        self._tipo_confirmado = tipo_confirmado
        self._gravedad_confirmada = gravedad_confirmada
        self._id_emergencia = id_emergencia

    @property
    def operador(self):
        return self._operador

    @property
    def fecha_hora(self):
        return self._fecha_hora

    @property
    def tipo_confirmado(self):
        return self._tipo_confirmado

    @property
    def gravedad_confirmada(self):
        return self._gravedad_confirmada

    @property
    def id_emergencia(self):
        return self._id_emergencia

    def agregar_nota(self, aviso, autor, texto, fecha_hora):
        raise AvisoNoPendienteError("El aviso aceptado no admite notas")

    def aceptar(self, aviso, operador, tipo, gravedad, fecha_hora, id_emergencia):
        raise AvisoNoPendienteError("El aviso ya fue aceptado y no puede evaluarse nuevamente")

    def descartar(self, aviso, operador, justificacion, fecha_hora):
        raise AvisoNoPendienteError("El aviso aceptado no puede descartarse")
#--------------------------------------
class Aviso:
    def __init__(self, identificador, ubicacion, tipo, gravedad_estimada,
                 descripcion, reportante, fecha_registro, estado, notas):
        validarTexto(identificador, "El identificador")
        validarTexto(ubicacion, "La ubicacion")
        validarTexto(descripcion, "La descripcion")
        validarFecha(fecha_registro, "La fecha de registro")
        validarCatalogo(tipo, TipoSituacion, "El tipo de situacion")
        validarCatalogo(gravedad_estimada, Gravedad, "La gravedad")
        if not isinstance(reportante, Reportante):
            raise DatoInvalidoError("Debe ingresar un reportante")
        if not isinstance(estado, EstadoAviso):
            raise DatoInvalidoError("Debe ingresar un estado de aviso")
        notas = tuple(notas)
        for nota in notas:
            if not isinstance(nota, Nota):
                raise DatoInvalidoError("Las notas deben ser objetos Nota")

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

    def aceptar(self, operador, tipo_confirmado, gravedad_confirmada, fecha_hora, id_emergencia):
        # Unico punto de contacto con Emergencias: el estado decide y devuelve la emergencia creada
        if not isinstance(operador, Operador):
            raise DatoInvalidoError("Debe ingresar un operador")
        return self._estado.aceptar(self, operador, tipo_confirmado, gravedad_confirmada,
                                    fecha_hora, id_emergencia)

    def descartar(self, operador, justificacion, fecha_hora):
        if not isinstance(operador, Operador):
            raise DatoInvalidoError("Debe ingresar un operador")
        self._estado.descartar(self, operador, justificacion, fecha_hora)

    def esta_pendiente(self):
        # El estado responde por si mismo: no se pregunta su clase
        return self._estado.esta_pendiente()

    # Uso interno: solo los estados llaman a estos metodos, despues de validar
    def _incorporar_nota(self, nota):
        self._notas = self._notas + (nota,)

    def _cambiar_estado(self, estado):
        self._estado = estado
#--------------------------------------
class Reportante:
    def __init__(self, identificador, nombre):
        validarTexto(identificador, "El identificador")
        validarTexto(nombre, "El nombre")
        self._identificador = identificador
        self._nombre = nombre

    @property
    def identificador(self):
        return self._identificador

    @property
    def nombre(self):
        return self._nombre

    def registrar_aviso(self, identificador, ubicacion, tipo, gravedad_estimada,
                        descripcion, fecha_hora):
        # El reportante queda asociado como dueno del aviso
        return Aviso.registrar(identificador, ubicacion, tipo, gravedad_estimada,
                               descripcion, self, fecha_hora)

    def agregar_nota(self, aviso, texto, fecha_hora):
        if not isinstance(aviso, Aviso):
            raise DatoInvalidoError("Debe ingresar un aviso")
        if aviso.reportante.identificador != self._identificador:
            raise ReportanteNoAutorizadoError("Solo el reportante del aviso puede agregar notas")
        aviso.agregar_nota(self._identificador, texto, fecha_hora)

class Operador:
    def __init__(self, identificador, nombre):
        validarTexto(identificador, "El identificador")
        validarTexto(nombre, "El nombre")
        self._identificador = identificador
        self._nombre = nombre

    @property
    def identificador(self):
        return self._identificador

    @property
    def nombre(self):
        return self._nombre

    # Evaluacion de avisos
    def aceptar(self, aviso, tipo, gravedad, fecha_hora, id_emergencia):
        if not isinstance(aviso, Aviso):
            raise DatoInvalidoError("Debe ingresar un aviso")
        return aviso.aceptar(self, tipo, gravedad, fecha_hora, id_emergencia)

    def descartar(self, aviso, justificacion, fecha_hora):
        if not isinstance(aviso, Aviso):
            raise DatoInvalidoError("Debe ingresar un aviso")
        aviso.descartar(self, justificacion, fecha_hora)

    # Creacion de misiones: la emergencia verifica la compatibilidad con su situacion
    def crear_mision_evacuacion(self, emergencia, identificador, objetivo, cantidad_evacuados, fecha_hora):
        _validarEmergencia(emergencia)
        return emergencia.crear_mision_evacuacion(identificador, objetivo, cantidad_evacuados, fecha_hora)

    def crear_mision_rescate(self, emergencia, identificador, objetivo, fecha_hora):
        _validarEmergencia(emergencia)
        return emergencia.crear_mision_rescate(identificador, objetivo, fecha_hora)

    def crear_mision_asistencia(self, emergencia, identificador, objetivo, fecha_hora):
        _validarEmergencia(emergencia)
        return emergencia.crear_mision_asistencia(identificador, objetivo, fecha_hora)

    # Asignaciones: la mision y su estado deciden; el operador elige la unidad, el sistema no
    def asignar_unidad(self, mision, unidad, fecha_hora):
        _validarMision(mision)
        mision.asignar(unidad, fecha_hora)

    def reasignar_unidad(self, mision, unidad_nueva, fecha_hora):
        _validarMision(mision)
        mision.reasignar(unidad_nueva, fecha_hora)

    def cancelar_mision(self, mision, fecha_hora):
        _validarMision(mision)
        mision.cancelar(fecha_hora)


def _validarEmergencia(emergencia):
    if not isinstance(emergencia, Emergencia):
        raise DatoInvalidoError("Debe ingresar una emergencia")

def _validarMision(mision):
    if not isinstance(mision, Mision):
        raise DatoInvalidoError("Debe ingresar una mision")
#--------------------------------------
