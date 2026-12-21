from fastapi import APIRouter, Depends, HTTPException

from app.emergencias.domain import EstadoEmergencia
from app.dependencies import obtener_usuario, obtener_servicio_emergencias, obtener_servicio_misiones
from app.emergencias.schemas import (
    EmergenciaResumenSchema,
    EmergenciaDetalleSchema,
    EmergenciaVistaReportanteSchema,
    MisionCrearSchema,
    MisionDetalleSchema,
    AsignacionSchema,
    RechazoSchema,
    NovedadCrearSchema,
    FinalizacionSchema,
)
from app.emergencias.service import ServicioEmergencias, ServicioMisiones
from app.identidad.domain import Usuario

# Emergencias y misiones comparten router: la mision forma parte del agregado emergencia
router = APIRouter(tags=["emergencias y misiones"])


# ----- Emergencias -----
@router.get("/emergencias")
def listar_emergencias(estado: EstadoEmergencia | None = None,
                       usuario: Usuario = Depends(obtener_usuario),
                       service: ServicioEmergencias = Depends(obtener_servicio_emergencias)
                       ) -> list[EmergenciaResumenSchema]:
    return service.listar_emergencias(usuario, estado)


@router.get("/emergencias/abiertas")
def listar_emergencias_abiertas(usuario: Usuario = Depends(obtener_usuario),
                                service: ServicioEmergencias = Depends(obtener_servicio_emergencias)
                                ) -> list[EmergenciaResumenSchema]:
    return service.listar_abiertas(usuario)


@router.get("/emergencias/{emergencia_id}")
def obtener_emergencia(emergencia_id: str,
                       usuario: Usuario = Depends(obtener_usuario),
                       service: ServicioEmergencias = Depends(obtener_servicio_emergencias)
                       ) -> EmergenciaDetalleSchema:
    emergencia = service.obtener_emergencia(usuario, emergencia_id)
    if emergencia is None:
        raise HTTPException(status_code=404, detail="Emergencia no encontrada")
    return emergencia


@router.get("/avisos/{aviso_id}/emergencia")
def obtener_emergencia_de_mi_aviso(aviso_id: str,
                                   usuario: Usuario = Depends(obtener_usuario),
                                   service: ServicioEmergencias = Depends(obtener_servicio_emergencias)
                                   ) -> EmergenciaVistaReportanteSchema:
    emergencia = service.obtener_vista_reportante(usuario, aviso_id)
    if emergencia is None:
        raise HTTPException(status_code=404, detail="El aviso no tiene una emergencia que puedas consultar")
    return emergencia


@router.post("/emergencias/{emergencia_id}/misiones", status_code=201)
def crear_mision(emergencia_id: str, datos: MisionCrearSchema,
                 usuario: Usuario = Depends(obtener_usuario),
                 service: ServicioEmergencias = Depends(obtener_servicio_emergencias)) -> MisionDetalleSchema:
    return service.crear_mision(usuario, emergencia_id, datos)


@router.post("/emergencias/{emergencia_id}/cierre")
def cerrar_emergencia(emergencia_id: str,
                      usuario: Usuario = Depends(obtener_usuario),
                      service: ServicioEmergencias = Depends(obtener_servicio_emergencias)
                      ) -> EmergenciaDetalleSchema:
    return service.cerrar_emergencia(usuario, emergencia_id)


# ----- Misiones: consulta y operaciones del operador -----
@router.get("/mi-unidad/misiones")
def listar_misiones_de_mi_unidad(usuario: Usuario = Depends(obtener_usuario),
                                 service: ServicioMisiones = Depends(obtener_servicio_misiones)
                                 ) -> list[MisionDetalleSchema]:
    return service.listar_misiones_de_mi_unidad(usuario)


@router.get("/misiones")
def listar_misiones(estado: str | None = None, unidad_id: str | None = None,
                    usuario: Usuario = Depends(obtener_usuario),
                    service: ServicioMisiones = Depends(obtener_servicio_misiones)) -> list[MisionDetalleSchema]:
    return service.listar_misiones(usuario, estado, unidad_id)


@router.get("/misiones/{mision_id}")
def obtener_mision(mision_id: str,
                   usuario: Usuario = Depends(obtener_usuario),
                   service: ServicioMisiones = Depends(obtener_servicio_misiones)) -> MisionDetalleSchema:
    mision = service.obtener_mision(usuario, mision_id)
    if mision is None:
        raise HTTPException(status_code=404, detail="Mision no encontrada")
    return mision


@router.post("/misiones/{mision_id}/asignacion")
def asignar_unidad(mision_id: str, datos: AsignacionSchema,
                   usuario: Usuario = Depends(obtener_usuario),
                   service: ServicioMisiones = Depends(obtener_servicio_misiones)) -> MisionDetalleSchema:
    return service.asignar_unidad(usuario, mision_id, datos)


@router.post("/misiones/{mision_id}/reasignacion")
def reasignar_unidad(mision_id: str, datos: AsignacionSchema,
                     usuario: Usuario = Depends(obtener_usuario),
                     service: ServicioMisiones = Depends(obtener_servicio_misiones)) -> MisionDetalleSchema:
    return service.reasignar_unidad(usuario, mision_id, datos)


@router.post("/misiones/{mision_id}/cancelacion")
def cancelar_mision(mision_id: str,
                    usuario: Usuario = Depends(obtener_usuario),
                    service: ServicioMisiones = Depends(obtener_servicio_misiones)) -> MisionDetalleSchema:
    return service.cancelar_mision(usuario, mision_id)


# ----- Misiones: jefe de unidad -----
@router.post("/misiones/{mision_id}/inicio")
def iniciar_mision(mision_id: str,
                   usuario: Usuario = Depends(obtener_usuario),
                   service: ServicioMisiones = Depends(obtener_servicio_misiones)) -> MisionDetalleSchema:
    return service.iniciar_mision(usuario, mision_id)


@router.post("/misiones/{mision_id}/rechazo")
def rechazar_mision(mision_id: str, datos: RechazoSchema,
                    usuario: Usuario = Depends(obtener_usuario),
                    service: ServicioMisiones = Depends(obtener_servicio_misiones)) -> MisionDetalleSchema:
    return service.rechazar_mision(usuario, mision_id, datos)


@router.post("/misiones/{mision_id}/novedades", status_code=201)
def registrar_novedad(mision_id: str, datos: NovedadCrearSchema,
                      usuario: Usuario = Depends(obtener_usuario),
                      service: ServicioMisiones = Depends(obtener_servicio_misiones)) -> MisionDetalleSchema:
    return service.registrar_novedad(usuario, mision_id, datos)


@router.post("/misiones/{mision_id}/finalizacion")
def finalizar_mision(mision_id: str, datos: FinalizacionSchema,
                     usuario: Usuario = Depends(obtener_usuario),
                     service: ServicioMisiones = Depends(obtener_servicio_misiones)) -> MisionDetalleSchema:
    return service.finalizar_mision(usuario, mision_id, datos)
