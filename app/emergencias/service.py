from app.avisos.domain import Operador
from app.bitacora.domain import PerfilUsuario
from app.comun.domain import CatalogoInvalidoError
from app.comun.errores import NoEncontradoError
from app.emergencias.domain import (
    MisionEvacuacion,
    MisionRescate,
    MisionAsistenciaSanitaria,
    emergenciasAbiertasPorPrioridad,
)
from app.emergencias.schemas import (
    EmergenciaResumenSchema,
    EmergenciaDetalleSchema,
    EmergenciaVistaReportanteSchema,
    MisionDetalleSchema,
)


class ServicioEmergencias:
    def __init__(self, repositorio_emergencias, repositorio_avisos, bitacora, reloj, generador_ids):
        self._emergencias = repositorio_emergencias
        self._avisos = repositorio_avisos
        self._bitacora = bitacora
        self._reloj = reloj
        self._ids = generador_ids

    # CU-07: la regla de prioridad vive en el dominio; el repositorio solo filtra las abiertas
    def listar_abiertas(self, usuario):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR, PerfilUsuario.SUPERVISOR)
        abiertas = emergenciasAbiertasPorPrioridad(self._emergencias.listar_abiertas())
        return [EmergenciaResumenSchema.from_domain(emergencia) for emergencia in abiertas]

    def obtener_emergencia(self, usuario, emergencia_id):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR, PerfilUsuario.SUPERVISOR)
        emergencia = self._emergencias.obtener(emergencia_id)
        if emergencia is None:
            return None
        return EmergenciaDetalleSchema.from_domain(emergencia)

    # CU-04: el reportante ve una vista restringida, solo de la emergencia de su propio aviso
    def obtener_vista_reportante(self, usuario, aviso_id):
        usuario.exigir_perfil(PerfilUsuario.REPORTANTE)
        aviso = self._avisos.obtener(aviso_id)
        if aviso is None or aviso.reportante.identificador != usuario.identificador:
            return None
        emergencia = self._emergencias.obtener_por_aviso(aviso_id)
        if emergencia is None:
            return None
        return EmergenciaVistaReportanteSchema.from_domain(emergencia)

    # CU-08: la emergencia verifica que este abierta y que la situacion admita el tipo de mision
    def crear_mision(self, usuario, emergencia_id, datos):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR)
        emergencia = self._obtener(emergencia_id)
        operador = Operador(usuario.identificador, usuario.nombre)
        ahora = self._reloj.ahora()
        identificador = self._ids.nuevo("MI")
        # Traduccion del tipo recibido por la API a la operacion de dominio correspondiente
        tipo = datos.tipo_mision.strip().upper()
        if tipo == MisionEvacuacion.tipo_mision:
            mision = operador.crear_mision_evacuacion(emergencia, identificador, datos.objetivo,
                                                      datos.cantidad_evacuados, ahora)
        elif tipo == MisionRescate.tipo_mision:
            mision = operador.crear_mision_rescate(emergencia, identificador, datos.objetivo, ahora)
        elif tipo == MisionAsistenciaSanitaria.tipo_mision:
            mision = operador.crear_mision_asistencia(emergencia, identificador, datos.objetivo, ahora)
        else:
            raise CatalogoInvalidoError(f"El tipo de mision {datos.tipo_mision} no pertenece al catalogo")
        self._emergencias.guardar(emergencia)
        self._bitacora.registrar(usuario, ahora, "CREAR_MISION",
                                 [("MISION", mision.identificador), ("EMERGENCIA", emergencia.identificador)],
                                 [("estado", "", mision.estado.nombre), ("tipoMision", "", mision.tipo_mision)])
        return MisionDetalleSchema.from_domain(mision)

    def obtener_mision(self, usuario, mision_id):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR, PerfilUsuario.SUPERVISOR)
        emergencia = self._emergencias.obtener_por_mision(mision_id)
        if emergencia is None:
            return None
        return MisionDetalleSchema.from_domain(_buscarMision(emergencia, mision_id))

    # CU-11: el estado de la mision decide si puede cancelarse y libera la unidad si la tenia
    def cancelar_mision(self, usuario, mision_id):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR)
        emergencia = self._emergencias.obtener_por_mision(mision_id)
        if emergencia is None:
            raise NoEncontradoError(f"No existe la mision {mision_id}")
        mision = _buscarMision(emergencia, mision_id)
        estado_anterior = mision.estado.nombre
        unidad = mision.unidad_asignada()
        ahora = self._reloj.ahora()
        Operador(usuario.identificador, usuario.nombre).cancelar_mision(mision, ahora)
        self._emergencias.guardar(emergencia)
        recursos = [("MISION", mision.identificador), ("EMERGENCIA", emergencia.identificador)]
        if unidad is not None:
            recursos.append(("UNIDAD", unidad.identificador))
        self._bitacora.registrar(usuario, ahora, "CANCELAR_MISION", recursos,
                                 [("estado", estado_anterior, mision.estado.nombre)])
        return MisionDetalleSchema.from_domain(mision)

    def _obtener(self, emergencia_id):
        emergencia = self._emergencias.obtener(emergencia_id)
        if emergencia is None:
            raise NoEncontradoError(f"No existe la emergencia {emergencia_id}")
        return emergencia


def _buscarMision(emergencia, mision_id):
    for mision in emergencia.misiones:
        if mision.identificador == mision_id:
            return mision
    raise NoEncontradoError(f"No existe la mision {mision_id}")
