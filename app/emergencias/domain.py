from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from app.comun.domain import (
    CrceError,
    DatoInvalidoError,
    TipoSituacion,
    Gravedad,
    validarTexto,
    validarFecha,
    validarEnteroPositivo,
    validarCatalogo,
    validarJustificacion,
)
from app.recursos.domain import UnidadRespuesta, Personal, Competencia, CategoriaEquipo


class EmergenciaCerradaError(CrceError):
    pass

class EmergenciaNoCerrableError(CrceError):
    pass

class TransicionNoPermitidaError(CrceError):
    pass

class JefeNoResponsableError(CrceError):
    pass

class UnidadIgualError(CrceError):
    pass

class RequisitosNoSatisfechosError(CrceError):
    def __init__(self, motivos):
        # El mensaje reune todos los motivos; la tupla permite mostrarlos por separado
        super().__init__("; ".join(motivos))
        self.motivos = tuple(motivos)
#--------------------------------------
class EstadoEmergencia(Enum):
    ABIERTA = "ABIERTA"
    CERRADA = "CERRADA"

class ResultadoMision(Enum):
    SATISFACTORIO = "SATISFACTORIO"
    NO_SATISFACTORIO = "NO_SATISFACTORIO"
#--------------------------------------
@dataclass(frozen=True)
class Novedad:
    autor: str
    texto: str
    fecha_hora: datetime

    def __post_init__(self):
        validarTexto(self.autor, "El autor")
        validarTexto(self.texto, "El texto")
        validarFecha(self.fecha_hora, "La fecha y hora")
#--------------------------------------
class EstadoMision(ABC):
    nombre = None
    # Lo que la unidad asignada informa como compromiso mientras la mision esta en este estado
    compromiso = "Libre"

    @abstractmethod
    def asignar(self, mision, unidad, fecha_hora):
        pass

    @abstractmethod
    def reasignar(self, mision, unidad_nueva, fecha_hora):
        pass

    @abstractmethod
    def iniciar(self, mision, jefe, fecha_hora):
        pass

    @abstractmethod
    def rechazar(self, mision, jefe, justificacion, fecha_hora):
        pass

    @abstractmethod
    def cancelar(self, mision, fecha_hora):
        pass

    @abstractmethod
    def agregar_novedad(self, mision, jefe, texto, fecha_hora):
        pass

    @abstractmethod
    def finalizar(self, mision, jefe, resultado, tareas, fecha_hora):
        pass

    # Consultas con respuesta por defecto: solo los estados que corresponden las redefinen
    def unidad_asignada(self):
        return None

    def esta_concluida(self):
        return False

    def fue_satisfactoria(self):
        return False

class MisionPendiente(EstadoMision):
    nombre = "Pendiente"

    def asignar(self, mision, unidad, fecha_hora):
        # La unidad valida condicion, exclusividad y requisitos antes de tocar la mision
        unidad.validar_aptitud(mision)
        mision._cambiar_estado(MisionAsignada(unidad))
        unidad._comprometer(mision)

    def reasignar(self, mision, unidad_nueva, fecha_hora):
        raise TransicionNoPermitidaError("La mision pendiente no tiene unidad: corresponde asignar")

    def iniciar(self, mision, jefe, fecha_hora):
        raise TransicionNoPermitidaError("La mision pendiente no tiene unidad asignada para iniciar")

    def rechazar(self, mision, jefe, justificacion, fecha_hora):
        raise TransicionNoPermitidaError("La mision pendiente no tiene asignacion para rechazar")

    def cancelar(self, mision, fecha_hora):
        cancelada = MisionCancelada(fecha_hora)
        mision._cambiar_estado(cancelada)

    def agregar_novedad(self, mision, jefe, texto, fecha_hora):
        raise TransicionNoPermitidaError("La mision pendiente no esta en ejecucion")

    def finalizar(self, mision, jefe, resultado, tareas, fecha_hora):
        raise TransicionNoPermitidaError("La mision pendiente no esta en ejecucion")

