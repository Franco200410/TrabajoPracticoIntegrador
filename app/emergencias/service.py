from app.avisos.domain import Operador
from app.bitacora.domain import PerfilUsuario
from app.comun.domain import CatalogoInvalidoError, DatoInvalidoError
from app.comun.errores import NoEncontradoError, PermisoDenegadoError
from app.emergencias.domain import (
    EstadoEmergencia,
    JefeUnidad,
    Supervisor,
    MisionEvacuacion,
    MisionRescate,
    MisionAsistenciaSanitaria,
    MisionPendiente,
    MisionAsignada,
    MisionEnEjecucion,
    MisionFinalizada,
    MisionCancelada,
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

    # CU-21: el supervisor ve todas las emergencias; las abiertas primero, por prioridad
    def listar_emergencias(self, usuario, estado=None):
        usuario.exigir_perfil(PerfilUsuario.SUPERVISOR)
        abiertas = ()
        cerradas = ()
        if estado is None or estado == EstadoEmergencia.ABIERTA:
            abiertas = emergenciasAbiertasPorPrioridad(self._emergencias.listar_abiertas())
        if estado is None or estado == EstadoEmergencia.CERRADA:
            cerradas = tuple(self._emergencias.listar_cerradas())
        return [EmergenciaResumenSchema.from_domain(emergencia) for emergencia in abiertas + cerradas]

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
        emergencia = self._emergencias.obtener(emergencia_id)
        if emergencia is None:
            raise NoEncontradoError(f"No existe la emergencia {emergencia_id}")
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

    # CU-20: la emergencia verifica la regla de cierre (seccion 7.2); cerrada ya no vuelve a abrirse
    def cerrar_emergencia(self, usuario, emergencia_id):
        usuario.exigir_perfil(PerfilUsuario.SUPERVISOR)
        emergencia = self._emergencias.obtener(emergencia_id)
        if emergencia is None:
            raise NoEncontradoError(f"No existe la emergencia {emergencia_id}")
        ahora = self._reloj.ahora()
        Supervisor(usuario.identificador, usuario.nombre).cerrar_emergencia(emergencia, ahora)
        self._emergencias.guardar(emergencia)
        self._bitacora.registrar(usuario, ahora, "CERRAR_EMERGENCIA", [("EMERGENCIA", emergencia.identificador)],
                                 [("estado", EstadoEmergencia.ABIERTA.value, emergencia.estado.value)])
        return EmergenciaDetalleSchema.from_domain(emergencia)


class ServicioMisiones:
    # Ciclo de vida de las misiones: el operador asigna, reasigna y cancela; el jefe ejecuta.
    # Cada operacion carga la emergencia (la mision es parte de ella) y la guarda completa
    def __init__(self, repositorio_emergencias, repositorio_recursos, bitacora, reloj):
        self._emergencias = repositorio_emergencias
        self._recursos = repositorio_recursos
        self._bitacora = bitacora
        self._reloj = reloj

    def obtener_mision(self, usuario, mision_id):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR, PerfilUsuario.SUPERVISOR, PerfilUsuario.JEFE_UNIDAD)
        emergencia = self._emergencias.obtener_por_mision(mision_id)
        if emergencia is None:
            return None
        mision = _buscarMision(emergencia, mision_id)
        # Un jefe solo ve las misiones de su propia unidad; las demas se informan como inexistentes
        if usuario.tiene_perfil(PerfilUsuario.JEFE_UNIDAD) and not self._es_de_su_unidad(usuario, mision):
            return None
        return MisionDetalleSchema.from_domain(mision)

    # CU-09: la mision y la unidad verifican disponibilidad y requisitos; si algo falla no se guarda nada
    def asignar_unidad(self, usuario, mision_id, datos):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR)
        emergencia, mision = self._mision(mision_id)
        unidad = self._unidad(datos.unidad_id)
        ahora = self._reloj.ahora()
        Operador(usuario.identificador, usuario.nombre).asignar_unidad(mision, unidad, ahora)
        self._emergencias.guardar(emergencia)
        self._bitacora.registrar(usuario, ahora, "ASIGNAR_MISION",
                                 [("MISION", mision_id), ("UNIDAD", unidad.identificador),
                                  ("EMERGENCIA", emergencia.identificador)],
                                 [("estado", "Pendiente", mision.estado.nombre), ("unidad", "", unidad.identificador)])
        return MisionDetalleSchema.from_domain(mision)

    # CU-10: la reasignacion identifica las unidades anterior y nueva (seccion 9 del enunciado)
    def reasignar_unidad(self, usuario, mision_id, datos):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR)
        emergencia, mision = self._mision(mision_id)
        nueva = self._unidad(datos.unidad_id)
        anterior = mision.unidad_asignada()
        ahora = self._reloj.ahora()
        Operador(usuario.identificador, usuario.nombre).reasignar_unidad(mision, nueva, ahora)
        self._emergencias.guardar(emergencia)
        self._bitacora.registrar(usuario, ahora, "REASIGNAR_MISION",
                                 [("MISION", mision_id), ("UNIDAD", anterior.identificador),
                                  ("UNIDAD", nueva.identificador), ("EMERGENCIA", emergencia.identificador)],
                                 [("unidad", anterior.identificador, nueva.identificador)])
        return MisionDetalleSchema.from_domain(mision)

    # CU-21: todas las misiones de todas las emergencias, con filtros opcionales
    def listar_misiones(self, usuario, estado=None, unidad_id=None):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR, PerfilUsuario.SUPERVISOR)
        if estado is not None and estado not in _ESTADOS_MISION:
            raise DatoInvalidoError(f"El estado de mision {estado} no existe")
        misiones = []
        for emergencia in self._emergencias.listar_todas():
            for mision in emergencia.misiones:
                detalle = MisionDetalleSchema.from_domain(mision)
                if estado is not None and detalle.estado != estado:
                    continue
                if unidad_id is not None and detalle.unidad_id != unidad_id:
                    continue
                misiones.append(detalle)
        return sorted(misiones, key=lambda detalle: detalle.fecha_creacion, reverse=True)

    # CU-11: el estado de la mision decide si puede cancelarse y libera la unidad si la tenia
    def cancelar_mision(self, usuario, mision_id):
        usuario.exigir_perfil(PerfilUsuario.OPERADOR)
        emergencia, mision = self._mision(mision_id)
        estado_anterior = mision.estado.nombre
        unidad = mision.unidad_asignada()
        ahora = self._reloj.ahora()
        Operador(usuario.identificador, usuario.nombre).cancelar_mision(mision, ahora)
        self._emergencias.guardar(emergencia)
        recursos = [("MISION", mision_id), ("EMERGENCIA", emergencia.identificador)]
        if unidad is not None:
            recursos.append(("UNIDAD", unidad.identificador))
        self._bitacora.registrar(usuario, ahora, "CANCELAR_MISION", recursos,
                                 [("estado", estado_anterior, mision.estado.nombre)])
        return MisionDetalleSchema.from_domain(mision)

    # CU-12: el jefe consulta las misiones asignadas o en ejecucion de su unidad
    def listar_misiones_de_mi_unidad(self, usuario):
        usuario.exigir_perfil(PerfilUsuario.JEFE_UNIDAD)
        unidad = self._unidad_del_jefe(usuario)
        misiones = self._emergencias.listar_misiones_activas_de_unidad(unidad.identificador)
        return [MisionDetalleSchema.from_domain(mision) for mision in misiones]

    # CU-13 a CU-16: el estado de la mision verifica que el jefe sea el de la unidad asignada
    def iniciar_mision(self, usuario, mision_id):
        jefe = self._jefe(usuario)
        emergencia, mision = self._mision(mision_id)
        unidad = mision.unidad_asignada()
        ahora = self._reloj.ahora()
        jefe.iniciar_mision(mision, ahora)
        self._emergencias.guardar(emergencia)
        self._bitacora.registrar(usuario, ahora, "INICIAR_MISION",
                                 [("MISION", mision_id), ("UNIDAD", unidad.identificador),
                                  ("EMERGENCIA", emergencia.identificador)],
                                 [("estado", "Asignada", mision.estado.nombre)])
        return MisionDetalleSchema.from_domain(mision)

    def rechazar_mision(self, usuario, mision_id, datos):
        jefe = self._jefe(usuario)
        emergencia, mision = self._mision(mision_id)
        unidad = mision.unidad_asignada()
        ahora = self._reloj.ahora()
        jefe.rechazar_mision(mision, datos.justificacion, ahora)
        self._emergencias.guardar(emergencia)
        self._bitacora.registrar(usuario, ahora, "RECHAZAR_MISION",
                                 [("MISION", mision_id), ("UNIDAD", unidad.identificador),
                                  ("EMERGENCIA", emergencia.identificador)],
                                 [("estado", "Asignada", mision.estado.nombre), ("unidad", unidad.identificador, "")],
                                 datos.justificacion)
        return MisionDetalleSchema.from_domain(mision)

    def registrar_novedad(self, usuario, mision_id, datos):
        jefe = self._jefe(usuario)
        emergencia, mision = self._mision(mision_id)
        ahora = self._reloj.ahora()
        jefe.agregar_novedad(mision, datos.texto, ahora)
        unidad = mision.unidad_asignada()
        self._emergencias.guardar(emergencia)
        self._bitacora.registrar(usuario, ahora, "REGISTRAR_NOVEDAD",
                                 [("MISION", mision_id), ("UNIDAD", unidad.identificador),
                                  ("EMERGENCIA", emergencia.identificador)],
                                 [("novedades", str(len(mision.novedades) - 1), str(len(mision.novedades)))])
        return MisionDetalleSchema.from_domain(mision)

    def finalizar_mision(self, usuario, mision_id, datos):
        jefe = self._jefe(usuario)
        emergencia, mision = self._mision(mision_id)
        unidad = mision.unidad_asignada()
        ahora = self._reloj.ahora()
        jefe.finalizar_mision(mision, datos.resultado, datos.tareas_realizadas, ahora)
        self._emergencias.guardar(emergencia)
        self._bitacora.registrar(usuario, ahora, "FINALIZAR_MISION",
                                 [("MISION", mision_id), ("UNIDAD", unidad.identificador),
                                  ("EMERGENCIA", emergencia.identificador)],
                                 [("estado", "EnEjecucion", mision.estado.nombre),
                                  ("resultado", "", mision.estado.resultado.value)])
        return MisionDetalleSchema.from_domain(mision)

    # ----- Uso interno -----
    def _mision(self, mision_id):
        emergencia = self._emergencias.obtener_por_mision(mision_id)
        if emergencia is None:
            raise NoEncontradoError(f"No existe la mision {mision_id}")
        return emergencia, _buscarMision(emergencia, mision_id)

    def _unidad(self, unidad_id):
        unidad = self._recursos.obtener_unidad(unidad_id)
        if unidad is None:
            raise NoEncontradoError(f"No existe la unidad {unidad_id}")
        return unidad

    def _jefe(self, usuario):
        # La cuenta de jefe se vincula con un integrante del personal: es el objeto JefeUnidad del dominio
        usuario.exigir_perfil(PerfilUsuario.JEFE_UNIDAD)
        personal = None
        if usuario.personal_id is not None:
            personal = self._recursos.obtener_personal(usuario.personal_id)
        if personal is None:
            raise PermisoDenegadoError("La cuenta de jefe no esta vinculada con un integrante del personal")
        return JefeUnidad(usuario.identificador, usuario.nombre, personal)

    def _unidad_del_jefe(self, usuario):
        unidad = None
        if usuario.personal_id is not None:
            unidad = self._recursos.obtener_unidad_por_jefe(usuario.personal_id)
        if unidad is None:
            raise PermisoDenegadoError("No tenes una unidad a cargo")
        return unidad

    def _es_de_su_unidad(self, usuario, mision):
        if usuario.personal_id is None:
            return False
        unidad = self._recursos.obtener_unidad_por_jefe(usuario.personal_id)
        if unidad is None:
            return False
        asignada = mision.unidad_asignada()
        return asignada is not None and asignada.identificador == unidad.identificador


# Estados validos para filtrar misiones: los nombres que define cada clase de estado
_ESTADOS_MISION = (MisionPendiente.nombre, MisionAsignada.nombre, MisionEnEjecucion.nombre,
                   MisionFinalizada.nombre, MisionCancelada.nombre)

def _buscarMision(emergencia, mision_id):
    for mision in emergencia.misiones:
        if mision.identificador == mision_id:
            return mision
    raise NoEncontradoError(f"No existe la mision {mision_id}")
