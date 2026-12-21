from fastapi import APIRouter, Depends, HTTPException

from app.avisos.schemas import (
    AvisoCrearSchema,
    AvisoDetalleSchema,
    NotaCrearSchema,
    AceptacionSchema,
    DescarteSchema,
)
from app.avisos.service import ServicioAvisos
from app.dependencies import obtener_usuario, obtener_servicio_avisos
from app.identidad.domain import Usuario

# Router fino: traduce HTTP, llama al service y devuelve schemas.
# Se usa def (no async def) porque PyMongo es sincronico: FastAPI lo corre en un hilo aparte
router = APIRouter(prefix="/avisos", tags=["avisos"])


@router.post("", status_code=201)
def registrar_aviso(datos: AvisoCrearSchema,
                    usuario: Usuario = Depends(obtener_usuario),
                    service: ServicioAvisos = Depends(obtener_servicio_avisos)) -> AvisoDetalleSchema:
    return service.registrar_aviso(usuario, datos)


@router.get("")
def listar_avisos(estado: str | None = None,
                  usuario: Usuario = Depends(obtener_usuario),
                  service: ServicioAvisos = Depends(obtener_servicio_avisos)) -> list[AvisoDetalleSchema]:
    # Una lista vacia es un resultado valido: 200 con []
    return service.listar_avisos(usuario, estado)


@router.get("/{aviso_id}")
def obtener_aviso(aviso_id: str,
                  usuario: Usuario = Depends(obtener_usuario),
                  service: ServicioAvisos = Depends(obtener_servicio_avisos)) -> AvisoDetalleSchema:
    aviso = service.obtener_aviso(usuario, aviso_id)
    if aviso is None:
        raise HTTPException(status_code=404, detail="Aviso no encontrado")
    return aviso


@router.post("/{aviso_id}/notas", status_code=201)
def agregar_nota(aviso_id: str, datos: NotaCrearSchema,
                 usuario: Usuario = Depends(obtener_usuario),
                 service: ServicioAvisos = Depends(obtener_servicio_avisos)) -> AvisoDetalleSchema:
    return service.agregar_nota(usuario, aviso_id, datos)


@router.post("/{aviso_id}/aceptacion", status_code=201)
def aceptar_aviso(aviso_id: str, datos: AceptacionSchema,
                  usuario: Usuario = Depends(obtener_usuario),
                  service: ServicioAvisos = Depends(obtener_servicio_avisos)) -> AvisoDetalleSchema:
    # 201: la aceptacion crea una emergencia; su identificador viaja en evaluacion.emergencia_id
    return service.aceptar_aviso(usuario, aviso_id, datos)


@router.post("/{aviso_id}/descarte")
def descartar_aviso(aviso_id: str, datos: DescarteSchema,
                    usuario: Usuario = Depends(obtener_usuario),
                    service: ServicioAvisos = Depends(obtener_servicio_avisos)) -> AvisoDetalleSchema:
    return service.descartar_aviso(usuario, aviso_id, datos)
