from pydantic import BaseModel, ConfigDict, Field

from app.recursos.domain import Competencia, CategoriaEquipo, EstadoRecurso, CondicionServicio


# ----- Entrada: altas del catalogo -----
class BaseCrearSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ubicacion: str

class PersonalCrearSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str
    competencias: list[Competencia]

class VehiculoCrearSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    categoria: str
    # Solo el transporte de personas la usa; el dominio la exige cuando corresponde
    capacidad_evacuados: int | None = Field(default=None, gt=0)

class EquipamientoCrearSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    categoria: CategoriaEquipo

class UnidadCrearSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_id: str
    jefe_id: str
    vehiculo_id: str
    dotacion_ids: list[str] = []
    equipamiento_ids: list[str] = []


# ----- Entrada: cambios sobre recursos y unidades -----
class IntegranteSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    personal_id: str

class VehiculoAsignarSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vehiculo_id: str

class EquipoAsignarSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    equipo_id: str

class CondicionSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    condicion: CondicionServicio

class CompetenciaSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    competencia: Competencia

class EstadoRecursoSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    estado: EstadoRecurso


# ----- Salida -----
def _idUnidad(recurso):
    if recurso.unidad is None:
        return None
    return recurso.unidad.identificador

class BaseSchema(BaseModel):
    identificador: str
    ubicacion: str

    @staticmethod
    def from_domain(base) -> "BaseSchema":
        return BaseSchema(identificador=base.identificador, ubicacion=base.ubicacion)

class PersonalSchema(BaseModel):
    identificador: str
    nombre: str
    competencias: list[Competencia]
    unidad_id: str | None

    @staticmethod
    def from_domain(personal) -> "PersonalSchema":
        return PersonalSchema(identificador=personal.identificador, nombre=personal.nombre,
                              competencias=sorted(personal.competencias, key=lambda c: c.value),
                              unidad_id=_idUnidad(personal))

class VehiculoSchema(BaseModel):
    identificador: str
    categoria: str
    estado: EstadoRecurso
    capacidad_evacuados: int | None
    unidad_id: str | None

    @staticmethod
    def from_domain(vehiculo) -> "VehiculoSchema":
        capacidad = None
        if vehiculo.categoria() == "TRANSPORTE_PERSONAS":
            capacidad = vehiculo.capacidad_evacuados
        return VehiculoSchema(identificador=vehiculo.identificador, categoria=vehiculo.categoria(),
                              estado=vehiculo.estado, capacidad_evacuados=capacidad,
                              unidad_id=_idUnidad(vehiculo))

class EquipamientoSchema(BaseModel):
    identificador: str
    categoria: CategoriaEquipo
    estado: EstadoRecurso
    unidad_id: str | None

    @staticmethod
    def from_domain(equipo) -> "EquipamientoSchema":
        return EquipamientoSchema(identificador=equipo.identificador, categoria=equipo.categoria,
                                  estado=equipo.estado, unidad_id=_idUnidad(equipo))

class UnidadDetalleSchema(BaseModel):
    identificador: str
    base: BaseSchema
    jefe_id: str
    vehiculo: VehiculoSchema
    dotacion: list[PersonalSchema]
    equipamiento: list[EquipamientoSchema]
    condicion_servicio: CondicionServicio
    # Libre, Reservada o EnEjecucion: se deriva de la mision activa, no se guarda
    compromiso: str

    @staticmethod
    def from_domain(unidad) -> "UnidadDetalleSchema":
        return UnidadDetalleSchema(
            identificador=unidad.identificador,
            base=BaseSchema.from_domain(unidad.base),
            jefe_id=unidad.jefe.identificador,
            vehiculo=VehiculoSchema.from_domain(unidad.vehiculo),
            dotacion=[PersonalSchema.from_domain(p)
                      for p in sorted(unidad.dotacion, key=lambda p: p.identificador)],
            equipamiento=[EquipamientoSchema.from_domain(e)
                          for e in sorted(unidad.equipamiento, key=lambda e: e.identificador)],
            condicion_servicio=unidad.condicion_servicio,
            compromiso=unidad.compromiso_actual(),
        )
