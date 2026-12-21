from abc import ABC, abstractmethod
from enum import Enum

from app.comun.domain import (
    CrceError,
    DatoInvalidoError,
    validarTexto,
    validarEnteroPositivo,
    validarCatalogo,
)


class UnidadNoDisponibleError(CrceError):
    pass

class UnidadComprometidaError(CrceError):
    pass

class RecursoYaAsignadoError(CrceError):
    pass

class ComposicionInvalidaError(CrceError):
    pass


def _verificarLibre(recurso):
    # Una persona, vehiculo o equipo no puede integrar dos unidades a la vez
    if recurso.unidad is not None:
        raise RecursoYaAsignadoError(
            f"{recurso.identificador} ya pertenece a la unidad {recurso.unidad.identificador}")

def _cubrirPuestos(puestos, disponibles):
    # Busca una asignacion de personas distintas para los puestos (busqueda con retroceso):
    # una persona con varias competencias ocupa un solo puesto
    if len(puestos) == 0:
        return True
    competencia = puestos[0]
    for persona in disponibles:
        if persona.tiene_competencia(competencia):
            restantes = tuple(otra for otra in disponibles if otra is not persona)
            if _cubrirPuestos(puestos[1:], restantes):
                return True
    return False
#--------------------------------------
class Competencia(Enum):
    CONDUCCION = "CONDUCCION"
    EVACUACION = "EVACUACION"
    RESCATE = "RESCATE"
    PRIMEROS_AUXILIOS = "PRIMEROS_AUXILIOS"

class CondicionServicio(Enum):
    HABILITADA = "HABILITADA"
    MANTENIMIENTO = "MANTENIMIENTO"
    FUERA_DE_SERVICIO = "FUERA_DE_SERVICIO"

class EstadoRecurso(Enum):
    OPERATIVO = "OPERATIVO"
    FUERA_DE_SERVICIO = "FUERA_DE_SERVICIO"

class CategoriaEquipo(Enum):
    EQUIPO_RESCATE = "EQUIPO_RESCATE"
    EQUIPO_SANITARIO = "EQUIPO_SANITARIO"
#--------------------------------------
class BaseOperativa:
    def __init__(self, identificador, ubicacion):
        validarTexto(identificador, "El identificador")
        validarTexto(ubicacion, "La ubicacion")
        self._identificador = identificador
        self._ubicacion = ubicacion

    @property
    def identificador(self):
        return self._identificador

    @property
    def ubicacion(self):
        return self._ubicacion
#--------------------------------------
class Personal:
    def __init__(self, identificador, nombre, competencias):
        validarTexto(identificador, "El identificador")
        validarTexto(nombre, "El nombre")
        competencias = set(competencias)
        if len(competencias) == 0:
            raise DatoInvalidoError("El integrante debe poseer al menos una competencia")
        for competencia in competencias:
            validarCatalogo(competencia, Competencia, "La competencia")

        self._identificador = identificador
        self._nombre = nombre
        self._competencias = competencias
        self._unidad = None

    @property
    def identificador(self):
        return self._identificador

    @property
    def nombre(self):
        return self._nombre

    @property
    def competencias(self):
        # Conjunto de solo lectura: las altas y bajas pasan por los metodos
        return frozenset(self._competencias)

    @property
    def unidad(self):
        return self._unidad

    def tiene_competencia(self, competencia):
        return competencia in self._competencias

    def agregar_competencia(self, competencia):
        validarCatalogo(competencia, Competencia, "La competencia")
        self._verificar_unidad_modificable()
        self._competencias.add(competencia)

    def quitar_competencia(self, competencia):
        self._verificar_unidad_modificable()
        if competencia not in self._competencias:
            raise DatoInvalidoError("El integrante no posee esa competencia")
        if len(self._competencias) == 1:
            raise DatoInvalidoError("El integrante debe conservar al menos una competencia")
        self._competencias.remove(competencia)

    # Uso interno: solo UnidadRespuesta vincula y desvincula a sus integrantes
    def _vincular(self, unidad):
        self._unidad = unidad

    def _desvincular(self):
        self._unidad = None

    def _verificar_unidad_modificable(self):
        # Cambiar competencias altera la aptitud de la unidad: no se admite si esta comprometida
        if self._unidad is not None:
            self._unidad.verificar_modificable()
