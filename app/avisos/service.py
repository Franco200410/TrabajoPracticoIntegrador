from app.avisos.domain import Reportante, Operador
from app.avisos.schemas import AvisoDetalleSchema
from app.bitacora.domain import PerfilUsuario
from app.comun.errores import NoEncontradoError


class ServicioAvisos:
    def __init__(self, repositorio_avisos, repositorio_emergencias, bitacora, reloj, generador_ids):
        self._avisos = repositorio_avisos
        self._emergencias = repositorio_emergencias
        self._bitacora = bitacora
        self._reloj = reloj
        self._ids = generador_ids

    # CU-01: el reportante registra un aviso, que nace pendiente
    def registrar_aviso(self, usuario, datos):
        usuario.exigir_perfil(PerfilUsuario.REPORTANTE)
        reportante = Reportante(usuario.identificador, usuario.nombre)
        ahora = self._reloj.ahora()
        aviso = reportante.registrar_aviso(self._ids.nuevo("AV"), datos.ubicacion, datos.tipo,
                                           datos.gravedad_estimada, datos.descripcion, ahora)
        self._avisos.guardar(aviso)
        self._bitacora.registrar(usuario, ahora, "REGISTRAR_AVISO", [("AVISO", aviso.identificador)],
                                 [("estado", "", aviso.estado.nombre)])
        return AvisoDetalleSchema.from_domain(aviso)

    # CU-02: el dominio rechaza notas de otro reportante o sobre avisos ya evaluados
    def agregar_nota(self, usuario, aviso_id, datos):
        usuario.exigir_perfil(PerfilUsuario.REPORTANTE)
        aviso = self._obtener(aviso_id)
        reportante = Reportante(usuario.identificador, usuario.nombre)
        reportante.agregar_nota(aviso, datos.texto, self._reloj.ahora())
        self._avisos.guardar(aviso)
        return AvisoDetalleSchema.from_domain(aviso)

    # CU-03: el reportante ve solo los propios; operador y supervisor ven todos
    def listar_avisos(self, usuario, estado=None):
        usuario.exigir_perfil(PerfilUsuario.REPORTANTE, PerfilUsuario.OPERADOR, PerfilUsuario.SUPERVISOR)
        if usuario.tiene_perfil(PerfilUsuario.REPORTANTE):
            avisos = self._avisos.listar_por_reportante(usuario.identificador)
        else:
            avisos = self._avisos.listar(estado)
        return [AvisoDetalleSchema.from_domain(aviso) for aviso in avisos]

    def obtener_aviso(self, usuario, aviso_id):
        usuario.exigir_perfil(PerfilUsuario.REPORTANTE, PerfilUsuario.OPERADOR, PerfilUsuario.SUPERVISOR)
        aviso = self._avisos.obtener(aviso_id)
        if aviso is None:
            return None
        # Un aviso ajeno se informa como inexistente: no se revela que existe
        if usuario.tiene_perfil(PerfilUsuario.REPORTANTE) and aviso.reportante.identificador != usuario.identificador:
            return None
        return AvisoDetalleSchema.from_domain(aviso)

    # CU-05: aceptar crea la emergencia; se guardan ambos solo si el dominio acepto
    def aceptar_aviso(self, usuario, aviso_id, datos):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR)
        aviso = self._obtener(aviso_id)
        operador = Operador(usuario.identificador, usuario.nombre)
        ahora = self._reloj.ahora()
        emergencia = operador.aceptar(aviso, datos.tipo_confirmado, datos.gravedad_confirmada,
                                      ahora, self._ids.nuevo("EM"))
        self._avisos.guardar(aviso)
        self._emergencias.guardar(emergencia)
        self._bitacora.registrar(usuario, ahora, "ACEPTAR_AVISO",
                                 [("AVISO", aviso.identificador), ("EMERGENCIA", emergencia.identificador)],
                                 [("estado", "Pendiente", aviso.estado.nombre),
                                  ("tipo", aviso.tipo.value, emergencia.tipo.value),
                                  ("gravedad", aviso.gravedad_estimada.value, emergencia.gravedad.value)])
        self._bitacora.registrar(usuario, ahora, "CREAR_EMERGENCIA",
                                 [("EMERGENCIA", emergencia.identificador), ("AVISO", aviso.identificador)],
                                 [("estado", "", emergencia.estado.value)])
        return AvisoDetalleSchema.from_domain(aviso)

    # CU-06: el descarte exige justificacion, que queda como motivo en la bitacora
    def descartar_aviso(self, usuario, aviso_id, datos):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR)
        aviso = self._obtener(aviso_id)
        operador = Operador(usuario.identificador, usuario.nombre)
        ahora = self._reloj.ahora()
        operador.descartar(aviso, datos.justificacion, ahora)
        self._avisos.guardar(aviso)
        self._bitacora.registrar(usuario, ahora, "DESCARTAR_AVISO", [("AVISO", aviso.identificador)],
                                 [("estado", "Pendiente", aviso.estado.nombre)], datos.justificacion)
        return AvisoDetalleSchema.from_domain(aviso)

    def _obtener(self, aviso_id):
        aviso = self._avisos.obtener(aviso_id)
        if aviso is None:
            raise NoEncontradoError(f"No existe el aviso {aviso_id}")
        return aviso