class MisionAsignada(EstadoMision):
    nombre = "Asignada"
    compromiso = "Reservada"

    def __init__(self, unidad):
        if not isinstance(unidad, UnidadRespuesta):
            raise DatoInvalidoError("Debe ingresar una unidad de respuesta")
        self._unidad = unidad

    @property
    def unidad(self):
        return self._unidad

    def unidad_asignada(self):
        return self._unidad

    def asignar(self, mision, unidad, fecha_hora):
        raise TransicionNoPermitidaError("La mision ya tiene unidad: corresponde reasignar")

    def reasignar(self, mision, unidad_nueva, fecha_hora):
        if unidad_nueva is self._unidad:
            raise UnidadIgualError("La nueva unidad es la misma que la asignada")
        # La nueva unidad se verifica por completo antes de liberar la anterior
        unidad_nueva.validar_aptitud(mision)
        nuevo = MisionAsignada(unidad_nueva)
        self._unidad._liberar()
        unidad_nueva._comprometer(mision)
        mision._cambiar_estado(nuevo)

    def iniciar(self, mision, jefe, fecha_hora):
        _verificarJefe(jefe, self._unidad)
        en_ejecucion = MisionEnEjecucion(self._unidad, fecha_hora)
        # La unidad sigue comprometida: ahora informa el compromiso EnEjecucion
        mision._cambiar_estado(en_ejecucion)

    def rechazar(self, mision, jefe, justificacion, fecha_hora):
        _verificarJefe(jefe, self._unidad)
        validarJustificacion(justificacion, "El rechazo exige una justificacion")
        # La mision vuelve a pendiente, sin unidad, y la unidad recupera su disponibilidad
        self._unidad._liberar()
        mision._cambiar_estado(MisionPendiente())

    def cancelar(self, mision, fecha_hora):
        cancelada = MisionCancelada(fecha_hora)
        self._unidad._liberar()
        mision._cambiar_estado(cancelada)

    def agregar_novedad(self, mision, jefe, texto, fecha_hora):
        raise TransicionNoPermitidaError("La mision asignada todavia no se inicio")

    def finalizar(self, mision, jefe, resultado, tareas, fecha_hora):
        raise TransicionNoPermitidaError("La mision asignada todavia no se inicio")

class MisionEnEjecucion(EstadoMision):
    nombre = "EnEjecucion"
    compromiso = "EnEjecucion"

    def __init__(self, unidad, fecha_inicio):
        if not isinstance(unidad, UnidadRespuesta):
            raise DatoInvalidoError("Debe ingresar una unidad de respuesta")
        validarFecha(fecha_inicio, "La fecha de inicio")
        self._unidad = unidad
        self._fecha_inicio = fecha_inicio

    @property
    def unidad(self):
        return self._unidad

    @property
    def fecha_inicio(self):
        return self._fecha_inicio

    def unidad_asignada(self):
        return self._unidad

    def asignar(self, mision, unidad, fecha_hora):
        raise TransicionNoPermitidaError("La mision en ejecucion no admite asignaciones")

    def reasignar(self, mision, unidad_nueva, fecha_hora):
        raise TransicionNoPermitidaError("La mision en ejecucion no admite reasignaciones")

    def iniciar(self, mision, jefe, fecha_hora):
        raise TransicionNoPermitidaError("La mision ya se encuentra en ejecucion")

    def rechazar(self, mision, jefe, justificacion, fecha_hora):
        raise TransicionNoPermitidaError("La mision en ejecucion no puede rechazarse")

    def cancelar(self, mision, fecha_hora):
        raise TransicionNoPermitidaError("La mision en ejecucion no puede cancelarse")

    def agregar_novedad(self, mision, jefe, texto, fecha_hora):
        _verificarJefe(jefe, self._unidad)
        novedad = Novedad(jefe.identificador, texto, fecha_hora)
        mision._incorporar_novedad(novedad)

    def finalizar(self, mision, jefe, resultado, tareas, fecha_hora):
        _verificarJefe(jefe, self._unidad)
        # Se construye (y valida) el estado final antes de liberar la unidad
        finalizada = MisionFinalizada(self._unidad.identificador, resultado, tareas, fecha_hora)
        self._unidad._liberar()
        mision._cambiar_estado(finalizada)

