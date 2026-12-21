from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.comun.domain import TipoSituacion, Gravedad
from app.avisos.domain import Descartado, Aceptado


# ----- Entrada: extra="forbid" rechaza campos que no existen (422) -----
class AvisoCrearSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ubicacion: str
    tipo: TipoSituacion
    gravedad_estimada: Gravedad
    descripcion: str

class NotaCrearSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texto: str

class AceptacionSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo_confirmado: TipoSituacion
    gravedad_confirmada: Gravedad

class DescarteSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    justificacion: str


# ----- Salida: se arma desde el dominio, sin exponer la entidad -----
class NotaSchema(BaseModel):
    autor: str
    texto: str
    fecha_hora: datetime

    @staticmethod
    def from_domain(nota) -> "NotaSchema":
        return NotaSchema(autor=nota.autor, texto=nota.texto, fecha_hora=nota.fecha_hora)

class EvaluacionSchema(BaseModel):
    operador: str
    fecha_hora: datetime
    justificacion: str | None = None
    tipo_confirmado: TipoSituacion | None = None
    gravedad_confirmada: Gravedad | None = None
    emergencia_id: str | None = None

    @staticmethod
    def from_estado(estado) -> "EvaluacionSchema | None":
        # Un aviso pendiente todavia no tiene evaluacion
        if estado.nombre == Descartado.nombre:
            return EvaluacionSchema(operador=estado.operador, fecha_hora=estado.fecha_hora,
                                    justificacion=estado.justificacion)
        if estado.nombre == Aceptado.nombre:
            return EvaluacionSchema(operador=estado.operador, fecha_hora=estado.fecha_hora,
                                    tipo_confirmado=estado.tipo_confirmado,
                                    gravedad_confirmada=estado.gravedad_confirmada,
                                    emergencia_id=estado.id_emergencia)
        return None

class AvisoDetalleSchema(BaseModel):
    identificador: str
    ubicacion: str
    tipo: TipoSituacion
    gravedad_estimada: Gravedad
    descripcion: str
    reportante_id: str
    fecha_registro: datetime
    estado: str
    notas: list[NotaSchema]
    evaluacion: EvaluacionSchema | None

    @staticmethod
    def from_domain(aviso) -> "AvisoDetalleSchema":
        return AvisoDetalleSchema(
            identificador=aviso.identificador,
            ubicacion=aviso.ubicacion,
            tipo=aviso.tipo,
            gravedad_estimada=aviso.gravedad_estimada,
            descripcion=aviso.descripcion,
            reportante_id=aviso.reportante.identificador,
            fecha_registro=aviso.fecha_registro,
            estado=aviso.estado.nombre,
            notas=[NotaSchema.from_domain(nota) for nota in aviso.notas],
            evaluacion=EvaluacionSchema.from_estado(aviso.estado),
        )