#--------------------------------------
class Vehiculo(ABC):
    def __init__(self, identificador, estado=EstadoRecurso.OPERATIVO):
        validarTexto(identificador, "El identificador")
        validarCatalogo(estado, EstadoRecurso, "El estado del vehiculo")
        self._identificador = identificador
        self._estado = estado
        self._unidad = None

    @abstractmethod
    def categoria(self):
        pass

    @property
    def identificador(self):
        return self._identificador

    @property
    def estado(self):
        return self._estado

    @property
    def unidad(self):
        return self._unidad

    def esta_operativo(self):
        return self._estado == EstadoRecurso.OPERATIVO

    def puede_trasladar(self, cantidad_evacuados):
        # Default: solo el transporte de personas traslada evacuados
        return False

    def cambiar_estado(self, estado):
        validarCatalogo(estado, EstadoRecurso, "El estado del vehiculo")
        if self._unidad is not None:
            self._unidad.verificar_modificable()
        self._estado = estado

    # Uso interno: solo UnidadRespuesta vincula y desvincula su vehiculo
    def _vincular(self, unidad):
        self._unidad = unidad

    def _desvincular(self):
        self._unidad = None

class VehiculoTransportePersonas(Vehiculo):
    def __init__(self, identificador, capacidad_evacuados, estado=EstadoRecurso.OPERATIVO):
        super().__init__(identificador, estado)
        validarEnteroPositivo(capacidad_evacuados, "La capacidad de evacuados")
        self._capacidad_evacuados = capacidad_evacuados

    def categoria(self):
        return "TRANSPORTE_PERSONAS"

    @property
    def capacidad_evacuados(self):
        return self._capacidad_evacuados

    def puede_trasladar(self, cantidad_evacuados):
        # La capacidad se mide en evacuados, sin contar a la dotacion
        return cantidad_evacuados <= self._capacidad_evacuados

class VehiculoRescate(Vehiculo):
    def categoria(self):
        return "RESCATE"

class Ambulancia(Vehiculo):
    def categoria(self):
        return "AMBULANCIA"
#--------------------------------------
class Equipamiento:
    def __init__(self, identificador, categoria, estado=EstadoRecurso.OPERATIVO):
        validarTexto(identificador, "El identificador")
        validarCatalogo(categoria, CategoriaEquipo, "La categoria del equipo")
        validarCatalogo(estado, EstadoRecurso, "El estado del equipo")
        self._identificador = identificador
        self._categoria = categoria
        self._estado = estado
        self._unidad = None

    @property
    def identificador(self):
        return self._identificador

    @property
    def categoria(self):
        return self._categoria

    @property
    def estado(self):
        return self._estado

    @property
    def unidad(self):
        return self._unidad

    def esta_operativo(self):
        return self._estado == EstadoRecurso.OPERATIVO

    def cambiar_estado(self, estado):
        validarCatalogo(estado, EstadoRecurso, "El estado del equipo")
        if self._unidad is not None:
            self._unidad.verificar_modificable()
        self._estado = estado

    # Uso interno: solo UnidadRespuesta vincula y desvincula su equipamiento
    def _vincular(self, unidad):
        self._unidad = unidad

    def _desvincular(self):
        self._unidad = None