class MisionFinalizada(EstadoMision):
    nombre = "Finalizada"

    def __init__(self, unidad_id, resultado, tareas_realizadas, fecha_fin):
        validarTexto(unidad_id, "La unidad")
        validarCatalogo(resultado, ResultadoMision, "El resultado")
        validarTexto(tareas_realizadas, "Las tareas realizadas")
        validarFecha(fecha_fin, "La fecha de finalizacion")
        self._unidad_id = unidad_id
        self._resultado = resultado
        self._tareas_realizadas = tareas_realizadas
        self._fecha_fin = fecha_fin

    @property
    def unidad_id(self):
        return self._unidad_id

    @property
    def resultado(self):
        return self._resultado

    @property
    def tareas_realizadas(self):
        return self._tareas_realizadas

    @property
    def fecha_fin(self):
        return self._fecha_fin

    def esta_concluida(self):
        return True

    def fue_satisfactoria(self):
        return self._resultado == ResultadoMision.SATISFACTORIO

    def asignar(self, mision, unidad, fecha_hora):
        raise TransicionNoPermitidaError("La mision finalizada no admite asignaciones")

    def reasignar(self, mision, unidad_nueva, fecha_hora):
        raise TransicionNoPermitidaError("La mision finalizada no admite reasignaciones")

    def iniciar(self, mision, jefe, fecha_hora):
        raise TransicionNoPermitidaError("La mision finalizada no puede reabrirse")

    def rechazar(self, mision, jefe, justificacion, fecha_hora):
        raise TransicionNoPermitidaError("La mision finalizada no puede rechazarse")

    def cancelar(self, mision, fecha_hora):
        raise TransicionNoPermitidaError("La mision finalizada no puede cancelarse")

    def agregar_novedad(self, mision, jefe, texto, fecha_hora):
        raise TransicionNoPermitidaError("La mision finalizada no admite novedades")

    def finalizar(self, mision, jefe, resultado, tareas, fecha_hora):
        raise TransicionNoPermitidaError("La mision ya se encuentra finalizada")

class MisionCancelada(EstadoMision):
    nombre = "Cancelada"

    def __init__(self, fecha_cancelacion):
        validarFecha(fecha_cancelacion, "La fecha de cancelacion")
        self._fecha_cancelacion = fecha_cancelacion

    @property
    def fecha_cancelacion(self):
        return self._fecha_cancelacion

    def esta_concluida(self):
        return True

    def asignar(self, mision, unidad, fecha_hora):
        raise TransicionNoPermitidaError("La mision cancelada no admite asignaciones")

    def reasignar(self, mision, unidad_nueva, fecha_hora):
        raise TransicionNoPermitidaError("La mision cancelada no admite reasignaciones")

    def iniciar(self, mision, jefe, fecha_hora):
        raise TransicionNoPermitidaError("La mision cancelada no puede iniciarse")

    def rechazar(self, mision, jefe, justificacion, fecha_hora):
        raise TransicionNoPermitidaError("La mision cancelada no puede rechazarse")

    def cancelar(self, mision, fecha_hora):
        raise TransicionNoPermitidaError("La mision ya se encuentra cancelada")

    def agregar_novedad(self, mision, jefe, texto, fecha_hora):
        raise TransicionNoPermitidaError("La mision cancelada no admite novedades")

    def finalizar(self, mision, jefe, resultado, tareas, fecha_hora):
        raise TransicionNoPermitidaError("La mision cancelada no puede finalizarse")


def _verificarJefe(jefe, unidad):
    # Un jefe solo opera sobre misiones asignadas a su propia unidad
    if not jefe.es_jefe_de(unidad):
        raise JefeNoResponsableError(
            f"{jefe.identificador} no es el jefe de la unidad {unidad.identificador}")
