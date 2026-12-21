from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.comun.domain import TipoSituacion, Gravedad
from app.emergencias.domain import (
    MisionEvacuacion,
    MisionCancelada,
    MisionFinalizada,
    MisionEnEjecucion,
    ResultadoMision,
)


# ----- Entrada -----
class MisionCrearSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo_mision: str
    objetivo: str
    # Solo la evacuacion la usa; el dominio la exige cuando corresponde
    cantidad_evacuados: int | None = Field(default=None, gt=0)

class AsignacionSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    unidad_id: str

class RechazoSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    justificacion: str

class NovedadCrearSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texto: str

class FinalizacionSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resultado: ResultadoMision
    tareas_realizadas: str


# ----- Salida -----
class NovedadSchema(BaseModel):
    autor: str
    texto: str
    fecha_hora: datetime

    @staticmethod
    def from_domain(novedad) -> "NovedadSchema":
        return NovedadSchema(autor=novedad.autor, texto=novedad.texto, fecha_hora=novedad.fecha_hora)

class MisionDetalleSchema(BaseModel):
    identificador: str
    emergencia_id: str
    tipo_mision: str
    objetivo: str
    cantidad_evacuados: int | None
    fecha_creacion: datetime
    estado: str
    unidad_id: str | None
    novedades: list[NovedadSchema]
    fecha_inicio: datetime | None = None
    fecha_fin: datetime | None = None
    fecha_cancelacion: datetime | None = None
    resultado: str | None = None
    tareas_realizadas: str | None = None

    @staticmethod
    def from_domain(mision) -> "MisionDetalleSchema":
        estado = mision.estado
        detalle = MisionDetalleSchema(
            identificador=mision.identificador,
            emergencia_id=mision.emergencia.identificador,
            tipo_mision=mision.tipo_mision,
            objetivo=mision.objetivo,
            cantidad_evacuados=None,
            fecha_creacion=mision.fecha_creacion,
            estado=estado.nombre,
            unidad_id=None,
            novedades=[NovedadSchema.from_domain(novedad) for novedad in mision.novedades],
        )
        if mision.tipo_mision == MisionEvacuacion.tipo_mision:
            detalle.cantidad_evacuados = mision.cantidad_evacuados
        # Unidad actual: la de la mision asignada o en ejecucion; la finalizada conserva su identificador
        unidad = mision.unidad_asignada()
        if unidad is not None:
            detalle.unidad_id = unidad.identificador
        # Datos propios de cada estado
        if estado.nombre == MisionEnEjecucion.nombre:
            detalle.fecha_inicio = estado.fecha_inicio
        elif estado.nombre == MisionCancelada.nombre:
            detalle.fecha_cancelacion = estado.fecha_cancelacion
        elif estado.nombre == MisionFinalizada.nombre:
            detalle.unidad_id = estado.unidad_id
            detalle.fecha_fin = estado.fecha_fin
            detalle.resultado = estado.resultado.value
            detalle.tareas_realizadas = estado.tareas_realizadas
        return detalle

class EmergenciaResumenSchema(BaseModel):
    identificador: str
    ubicacion: str
    tipo: TipoSituacion
    gravedad: Gravedad
    fecha_creacion: datetime
    estado: str
    cantidad_misiones: int

    @staticmethod
    def from_domain(emergencia) -> "EmergenciaResumenSchema":
        return EmergenciaResumenSchema(
            identificador=emergencia.identificador,
            ubicacion=emergencia.ubicacion,
            tipo=emergencia.tipo,
            gravedad=emergencia.gravedad,
            fecha_creacion=emergencia.fecha_creacion,
            estado=emergencia.estado.value,
            cantidad_misiones=len(emergencia.misiones),
        )

class EmergenciaDetalleSchema(BaseModel):
    identificador: str
    aviso_origen_id: str
    ubicacion: str
    tipo: TipoSituacion
    gravedad: Gravedad
    fecha_creacion: datetime
    estado: str
    fecha_cierre: datetime | None
    supervisor_cierre_id: str | None
    puede_cerrarse: bool
    misiones: list[MisionDetalleSchema]

    @staticmethod
    def from_domain(emergencia) -> "EmergenciaDetalleSchema":
        supervisor_id = None
        if emergencia.supervisor_cierre is not None:
            supervisor_id = emergencia.supervisor_cierre.identificador
        return EmergenciaDetalleSchema(
            identificador=emergencia.identificador,
            aviso_origen_id=emergencia.aviso_origen.identificador,
            ubicacion=emergencia.ubicacion,
            tipo=emergencia.tipo,
            gravedad=emergencia.gravedad,
            fecha_creacion=emergencia.fecha_creacion,
            estado=emergencia.estado.value,
            fecha_cierre=emergencia.fecha_cierre,
            supervisor_cierre_id=supervisor_id,
            puede_cerrarse=emergencia.puede_cerrarse(),
            misiones=[MisionDetalleSchema.from_domain(mision) for mision in emergencia.misiones],
        )

class EmergenciaVistaReportanteSchema(BaseModel):
    # Vista restringida (CU-04): nunca incluye misiones, recursos ni historial
    tipo: TipoSituacion
    gravedad: Gravedad
    ubicacion: str
    estado: str

    @staticmethod
    def from_domain(emergencia) -> "EmergenciaVistaReportanteSchema":
        return EmergenciaVistaReportanteSchema(tipo=emergencia.tipo, gravedad=emergencia.gravedad,
                                               ubicacion=emergencia.ubicacion, estado=emergencia.estado.value)