#--------------------------------------
class UnidadRespuesta:
    def __init__(self, identificador, base, jefe, vehiculo, dotacion=(), equipamiento=(),
                 condicion_servicio=CondicionServicio.HABILITADA):
        validarTexto(identificador, "El identificador")
        if not isinstance(base, BaseOperativa):
            raise DatoInvalidoError("Debe ingresar una base operativa")
        if not isinstance(jefe, Personal):
            raise DatoInvalidoError("Debe ingresar un jefe")
        if not isinstance(vehiculo, Vehiculo):
            raise DatoInvalidoError("Debe ingresar un vehiculo")
        validarCatalogo(condicion_servicio, CondicionServicio, "La condicion de servicio")
        # El jefe integra la dotacion y, al ser un conjunto, se cuenta una sola vez
        dotacion = set(dotacion)
        dotacion.add(jefe)
        equipamiento = set(equipamiento)
        for integrante in dotacion:
            if not isinstance(integrante, Personal):
                raise DatoInvalidoError("La dotacion solo admite personal")
            _verificarLibre(integrante)
        _verificarLibre(vehiculo)
        for equipo in equipamiento:
            if not isinstance(equipo, Equipamiento):
                raise DatoInvalidoError("El equipamiento solo admite elementos de equipo")
            _verificarLibre(equipo)

        self._identificador = identificador
        self._base = base
        self._jefe = jefe
        self._vehiculo = vehiculo
        self._dotacion = dotacion
        self._equipamiento = equipamiento
        self._condicion_servicio = condicion_servicio
        self._mision_activa = None
        # Recien con todo validado se vinculan los recursos a esta unidad
        for integrante in dotacion:
            integrante._vincular(self)
        vehiculo._vincular(self)
        for equipo in equipamiento:
            equipo._vincular(self)

    @property
    def identificador(self):
        return self._identificador

    @property
    def base(self):
        return self._base

    @property
    def jefe(self):
        return self._jefe

    @property
    def vehiculo(self):
        return self._vehiculo

    @property
    def dotacion(self):
        return frozenset(self._dotacion)

    @property
    def equipamiento(self):
        return frozenset(self._equipamiento)

    @property
    def condicion_servicio(self):
        return self._condicion_servicio

    def compromiso_actual(self):
        # El compromiso no se guarda: se deriva del estado de la mision activa
        if self._mision_activa is None:
            return "Libre"
        return self._mision_activa.estado.compromiso

    def esta_habilitada(self):
        return self._condicion_servicio == CondicionServicio.HABILITADA

    def validar_aptitud(self, mision):
        # Pasos 3 y 4 de la seccion 8.2: condicion de servicio y exclusividad
        if not self.esta_habilitada():
            raise UnidadNoDisponibleError(
                f"La unidad {self._identificador} no esta habilitada ({self._condicion_servicio.value})")
        if self._mision_activa is not None:
            raise UnidadNoDisponibleError(
                f"La unidad {self._identificador} ya tiene una mision asignada o en ejecucion")
        # Pasos 5 a 7: cada tipo de mision verifica sus propios requisitos
        mision.verificar_requisitos_de(self)

    def puede_cubrir_puestos(self, puestos):
        return _cubrirPuestos(tuple(puestos), tuple(self._dotacion))

    def tiene_equipo_operativo(self, categoria):
        # Un elemento fuera de servicio no satisface el requisito
        for equipo in self._equipamiento:
            if equipo.categoria == categoria and equipo.esta_operativo():
                return True
        return False

    def verificar_modificable(self):
        # Reservada o en ejecucion: no se admiten cambios administrativos
        if self._mision_activa is not None:
            raise UnidadComprometidaError(
                f"La unidad {self._identificador} esta {self.compromiso_actual()} y no admite cambios")

    def agregar_integrante(self, personal):
        if not isinstance(personal, Personal):
            raise DatoInvalidoError("Debe ingresar un integrante")
        self.verificar_modificable()
        if personal in self._dotacion:
            raise ComposicionInvalidaError(f"{personal.identificador} ya integra la unidad")
        _verificarLibre(personal)
        self._dotacion.add(personal)
        personal._vincular(self)

    def retirar_integrante(self, personal):
        if not isinstance(personal, Personal):
            raise DatoInvalidoError("Debe ingresar un integrante")
        self.verificar_modificable()
        if personal not in self._dotacion:
            raise ComposicionInvalidaError(f"{personal.identificador} no integra la unidad")
        # El jefe sostiene la dotacion minima: no puede retirarse mientras sea jefe
        if personal is self._jefe:
            raise ComposicionInvalidaError("El jefe no puede retirarse de la dotacion")
        self._dotacion.remove(personal)
        personal._desvincular()

    def reemplazar_vehiculo(self, vehiculo):
        if not isinstance(vehiculo, Vehiculo):
            raise DatoInvalidoError("Debe ingresar un vehiculo")
        self.verificar_modificable()
        if vehiculo is self._vehiculo:
            raise ComposicionInvalidaError(f"{vehiculo.identificador} ya es el vehiculo de la unidad")
        _verificarLibre(vehiculo)
        self._vehiculo._desvincular()
        vehiculo._vincular(self)
        self._vehiculo = vehiculo

    def agregar_equipamiento(self, equipo):
        if not isinstance(equipo, Equipamiento):
            raise DatoInvalidoError("Debe ingresar un elemento de equipo")
        self.verificar_modificable()
        if equipo in self._equipamiento:
            raise ComposicionInvalidaError(f"{equipo.identificador} ya integra la unidad")
        _verificarLibre(equipo)
        self._equipamiento.add(equipo)
        equipo._vincular(self)

    def retirar_equipamiento(self, equipo):
        if not isinstance(equipo, Equipamiento):
            raise DatoInvalidoError("Debe ingresar un elemento de equipo")
        self.verificar_modificable()
        if equipo not in self._equipamiento:
            raise ComposicionInvalidaError(f"{equipo.identificador} no integra la unidad")
        self._equipamiento.remove(equipo)
        equipo._desvincular()

    def cambiar_condicion(self, condicion):
        validarCatalogo(condicion, CondicionServicio, "La condicion de servicio")
        self.verificar_modificable()
        self._condicion_servicio = condicion

    # Uso interno: solo los estados de Mision comprometen y liberan la unidad, despues de validar
    def _comprometer(self, mision):
        if self._mision_activa is not None and self._mision_activa is not mision:
            raise UnidadNoDisponibleError(
                f"La unidad {self._identificador} ya tiene una mision asignada o en ejecucion")
        self._mision_activa = mision

    def _liberar(self):
        self._mision_activa = None