#--------------------------------------
class Mision(ABC):
    tipo_mision = None

    def __init__(self, identificador, objetivo, fecha_creacion, estado=None, novedades=()):
        validarTexto(identificador, "El identificador de la mision")
        validarTexto(objetivo, "El objetivo")
        validarFecha(fecha_creacion, "La fecha de creacion")
        if estado is not None and not isinstance(estado, EstadoMision):
            raise DatoInvalidoError("Debe ingresar un estado de mision")
        novedades = tuple(novedades)
        for novedad in novedades:
            if not isinstance(novedad, Novedad):
                raise DatoInvalidoError("Las novedades deben ser objetos Novedad")

        self._identificador = identificador
        self._objetivo = objetivo
        self._fecha_creacion = fecha_creacion
        # Una mision nueva nace pendiente; una reconstituida trae su estado
        self._estado = estado or MisionPendiente()
        self._novedades = novedades
        self._emergencia = None

    @property
    def identificador(self):
        return self._identificador

    @property
    def objetivo(self):
        return self._objetivo

    @property
    def fecha_creacion(self):
        return self._fecha_creacion

    @property
    def emergencia(self):
        return self._emergencia

    @property
    def estado(self):
        return self._estado

    @property
    def novedades(self):
        return self._novedades

    def unidad_asignada(self):
        return self._estado.unidad_asignada()

    def esta_concluida(self):
        return self._estado.esta_concluida()

    def fue_satisfactoria(self):
        return self._estado.fue_satisfactoria()

    # Operaciones del ciclo de vida: se valida el borde y se delega la decision en el estado
    def asignar(self, unidad, fecha_hora):
        self._verificar_emergencia_abierta()
        if not isinstance(unidad, UnidadRespuesta):
            raise DatoInvalidoError("Debe ingresar una unidad de respuesta")
        validarFecha(fecha_hora, "La fecha y hora")
        self._estado.asignar(self, unidad, fecha_hora)

    def reasignar(self, unidad_nueva, fecha_hora):
        self._verificar_emergencia_abierta()
        if not isinstance(unidad_nueva, UnidadRespuesta):
            raise DatoInvalidoError("Debe ingresar una unidad de respuesta")
        validarFecha(fecha_hora, "La fecha y hora")
        self._estado.reasignar(self, unidad_nueva, fecha_hora)

    def iniciar(self, jefe, fecha_hora):
        self._verificar_emergencia_abierta()
        _validarJefeUnidad(jefe)
        validarFecha(fecha_hora, "La fecha y hora")
        self._estado.iniciar(self, jefe, fecha_hora)

    def rechazar(self, jefe, justificacion, fecha_hora):
        self._verificar_emergencia_abierta()
        _validarJefeUnidad(jefe)
        validarFecha(fecha_hora, "La fecha y hora")
        self._estado.rechazar(self, jefe, justificacion, fecha_hora)

    def cancelar(self, fecha_hora):
        self._verificar_emergencia_abierta()
        validarFecha(fecha_hora, "La fecha y hora")
        self._estado.cancelar(self, fecha_hora)

    def agregar_novedad(self, jefe, texto, fecha_hora):
        self._verificar_emergencia_abierta()
        _validarJefeUnidad(jefe)
        self._estado.agregar_novedad(self, jefe, texto, fecha_hora)

    def finalizar(self, jefe, resultado, tareas, fecha_hora):
        self._verificar_emergencia_abierta()
        _validarJefeUnidad(jefe)
        self._estado.finalizar(self, jefe, resultado, tareas, fecha_hora)

    @abstractmethod
    def verificar_requisitos_de(self, unidad):
        pass

    # Ayudas para las subclases: cada una agrega a motivos lo que la unidad no cumple
    def _revisar_vehiculo(self, unidad, categoria, motivos):
        vehiculo = unidad.vehiculo
        if vehiculo.categoria() != categoria:
            motivos.append(
                f"Se requiere un vehiculo {categoria} y la unidad tiene {vehiculo.categoria()}")
        elif not vehiculo.esta_operativo():
            motivos.append(f"El vehiculo {vehiculo.identificador} esta fuera de servicio")

    def _revisar_puestos(self, unidad, puestos, motivos):
        if not unidad.puede_cubrir_puestos(puestos):
            nombres = ", ".join(competencia.value for competencia in puestos)
            motivos.append(f"La dotacion no cubre con personas distintas los puestos: {nombres}")

    def _revisar_equipo(self, unidad, categoria, motivos):
        if not unidad.tiene_equipo_operativo(categoria):
            motivos.append(f"Falta al menos un {categoria.value} operativo")

    def _informar(self, motivos):
        if len(motivos) > 0:
            raise RequisitosNoSatisfechosError(motivos)

    # Uso interno: Emergencia vincula sus misiones y los estados mutan la mision despues de validar
    def _vincular_emergencia(self, emergencia):
        if self._emergencia is not None:
            raise DatoInvalidoError("La mision ya pertenece a una emergencia")
        # Una mision reconstituida asignada o en ejecucion vuelve a comprometer su unidad
        unidad = self._estado.unidad_asignada()
        if unidad is not None:
            unidad._comprometer(self)
        self._emergencia = emergencia

    def _cambiar_estado(self, estado):
        self._estado = estado

    def _incorporar_novedad(self, novedad):
        self._novedades = self._novedades + (novedad,)

    def _verificar_emergencia_abierta(self):
        if self._emergencia is None:
            raise DatoInvalidoError("La mision no pertenece a ninguna emergencia")
        if not self._emergencia.esta_abierta():
            raise EmergenciaCerradaError("La emergencia cerrada no admite modificaciones operativas")

