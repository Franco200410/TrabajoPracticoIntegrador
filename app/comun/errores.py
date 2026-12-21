from app.comun.domain import CrceError


# Errores de la capa de aplicacion: no son reglas del dominio, pero heredan de
# CrceError para que el manejador central los traduzca a HTTP igual que al resto
class NoAutenticadoError(CrceError):
    pass

class PermisoDenegadoError(CrceError):
    pass

class NoEncontradoError(CrceError):
    pass