#--------------------------------------
class ResponsableRecursos:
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

    # Cada operacion delega en la unidad o el recurso, que rechazan el cambio si corresponde
    def agregar_integrante(self, unidad, personal):
        _validarUnidad(unidad)
        unidad.agregar_integrante(personal)

    def retirar_integrante(self, unidad, personal):
        _validarUnidad(unidad)
        unidad.retirar_integrante(personal)

    def reemplazar_vehiculo(self, unidad, vehiculo):
        _validarUnidad(unidad)
        unidad.reemplazar_vehiculo(vehiculo)

    def agregar_equipamiento(self, unidad, equipo):
        _validarUnidad(unidad)
        unidad.agregar_equipamiento(equipo)

    def retirar_equipamiento(self, unidad, equipo):
        _validarUnidad(unidad)
        unidad.retirar_equipamiento(equipo)

    def cambiar_condicion(self, unidad, condicion):
        _validarUnidad(unidad)
        unidad.cambiar_condicion(condicion)

    def agregar_competencia(self, personal, competencia):
        if not isinstance(personal, Personal):
            raise DatoInvalidoError("Debe ingresar un integrante")
        personal.agregar_competencia(competencia)

    def quitar_competencia(self, personal, competencia):
        if not isinstance(personal, Personal):
            raise DatoInvalidoError("Debe ingresar un integrante")
        personal.quitar_competencia(competencia)

    def cambiar_estado_recurso(self, recurso, estado):
        # Vehiculo y Equipamiento responden el mismo mensaje cambiar_estado
        if not isinstance(recurso, (Vehiculo, Equipamiento)):
            raise DatoInvalidoError("Debe ingresar un vehiculo o un elemento de equipo")
        recurso.cambiar_estado(estado)


def _validarUnidad(unidad):
    if not isinstance(unidad, UnidadRespuesta):
        raise DatoInvalidoError("Debe ingresar una unidad de respuesta")
#--------------------------------------