class MisionEvacuacion(Mision):
    tipo_mision = "EVACUACION"

    def __init__(self, identificador, objetivo, fecha_creacion, cantidad_evacuados,
                 estado=None, novedades=()):
        super().__init__(identificador, objetivo, fecha_creacion, estado, novedades)
        validarEnteroPositivo(cantidad_evacuados, "La cantidad de evacuados")
        self._cantidad_evacuados = cantidad_evacuados

    @property
    def cantidad_evacuados(self):
        return self._cantidad_evacuados

    def verificar_requisitos_de(self, unidad):
        motivos = []
        self._revisar_vehiculo(unidad, "TRANSPORTE_PERSONAS", motivos)
        # La capacidad solo se evalua si el vehiculo es de transporte de personas
        vehiculo = unidad.vehiculo
        if vehiculo.categoria() == "TRANSPORTE_PERSONAS" and not vehiculo.puede_trasladar(self._cantidad_evacuados):
            motivos.append(
                f"El vehiculo {vehiculo.identificador} no tiene capacidad para {self._cantidad_evacuados} evacuados")
        # Conductor y otra persona distinta con evacuacion; no exige equipamiento
        self._revisar_puestos(unidad, (Competencia.CONDUCCION, Competencia.EVACUACION), motivos)
        self._informar(motivos)

class MisionRescate(Mision):
    tipo_mision = "RESCATE"

    def verificar_requisitos_de(self, unidad):
        motivos = []
        self._revisar_vehiculo(unidad, "RESCATE", motivos)
        # Conductor y dos rescatistas adicionales: tres personas distintas como minimo
        self._revisar_puestos(unidad, (Competencia.CONDUCCION, Competencia.RESCATE, Competencia.RESCATE), motivos)
        self._revisar_equipo(unidad, CategoriaEquipo.EQUIPO_RESCATE, motivos)
        self._informar(motivos)

class MisionAsistenciaSanitaria(Mision):
    tipo_mision = "ASISTENCIA_SANITARIA"

    def verificar_requisitos_de(self, unidad):
        motivos = []
        self._revisar_vehiculo(unidad, "AMBULANCIA", motivos)
        self._revisar_puestos(unidad, (Competencia.CONDUCCION, Competencia.PRIMEROS_AUXILIOS), motivos)
        self._revisar_equipo(unidad, CategoriaEquipo.EQUIPO_SANITARIO, motivos)
        self._informar(motivos)


def _validarJefeUnidad(jefe):
    if not isinstance(jefe, JefeUnidad):
        raise DatoInvalidoError("Debe ingresar un jefe de unidad")
