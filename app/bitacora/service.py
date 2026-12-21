from app.bitacora.domain import RegistroOperacion, ReferenciaRecurso, DetalleCambio


class ServicioBitacora:
    def __init__(self, repositorio, generador_ids):
        self._repositorio = repositorio
        self._ids = generador_ids

    def registrar(self, usuario, fecha_hora, operacion, recursos, cambios=(), motivo=""):
        # Se llama recien despues de que el dominio acepto la operacion:
        # un rechazo nunca deja un registro de exito
        referencias = tuple(ReferenciaRecurso(tipo, identificador) for tipo, identificador in recursos)
        detalles = tuple(DetalleCambio(atributo, anterior, nuevo) for atributo, anterior, nuevo in cambios)
        registro = RegistroOperacion(self._ids.nuevo("RG"), usuario.identificador, usuario.perfil,
                                     fecha_hora, operacion, referencias, detalles, motivo, "OK")
        self._repositorio.agregar(registro)
