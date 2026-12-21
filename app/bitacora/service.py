from app.bitacora.domain import RegistroOperacion, ReferenciaRecurso, DetalleCambio, PerfilUsuario
from app.bitacora.schemas import RegistroSchema
from app.comun.domain import DatoInvalidoError
from app.comun.errores import PermisoDenegadoError
from app.internal.reloj import normalizarFecha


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


class ServicioHistorial:
    # CU-22: solo lectura. Cada perfil ve la parte de la bitacora que le corresponde
    def __init__(self, repositorio_bitacora, repositorio_recursos):
        self._bitacora = repositorio_bitacora
        self._recursos = repositorio_recursos

    def consultar(self, usuario, recurso_id=None, operacion=None, desde=None, hasta=None):
        usuario.exigir_perfil(PerfilUsuario.SUPERVISOR, PerfilUsuario.OPERADOR, PerfilUsuario.JEFE_UNIDAD)
        desde = normalizarFecha(desde)
        hasta = normalizarFecha(hasta)
        if desde is not None and hasta is not None and desde > hasta:
            raise DatoInvalidoError("La fecha desde no puede ser posterior a la fecha hasta")
        if operacion is not None:
            operacion = operacion.strip().upper()
        registros = self._bitacora.consultar(recurso_id, operacion, desde, hasta)
        # El supervisor ve todo; los otros perfiles, solo su alcance
        if usuario.tiene_perfil(PerfilUsuario.OPERADOR):
            registros = [registro for registro in registros if _afectaATipo(registro, _TIPOS_COORDINACION)]
        elif usuario.tiene_perfil(PerfilUsuario.JEFE_UNIDAD):
            unidad = ReferenciaRecurso("UNIDAD", self._unidad_del_jefe(usuario))
            registros = [registro for registro in registros
                         if unidad in registro.recursos and _afectaATipo(registro, ("MISION",))]
        return [RegistroSchema.from_domain(registro) for registro in registros]

    # ----- Uso interno -----
    def _unidad_del_jefe(self, usuario):
        unidad = None
        if usuario.personal_id is not None:
            unidad = self._recursos.obtener_unidad_por_jefe(usuario.personal_id)
        if unidad is None:
            raise PermisoDenegadoError("No tenes una unidad a cargo")
        return unidad.identificador


# El operador coordina avisos, emergencias y misiones: no ve la administracion de recursos
_TIPOS_COORDINACION = ("AVISO", "EMERGENCIA", "MISION")

def _afectaATipo(registro, tipos):
    for recurso in registro.recursos:
        if recurso.tipo in tipos:
            return True
    return False