#--------------------------------------
class Emergencia:
    def __init__(self, identificador, ubicacion, tipo, gravedad, fecha_creacion, aviso_origen,
                 estado, misiones, fecha_cierre, supervisor_cierre):
        validarTexto(identificador, "El identificador de la emergencia")
        validarTexto(ubicacion, "La ubicacion")
        validarCatalogo(tipo, TipoSituacion, "El tipo de situacion")
        validarCatalogo(gravedad, Gravedad, "La gravedad")
        validarFecha(fecha_creacion, "La fecha de creacion")
        if aviso_origen is None:
            raise DatoInvalidoError("Debe ingresar el aviso de origen")
        validarCatalogo(estado, EstadoEmergencia, "El estado de la emergencia")
        # Solo una emergencia cerrada tiene fecha y supervisor de cierre
        if estado == EstadoEmergencia.CERRADA:
            validarFecha(fecha_cierre, "La fecha de cierre")
            if not isinstance(supervisor_cierre, Supervisor):
                raise DatoInvalidoError("Debe ingresar el supervisor de cierre")
        elif fecha_cierre is not None or supervisor_cierre is not None:
            raise DatoInvalidoError("Una emergencia abierta no tiene datos de cierre")
        misiones = tuple(misiones)
        identificadores = []
        for mision in misiones:
            if not isinstance(mision, Mision):
                raise DatoInvalidoError("Las misiones deben ser objetos Mision")
            if mision.emergencia is not None:
                raise DatoInvalidoError("La mision ya pertenece a una emergencia")
            if mision.identificador in identificadores:
                raise DatoInvalidoError(f"Mision duplicada: {mision.identificador}")
            identificadores.append(mision.identificador)

        self._identificador = identificador
        self._ubicacion = ubicacion
        self._tipo = tipo
        self._gravedad = gravedad
        self._fecha_creacion = fecha_creacion
        self._aviso_origen = aviso_origen
        self._estado = estado
        self._fecha_cierre = fecha_cierre
        self._supervisor_cierre = supervisor_cierre
        self._misiones = ()
        for mision in misiones:
            self._incorporar_mision(mision)

    @staticmethod
    def abrir(identificador, ubicacion, tipo, gravedad, fecha_creacion, aviso_origen):
        # La fecha de creacion es la de aceptacion del aviso
        return Emergencia(identificador, ubicacion, tipo, gravedad, fecha_creacion, aviso_origen,
                          EstadoEmergencia.ABIERTA, (), None, None)

    @staticmethod
    def reconstituir(identificador, ubicacion, tipo, gravedad, fecha_creacion, aviso_origen,
                     estado, misiones, fecha_cierre, supervisor_cierre):
        return Emergencia(identificador, ubicacion, tipo, gravedad, fecha_creacion, aviso_origen,
                          estado, misiones, fecha_cierre, supervisor_cierre)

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
    def gravedad(self):
        return self._gravedad

    @property
    def fecha_creacion(self):
        return self._fecha_creacion

    @property
    def fecha_cierre(self):
        return self._fecha_cierre

    @property
    def supervisor_cierre(self):
        return self._supervisor_cierre

    @property
    def aviso_origen(self):
        return self._aviso_origen

    @property
    def estado(self):
        return self._estado

    @property
    def misiones(self):
        return self._misiones

    # Creacion de misiones: primero se verifica la emergencia y la compatibilidad, despues se crea
    def crear_mision_evacuacion(self, identificador, objetivo, cantidad_evacuados, fecha_hora):
        self._verificar_abierta()
        self._tipo.verificarMision(MisionEvacuacion.tipo_mision)
        mision = MisionEvacuacion(identificador, objetivo, fecha_hora, cantidad_evacuados)
        self._incorporar_mision(mision)
        return mision

    def crear_mision_rescate(self, identificador, objetivo, fecha_hora):
        self._verificar_abierta()
        self._tipo.verificarMision(MisionRescate.tipo_mision)
        mision = MisionRescate(identificador, objetivo, fecha_hora)
        self._incorporar_mision(mision)
        return mision

    def crear_mision_asistencia(self, identificador, objetivo, fecha_hora):
        self._verificar_abierta()
        self._tipo.verificarMision(MisionAsistenciaSanitaria.tipo_mision)
        mision = MisionAsistenciaSanitaria(identificador, objetivo, fecha_hora)
        self._incorporar_mision(mision)
        return mision

    def puede_cerrarse(self):
        return self._motivo_de_no_cierre() is None

    def cerrar(self, supervisor, fecha_hora):
        if not isinstance(supervisor, Supervisor):
            raise DatoInvalidoError("Debe ingresar un supervisor")
        validarFecha(fecha_hora, "La fecha y hora")
        if not self.esta_abierta():
            raise EmergenciaCerradaError("La emergencia ya se encuentra cerrada")
        motivo = self._motivo_de_no_cierre()
        if motivo is not None:
            raise EmergenciaNoCerrableError(motivo)
        self._estado = EstadoEmergencia.CERRADA
        self._fecha_cierre = fecha_hora
        self._supervisor_cierre = supervisor

    def esta_abierta(self):
        return self._estado == EstadoEmergencia.ABIERTA

    # Uso interno
    def _verificar_abierta(self):
        if not self.esta_abierta():
            raise EmergenciaCerradaError("La emergencia cerrada no admite nuevas misiones")

    def _incorporar_mision(self, mision):
        for existente in self._misiones:
            if existente.identificador == mision.identificador:
                raise DatoInvalidoError(f"Mision duplicada: {mision.identificador}")
        mision._vincular_emergencia(self)
        self._misiones = self._misiones + (mision,)

    def _motivo_de_no_cierre(self):
        # Regla de cierre de la seccion 7.2, con un motivo para cada caso rechazado
        if not self.esta_abierta():
            return "La emergencia ya se encuentra cerrada"
        if len(self._misiones) == 0:
            return "La emergencia no tiene misiones"
        for mision in self._misiones:
            if not mision.esta_concluida():
                return f"La mision {mision.identificador} esta {mision.estado.nombre}"
        for mision in self._misiones:
            if mision.fue_satisfactoria():
                return None
        return "Ninguna mision finalizo con resultado satisfactorio"
