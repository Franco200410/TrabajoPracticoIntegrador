from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import obtener_usuario, obtener_servicio_emergencias
from app.emergencias.schemas import (
    EmergenciaResumenSchema,
    EmergenciaDetalleSchema,
    EmergenciaVistaReportanteSchema,
    MisionCrearSchema,
    MisionDetalleSchema,
)
from app.emergencias.service import ServicioEmergencias
from app.identidad.domain import Usuario

# Emergencias y misiones comparten router: la mision forma parte del agregado emergencia
router = APIRouter(tags=["emergencias y misiones"])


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


@router.get("/misiones/{mision_id}")
def obtener_mision(mision_id: str,
                   usuario: Usuario = Depends(obtener_usuario),
                   service: ServicioEmergencias = Depends(obtener_servicio_emergencias)) -> MisionDetalleSchema:
    mision = service.obtener_mision(usuario, mision_id)
    if mision is None:
        raise HTTPException(status_code=404, detail="Mision no encontrada")
    return mision


@router.post("/misiones/{mision_id}/cancelacion")
def cancelar_mision(mision_id: str,
                    usuario: Usuario = Depends(obtener_usuario),
                    service: ServicioEmergencias = Depends(obtener_servicio_emergencias)) -> MisionDetalleSchema:
    return service.cancelar_mision(usuario, mision_id)
