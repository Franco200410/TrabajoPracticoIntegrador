from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import obtener_usuario, obtener_servicio_recursos
from app.identidad.domain import Usuario
from app.recursos.domain import Competencia
from app.recursos.schemas import (
    BaseCrearSchema,
    BaseSchema,
    PersonalCrearSchema,
    PersonalSchema,
    VehiculoCrearSchema,
    VehiculoSchema,
    EquipamientoCrearSchema,
    EquipamientoSchema,
    UnidadCrearSchema,
    UnidadDetalleSchema,
    IntegranteSchema,
    VehiculoAsignarSchema,
    EquipoAsignarSchema,
    CondicionSchema,
    CompetenciaSchema,
    EstadoRecursoSchema,
)
from app.recursos.service import ServicioRecursos

router = APIRouter(tags=["recursos"])


# ----- Unidades -----
@router.get("/unidades")
def listar_unidades(usuario: Usuario = Depends(obtener_usuario),
                    service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> list[UnidadDetalleSchema]:
    return service.listar_unidades(usuario)


@router.get("/mi-unidad")
def obtener_mi_unidad(usuario: Usuario = Depends(obtener_usuario),
                      service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> UnidadDetalleSchema:
    return service.obtener_mi_unidad(usuario)


@router.get("/unidades/{unidad_id}")
def obtener_unidad(unidad_id: str,
                   usuario: Usuario = Depends(obtener_usuario),
                   service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> UnidadDetalleSchema:
    unidad = service.obtener_unidad(usuario, unidad_id)
    if unidad is None:
        raise HTTPException(status_code=404, detail="Unidad no encontrada")
    return unidad


@router.post("/unidades", status_code=201)
def crear_unidad(datos: UnidadCrearSchema,
                 usuario: Usuario = Depends(obtener_usuario),
                 service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> UnidadDetalleSchema:
    return service.crear_unidad(usuario, datos)


@router.post("/unidades/{unidad_id}/integrantes")
def agregar_integrante(unidad_id: str, datos: IntegranteSchema,
                       usuario: Usuario = Depends(obtener_usuario),
                       service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> UnidadDetalleSchema:
    return service.agregar_integrante(usuario, unidad_id, datos)


@router.delete("/unidades/{unidad_id}/integrantes/{personal_id}")
def retirar_integrante(unidad_id: str, personal_id: str,
                       usuario: Usuario = Depends(obtener_usuario),
                       service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> UnidadDetalleSchema:
    return service.retirar_integrante(usuario, unidad_id, personal_id)


@router.put("/unidades/{unidad_id}/vehiculo")
def reemplazar_vehiculo(unidad_id: str, datos: VehiculoAsignarSchema,
                        usuario: Usuario = Depends(obtener_usuario),
                        service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> UnidadDetalleSchema:
    return service.reemplazar_vehiculo(usuario, unidad_id, datos)


@router.post("/unidades/{unidad_id}/equipamiento")
def agregar_equipamiento(unidad_id: str, datos: EquipoAsignarSchema,
                         usuario: Usuario = Depends(obtener_usuario),
                         service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> UnidadDetalleSchema:
    return service.agregar_equipamiento(usuario, unidad_id, datos)


@router.delete("/unidades/{unidad_id}/equipamiento/{equipo_id}")
def retirar_equipamiento(unidad_id: str, equipo_id: str,
                         usuario: Usuario = Depends(obtener_usuario),
                         service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> UnidadDetalleSchema:
    return service.retirar_equipamiento(usuario, unidad_id, equipo_id)


@router.put("/unidades/{unidad_id}/condicion")
def cambiar_condicion(unidad_id: str, datos: CondicionSchema,
                      usuario: Usuario = Depends(obtener_usuario),
                      service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> UnidadDetalleSchema:
    return service.cambiar_condicion(usuario, unidad_id, datos)


# ----- Catalogo de recursos -----
@router.get("/bases")
def listar_bases(usuario: Usuario = Depends(obtener_usuario),
                 service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> list[BaseSchema]:
    return service.listar_bases(usuario)


@router.post("/bases", status_code=201)
def registrar_base(datos: BaseCrearSchema,
                   usuario: Usuario = Depends(obtener_usuario),
                   service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> BaseSchema:
    return service.registrar_base(usuario, datos)


@router.get("/personal")
def listar_personal(usuario: Usuario = Depends(obtener_usuario),
                    service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> list[PersonalSchema]:
    return service.listar_personal(usuario)


@router.post("/personal", status_code=201)
def registrar_personal(datos: PersonalCrearSchema,
                       usuario: Usuario = Depends(obtener_usuario),
                       service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> PersonalSchema:
    return service.registrar_personal(usuario, datos)


@router.post("/personal/{personal_id}/competencias")
def agregar_competencia(personal_id: str, datos: CompetenciaSchema,
                        usuario: Usuario = Depends(obtener_usuario),
                        service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> PersonalSchema:
    return service.agregar_competencia(usuario, personal_id, datos)


@router.delete("/personal/{personal_id}/competencias/{competencia}")
def quitar_competencia(personal_id: str, competencia: Competencia,
                       usuario: Usuario = Depends(obtener_usuario),
                       service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> PersonalSchema:
    # La competencia llega en la ruta: al tiparla con el enum, FastAPI responde 422 si no pertenece al catalogo
    return service.quitar_competencia(usuario, personal_id, CompetenciaSchema(competencia=competencia))


@router.get("/vehiculos")
def listar_vehiculos(usuario: Usuario = Depends(obtener_usuario),
                     service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> list[VehiculoSchema]:
    return service.listar_vehiculos(usuario)


@router.post("/vehiculos", status_code=201)
def registrar_vehiculo(datos: VehiculoCrearSchema,
                       usuario: Usuario = Depends(obtener_usuario),
                       service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> VehiculoSchema:
    return service.registrar_vehiculo(usuario, datos)


@router.put("/vehiculos/{vehiculo_id}/estado")
def cambiar_estado_vehiculo(vehiculo_id: str, datos: EstadoRecursoSchema,
                            usuario: Usuario = Depends(obtener_usuario),
                            service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> VehiculoSchema:
    return service.cambiar_estado_vehiculo(usuario, vehiculo_id, datos)


@router.get("/equipamiento")
def listar_equipamiento(usuario: Usuario = Depends(obtener_usuario),
                        service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> list[EquipamientoSchema]:
    return service.listar_equipamiento(usuario)


@router.post("/equipamiento", status_code=201)
def registrar_equipamiento(datos: EquipamientoCrearSchema,
                           usuario: Usuario = Depends(obtener_usuario),
                           service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> EquipamientoSchema:
    return service.registrar_equipamiento(usuario, datos)


@router.put("/equipamiento/{equipo_id}/estado")
def cambiar_estado_equipamiento(equipo_id: str, datos: EstadoRecursoSchema,
                                usuario: Usuario = Depends(obtener_usuario),
                                service: ServicioRecursos = Depends(obtener_servicio_recursos)) -> EquipamientoSchema:
    return service.cambiar_estado_equipamiento(usuario, equipo_id, datos)