#--------------------------------------
class JefeUnidad:
    def __init__(self, identificador, nombre, personal):
        validarTexto(identificador, "El identificador")
        validarTexto(nombre, "El nombre")
        if not isinstance(personal, Personal):
            raise DatoInvalidoError("El jefe debe vincularse con un integrante del personal")
        self._identificador = identificador
        self._nombre = nombre
        self._personal = personal

    @property
    def identificador(self):
        return self._identificador

    @property
    def nombre(self):
        return self._nombre

    @property
    def personal(self):
        return self._personal

    def es_jefe_de(self, unidad):
        # La cuenta de jefe es la persona que la unidad tiene como jefe
        return unidad.jefe is self._personal

    # Delegan en la mision: el estado verifica la relacion jefe-unidad y la transicion
    def iniciar_mision(self, mision, fecha_hora):
        _validarMision(mision)
        mision.iniciar(self, fecha_hora)

    def rechazar_mision(self, mision, justificacion, fecha_hora):
        _validarMision(mision)
        mision.rechazar(self, justificacion, fecha_hora)

    def agregar_novedad(self, mision, texto, fecha_hora):
        _validarMision(mision)
        mision.agregar_novedad(self, texto, fecha_hora)

    def finalizar_mision(self, mision, resultado, tareas, fecha_hora):
        _validarMision(mision)
        mision.finalizar(self, resultado, tareas, fecha_hora)

class Supervisor:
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

    def cerrar_emergencia(self, emergencia, fecha_hora):
        if not isinstance(emergencia, Emergencia):
            raise DatoInvalidoError("Debe ingresar una emergencia")
        emergencia.cerrar(self, fecha_hora)


def _validarMision(mision):
    if not isinstance(mision, Mision):
        raise DatoInvalidoError("Debe ingresar una mision")
#--------------------------------------
def emergenciasAbiertasPorPrioridad(emergencias):
    # Regla de prioridad (seccion 4): Alta, Media y Baja; a igual gravedad, la creada antes.
    # El identificador desempata cuando coinciden fecha y hora (supuesto S9)
    abiertas = [emergencia for emergencia in emergencias if emergencia.esta_abierta()]
    return tuple(sorted(abiertas, key=lambda e: (e.gravedad.prioridad(), e.fecha_creacion, e.identificador)))
#--------------------------------------
