from fastapi import Request
from fastapi.responses import JSONResponse

from app.comun.domain import DatoInvalidoError, JustificacionVaciaError
from app.comun.errores import NoAutenticadoError, PermisoDenegadoError, NoEncontradoError
from app.avisos.domain import ReportanteNoAutorizadoError
from app.emergencias.domain import JefeNoResponsableError

# Mapeo centralizado de errores de negocio a codigos HTTP.
# Se recorre en orden: el primer tipo que coincide define el codigo
_CODIGOS = (
    (NoAutenticadoError, 401),
    (PermisoDenegadoError, 403),
    (ReportanteNoAutorizadoError, 403),
    (JefeNoResponsableError, 403),
    (NoEncontradoError, 404),
    (DatoInvalidoError, 422),
    (JustificacionVaciaError, 422),
)
# Cualquier otra regla de negocio violada (estado o transicion no permitida) es un conflicto
_CODIGO_CONFLICTO = 409


def codigoHttp(error):
    for clase, codigo in _CODIGOS:
        if isinstance(error, clase):
            return codigo
    return _CODIGO_CONFLICTO


async def manejarErrorDeNegocio(request: Request, error):
    # El cliente recibe el motivo de negocio y el nombre del error, sin detalles internos
    return JSONResponse(status_code=codigoHttp(error),
                        content={"detail": str(error), "error": type(error).__name__})
