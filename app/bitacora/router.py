from datetime import datetime

from fastapi import APIRouter, Depends

from app.bitacora.schemas import RegistroSchema
from app.bitacora.service import ServicioHistorial
from app.dependencies import obtener_usuario, obtener_servicio_historial
from app.identidad.domain import Usuario

router = APIRouter(tags=["historial"])


# CU-22: todos los filtros son opcionales; las fechas se reciben en formato ISO (2026-12-01T09:00:00)
@router.get("/historial")
def consultar_historial(recurso_id: str | None = None, operacion: str | None = None,
                        desde: datetime | None = None, hasta: datetime | None = None,
                        usuario: Usuario = Depends(obtener_usuario),
                        service: ServicioHistorial = Depends(obtener_servicio_historial)) -> list[RegistroSchema]:
    return service.consultar(usuario, recurso_id, operacion, desde, hasta)
