from datetime import datetime

from pydantic import BaseModel

from app.bitacora.domain import PerfilUsuario


# ----- Salida: proyeccion de lectura de los registros; la bitacora no se modifica desde la API -----
class RecursoAfectadoSchema(BaseModel):
    tipo: str
    identificador: str

    @staticmethod
    def from_domain(recurso) -> "RecursoAfectadoSchema":
        return RecursoAfectadoSchema(tipo=recurso.tipo, identificador=recurso.identificador)

class CambioSchema(BaseModel):
    atributo: str
    valor_anterior: str
    valor_nuevo: str

    @staticmethod
    def from_domain(cambio) -> "CambioSchema":
        return CambioSchema(atributo=cambio.atributo, valor_anterior=cambio.valor_anterior,
                            valor_nuevo=cambio.valor_nuevo)

class RegistroSchema(BaseModel):
    identificador: str
    actor_id: str
    perfil_actor: PerfilUsuario
    fecha_hora: datetime
    operacion: str
    recursos: list[RecursoAfectadoSchema]
    cambios: list[CambioSchema]
    motivo: str
    resultado: str

    @staticmethod
    def from_domain(registro) -> "RegistroSchema":
        return RegistroSchema(
            identificador=registro.identificador,
            actor_id=registro.actor_id,
            perfil_actor=registro.perfil_actor,
            fecha_hora=registro.fecha_hora,
            operacion=registro.operacion,
            recursos=[RecursoAfectadoSchema.from_domain(recurso) for recurso in registro.recursos],
            cambios=[CambioSchema.from_domain(cambio) for cambio in registro.cambios],
            motivo=registro.motivo,
            resultado=registro.resultado,
        )
