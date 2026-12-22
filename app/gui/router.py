from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.avisos.schemas import AvisoCrearSchema, NotaCrearSchema, AceptacionSchema, DescarteSchema
from app.avisos.service import ServicioAvisos
from app.bitacora.domain import PerfilUsuario
from app.bitacora.service import ServicioHistorial
from app.comun.domain import CrceError, DatoInvalidoError, TipoSituacion, Gravedad
from app.comun.errores import NoAutenticadoError, NoEncontradoError
from app.dependencies import (
    obtener_servicio_identidad,
    obtener_servicio_avisos,
    obtener_servicio_emergencias,
    obtener_servicio_misiones,
    obtener_servicio_recursos,
    obtener_servicio_historial,
)
from app.emergencias.domain import EstadoEmergencia, ResultadoMision
from app.emergencias.schemas import (
    MisionCrearSchema,
    AsignacionSchema,
    RechazoSchema,
    NovedadCrearSchema,
    FinalizacionSchema,
)
from app.emergencias.service import ServicioEmergencias, ServicioMisiones
from app.identidad.service import ServicioIdentidad, DURACION_SESION
from app.internal.errores_http import codigoHttp
from app.recursos.domain import Competencia, CondicionServicio, EstadoRecurso, CategoriaEquipo
from app.recursos.schemas import (
    BaseCrearSchema,
    PersonalCrearSchema,
    VehiculoCrearSchema,
    EquipamientoCrearSchema,
    UnidadCrearSchema,
    IntegranteSchema,
    VehiculoAsignarSchema,
    EquipoAsignarSchema,
    CondicionSchema,
    CompetenciaSchema,
    EstadoRecursoSchema,
)
from app.recursos.service import ServicioRecursos

# Interfaz grafica: paginas HTML generadas en el servidor con plantillas Jinja2.
# Es otra capa de presentacion sobre los mismos services que usa la API: las reglas de negocio
# y los permisos se verifican en el mismo lugar, la interfaz solo muestra y envia formularios
router = APIRouter(prefix="/gui", include_in_schema=False)
plantillas = Jinja2Templates(directory=Path(__file__).parent / "plantillas")

COOKIE_SESION = "crce_sesion"
# Argentina no usa horario de verano: la interfaz muestra las fechas en UTC-3
ZONA_INTERFAZ = timezone(timedelta(hours=-3))

ESTADOS_AVISO = ("Pendiente", "Aceptado", "Descartado")
ESTADOS_MISION = ("Pendiente", "Asignada", "EnEjecucion", "Finalizada", "Cancelada")
TIPOS_MISION = ("EVACUACION", "RESCATE", "ASISTENCIA_SANITARIA")
CATEGORIAS_VEHICULO = ("TRANSPORTE_PERSONAS", "RESCATE", "AMBULANCIA")

# Lo que ve cada perfil en el menu; la primera opcion es su pagina de inicio
_MENU = {
    PerfilUsuario.REPORTANTE: (("Mis avisos", "/gui/avisos"),),
    PerfilUsuario.OPERADOR: (("Avisos pendientes", "/gui/avisos?estado=Pendiente"),
                             ("Emergencias abiertas", "/gui/emergencias"),
                             ("Misiones", "/gui/misiones"),
                             ("Unidades", "/gui/unidades"),
                             ("Historial", "/gui/historial")),
    PerfilUsuario.RESPONSABLE_RECURSOS: (("Unidades", "/gui/unidades"),
                                         ("Recursos", "/gui/recursos")),
    PerfilUsuario.JEFE_UNIDAD: (("Mi unidad", "/gui/mi-unidad"),
                                ("Historial", "/gui/historial")),
    PerfilUsuario.SUPERVISOR: (("Emergencias", "/gui/emergencias"),
                               ("Misiones", "/gui/misiones"),
                               ("Avisos", "/gui/avisos"),
                               ("Unidades", "/gui/unidades"),
                               ("Recursos", "/gui/recursos"),
                               ("Historial", "/gui/historial")),
}


# ----- Filtros para las plantillas -----
def fechaLocal(momento):
    # El sistema guarda UTC sin zona; la interfaz muestra la hora de Argentina
    if momento is None:
        return "-"
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.astimezone(ZONA_INTERFAZ).strftime("%d/%m/%Y %H:%M")

# Textos con tilde para algunos valores de los catalogos; el resto se arma a partir del valor
_TEXTOS = {
    "INUNDACION": "Inundación",
    "EVACUACION": "Evacuación",
    "ASISTENCIA_SANITARIA": "Asistencia sanitaria",
    "CONDUCCION": "Conducción",
    "TRANSPORTE_PERSONAS": "Transporte de personas",
    "EQUIPO_RESCATE": "Equipo de rescate",
    "JEFE_UNIDAD": "Jefe de unidad",
    "RESPONSABLE_RECURSOS": "Responsable de recursos",
    "MISION": "Misión",
    "VEHICULO": "Vehículo",
    "EnEjecucion": "En ejecución",
}

def textoLegible(valor):
    # ACCIDENTE_VIAL se muestra como "Accidente vial"; EnEjecucion como "En ejecucion"
    if valor is None:
        return "-"
    if isinstance(valor, Enum):
        valor = valor.value
    texto = str(valor)
    if texto in _TEXTOS:
        return _TEXTOS[texto]
    if texto.isupper():
        return texto.replace("_", " ").capitalize()
    return texto

plantillas.env.filters["fecha"] = fechaLocal
plantillas.env.filters["legible"] = textoLegible


# ----- Sesion de la interfaz -----
def obtener_usuario_gui(request: Request, service: ServicioIdentidad = Depends(obtener_servicio_identidad)):
    # El token de la sesion viaja en una cookie HttpOnly: el navegador lo envia solo y
    # el JavaScript de una pagina no puede leerlo
    token = request.cookies.get(COOKIE_SESION)
    if token is None:
        raise NoAutenticadoError("")
    return service.usuario_de_token(token)


def mostrarErrorGui(request, error):
    # Lo llama el manejador de errores de main.py para las rutas de /gui
    if isinstance(error, NoAutenticadoError):
        destino = "/gui/login"
        # Si habia una cookie, la sesion vencio o se cerro: se avisa al volver al login
        if request.cookies.get(COOKIE_SESION) is not None:
            destino = destino + "?" + urlencode({"error": "La sesión venció o se cerró. Volvé a iniciarla."})
        respuesta = RedirectResponse(destino, status_code=303)
        respuesta.delete_cookie(COOKIE_SESION)
        return respuesta
    return plantillas.TemplateResponse(request, "error.html", {"usuario": None, "menu": (), "detalle": str(error)},
                                       status_code=codigoHttp(error))


@router.get("/login")
def ver_login(request: Request):
    return plantillas.TemplateResponse(request, "login.html", {"usuario": None, "menu": (),
                                                              "error": request.query_params.get("error")})


@router.post("/login")
def iniciar_sesion(request: Request, username: str = Form(""), password: str = Form(""),
                   service: ServicioIdentidad = Depends(obtener_servicio_identidad)):
    try:
        sesion = service.iniciar_sesion(username, password)
    except NoAutenticadoError as error:
        return plantillas.TemplateResponse(request, "login.html", {"usuario": None, "menu": (), "error": str(error),
                                                                  "username": username}, status_code=401)
    respuesta = RedirectResponse("/gui", status_code=303)
    # La cookie dura lo mismo que la sesion; samesite=lax evita que otro sitio envie formularios con ella
    respuesta.set_cookie(COOKIE_SESION, sesion.access_token, httponly=True, samesite="lax",
                         max_age=int(DURACION_SESION.total_seconds()))
    return respuesta


@router.post("/salir")
def cerrar_sesion(request: Request, usuario=Depends(obtener_usuario_gui),
                  service: ServicioIdentidad = Depends(obtener_servicio_identidad)):
    service.cerrar_sesion(request.cookies.get(COOKIE_SESION))
    respuesta = RedirectResponse("/gui/login", status_code=303)
    respuesta.delete_cookie(COOKIE_SESION)
    return respuesta


@router.get("")
def inicio(usuario=Depends(obtener_usuario_gui)):
    return RedirectResponse(_MENU[usuario.perfil][0][1], status_code=303)


# ----- Avisos (CU-01 a CU-06) -----
@router.get("/avisos")
def ver_avisos(request: Request, estado: str = "", usuario=Depends(obtener_usuario_gui),
               service: ServicioAvisos = Depends(obtener_servicio_avisos)):
    filtro = estado if estado in ESTADOS_AVISO else None
    avisos = service.listar_avisos(usuario, filtro)
    return _pagina(request, "avisos.html", usuario, avisos=avisos, estado=filtro, estados=ESTADOS_AVISO,
                   tipos=TipoSituacion, gravedades=Gravedad)


@router.post("/avisos")
def registrar_aviso(ubicacion: str = Form(""), tipo: str = Form(""), gravedad_estimada: str = Form(""),
                    descripcion: str = Form(""), usuario=Depends(obtener_usuario_gui),
                    service: ServicioAvisos = Depends(obtener_servicio_avisos)):
    return _accion("/gui/avisos",
                   lambda: service.registrar_aviso(usuario, AvisoCrearSchema(
                       ubicacion=ubicacion, tipo=tipo, gravedad_estimada=gravedad_estimada, descripcion=descripcion)),
                   "Aviso registrado", lambda aviso: f"/gui/avisos/{aviso.identificador}")


@router.get("/avisos/{aviso_id}")
def ver_aviso(request: Request, aviso_id: str, usuario=Depends(obtener_usuario_gui),
              service: ServicioAvisos = Depends(obtener_servicio_avisos),
              servicio_emergencias: ServicioEmergencias = Depends(obtener_servicio_emergencias)):
    aviso = _existente(service.obtener_aviso(usuario, aviso_id), f"No existe el aviso {aviso_id}")
    # El reportante sigue su emergencia con la vista restringida (CU-04)
    vista = None
    if usuario.tiene_perfil(PerfilUsuario.REPORTANTE) and aviso.estado == "Aceptado":
        vista = servicio_emergencias.obtener_vista_reportante(usuario, aviso_id)
    return _pagina(request, "aviso.html", usuario, aviso=aviso, vista=vista, tipos=TipoSituacion, gravedades=Gravedad)


@router.post("/avisos/{aviso_id}/notas")
def agregar_nota(aviso_id: str, texto: str = Form(""), usuario=Depends(obtener_usuario_gui),
                 service: ServicioAvisos = Depends(obtener_servicio_avisos)):
    return _accion(f"/gui/avisos/{aviso_id}",
                   lambda: service.agregar_nota(usuario, aviso_id, NotaCrearSchema(texto=texto)), "Nota agregada")


@router.post("/avisos/{aviso_id}/aceptacion")
def aceptar_aviso(aviso_id: str, tipo_confirmado: str = Form(""), gravedad_confirmada: str = Form(""),
                  usuario=Depends(obtener_usuario_gui), service: ServicioAvisos = Depends(obtener_servicio_avisos)):
    return _accion(f"/gui/avisos/{aviso_id}",
                   lambda: service.aceptar_aviso(usuario, aviso_id, AceptacionSchema(
                       tipo_confirmado=tipo_confirmado, gravedad_confirmada=gravedad_confirmada)),
                   "Aviso aceptado: se creó la emergencia",
                   lambda aviso: f"/gui/emergencias/{aviso.evaluacion.emergencia_id}")


@router.post("/avisos/{aviso_id}/descarte")
def descartar_aviso(aviso_id: str, justificacion: str = Form(""), usuario=Depends(obtener_usuario_gui),
                    service: ServicioAvisos = Depends(obtener_servicio_avisos)):
    return _accion(f"/gui/avisos/{aviso_id}",
                   lambda: service.descartar_aviso(usuario, aviso_id, DescarteSchema(justificacion=justificacion)),
                   "Aviso descartado")


# ----- Emergencias (CU-07, CU-08, CU-20, CU-21) -----
@router.get("/emergencias")
def ver_emergencias(request: Request, estado: str = "", usuario=Depends(obtener_usuario_gui),
                    service: ServicioEmergencias = Depends(obtener_servicio_emergencias)):
    filtro = _opcion(EstadoEmergencia, estado)
    # El supervisor ve todas (con filtro); el operador, las abiertas por prioridad
    if usuario.tiene_perfil(PerfilUsuario.SUPERVISOR):
        emergencias = service.listar_emergencias(usuario, filtro)
    else:
        emergencias = service.listar_abiertas(usuario)
    return _pagina(request, "emergencias.html", usuario, emergencias=emergencias, estado=filtro,
                   estados=EstadoEmergencia)


@router.get("/emergencias/{emergencia_id}")
def ver_emergencia(request: Request, emergencia_id: str, usuario=Depends(obtener_usuario_gui),
                   service: ServicioEmergencias = Depends(obtener_servicio_emergencias)):
    emergencia = _existente(service.obtener_emergencia(usuario, emergencia_id),
                            f"No existe la emergencia {emergencia_id}")
    return _pagina(request, "emergencia.html", usuario, emergencia=emergencia, tipos_mision=TIPOS_MISION)


@router.post("/emergencias/{emergencia_id}/misiones")
def crear_mision(emergencia_id: str, tipo_mision: str = Form(""), objetivo: str = Form(""),
                 cantidad_evacuados: str = Form(""), usuario=Depends(obtener_usuario_gui),
                 service: ServicioEmergencias = Depends(obtener_servicio_emergencias)):
    return _accion(f"/gui/emergencias/{emergencia_id}",
                   lambda: service.crear_mision(usuario, emergencia_id, MisionCrearSchema(
                       tipo_mision=tipo_mision, objetivo=objetivo,
                       cantidad_evacuados=_enteroOpcional(cantidad_evacuados, "La cantidad de evacuados"))),
                   "Misión creada", lambda mision: f"/gui/misiones/{mision.identificador}")


@router.post("/emergencias/{emergencia_id}/cierre")
def cerrar_emergencia(emergencia_id: str, usuario=Depends(obtener_usuario_gui),
                      service: ServicioEmergencias = Depends(obtener_servicio_emergencias)):
    return _accion(f"/gui/emergencias/{emergencia_id}",
                   lambda: service.cerrar_emergencia(usuario, emergencia_id), "Emergencia cerrada")


# ----- Misiones (CU-09 a CU-16, CU-21) -----
@router.get("/misiones")
def ver_misiones(request: Request, estado: str = "", unidad_id: str = "", usuario=Depends(obtener_usuario_gui),
                 service: ServicioMisiones = Depends(obtener_servicio_misiones)):
    filtro_estado = estado if estado in ESTADOS_MISION else None
    filtro_unidad = unidad_id.strip() or None
    misiones = service.listar_misiones(usuario, filtro_estado, filtro_unidad)
    return _pagina(request, "misiones.html", usuario, misiones=misiones, estado=filtro_estado,
                   unidad_id=filtro_unidad, estados=ESTADOS_MISION)


@router.get("/misiones/{mision_id}")
def ver_mision(request: Request, mision_id: str, usuario=Depends(obtener_usuario_gui),
               service: ServicioMisiones = Depends(obtener_servicio_misiones),
               servicio_recursos: ServicioRecursos = Depends(obtener_servicio_recursos)):
    mision = _existente(service.obtener_mision(usuario, mision_id), f"No existe la mision {mision_id}")
    # El operador elige la unidad viendo su compromiso y su condicion
    unidades = []
    if usuario.tiene_perfil(PerfilUsuario.OPERADOR):
        unidades = servicio_recursos.listar_unidades(usuario)
    return _pagina(request, "mision.html", usuario, mision=mision, unidades=unidades, resultados=ResultadoMision)


@router.post("/misiones/{mision_id}/asignacion")
def asignar_unidad(mision_id: str, unidad_id: str = Form(""), usuario=Depends(obtener_usuario_gui),
                   service: ServicioMisiones = Depends(obtener_servicio_misiones)):
    return _accion(f"/gui/misiones/{mision_id}",
                   lambda: service.asignar_unidad(usuario, mision_id, AsignacionSchema(unidad_id=unidad_id)),
                   "Unidad asignada")


@router.post("/misiones/{mision_id}/reasignacion")
def reasignar_unidad(mision_id: str, unidad_id: str = Form(""), usuario=Depends(obtener_usuario_gui),
                     service: ServicioMisiones = Depends(obtener_servicio_misiones)):
    return _accion(f"/gui/misiones/{mision_id}",
                   lambda: service.reasignar_unidad(usuario, mision_id, AsignacionSchema(unidad_id=unidad_id)),
                   "Unidad reasignada")


@router.post("/misiones/{mision_id}/cancelacion")
def cancelar_mision(mision_id: str, usuario=Depends(obtener_usuario_gui),
                    service: ServicioMisiones = Depends(obtener_servicio_misiones)):
    return _accion(f"/gui/misiones/{mision_id}", lambda: service.cancelar_mision(usuario, mision_id),
                   "Misión cancelada")


@router.post("/misiones/{mision_id}/inicio")
def iniciar_mision(mision_id: str, usuario=Depends(obtener_usuario_gui),
                   service: ServicioMisiones = Depends(obtener_servicio_misiones)):
    return _accion(f"/gui/misiones/{mision_id}", lambda: service.iniciar_mision(usuario, mision_id),
                   "Misión iniciada")


@router.post("/misiones/{mision_id}/rechazo")
def rechazar_mision(mision_id: str, justificacion: str = Form(""), usuario=Depends(obtener_usuario_gui),
                    service: ServicioMisiones = Depends(obtener_servicio_misiones)):
    # Tras el rechazo la mision ya no es de la unidad del jefe: vuelve a su pagina
    return _accion(f"/gui/misiones/{mision_id}",
                   lambda: service.rechazar_mision(usuario, mision_id, RechazoSchema(justificacion=justificacion)),
                   "Misión rechazada: volvió a pendiente", lambda mision: "/gui/mi-unidad")


@router.post("/misiones/{mision_id}/novedades")
def registrar_novedad(mision_id: str, texto: str = Form(""), usuario=Depends(obtener_usuario_gui),
                      service: ServicioMisiones = Depends(obtener_servicio_misiones)):
    return _accion(f"/gui/misiones/{mision_id}",
                   lambda: service.registrar_novedad(usuario, mision_id, NovedadCrearSchema(texto=texto)),
                   "Novedad registrada")


@router.post("/misiones/{mision_id}/finalizacion")
def finalizar_mision(mision_id: str, resultado: str = Form(""), tareas_realizadas: str = Form(""),
                     usuario=Depends(obtener_usuario_gui), service: ServicioMisiones = Depends(obtener_servicio_misiones)):
    return _accion(f"/gui/misiones/{mision_id}",
                   lambda: service.finalizar_mision(usuario, mision_id, FinalizacionSchema(
                       resultado=resultado, tareas_realizadas=tareas_realizadas)),
                   "Misión finalizada", lambda mision: "/gui/mi-unidad")


@router.get("/mi-unidad")
def ver_mi_unidad(request: Request, usuario=Depends(obtener_usuario_gui),
                  servicio_recursos: ServicioRecursos = Depends(obtener_servicio_recursos),
                  service: ServicioMisiones = Depends(obtener_servicio_misiones)):
    unidad = servicio_recursos.obtener_mi_unidad(usuario)
    misiones = service.listar_misiones_de_mi_unidad(usuario)
    return _pagina(request, "mi_unidad.html", usuario, unidad=unidad, misiones=misiones)


# ----- Unidades y recursos (CU-17 a CU-19) -----
@router.get("/unidades")
def ver_unidades(request: Request, usuario=Depends(obtener_usuario_gui),
                 service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    unidades = service.listar_unidades(usuario)
    catalogo = None
    if usuario.tiene_perfil(PerfilUsuario.RESPONSABLE_RECURSOS):
        catalogo = _catalogo(service, usuario)
    return _pagina(request, "unidades.html", usuario, unidades=unidades, catalogo=catalogo)


@router.post("/unidades")
def crear_unidad(base_id: str = Form(""), jefe_id: str = Form(""), vehiculo_id: str = Form(""),
                 dotacion_ids: list[str] = Form([]), equipamiento_ids: list[str] = Form([]),
                 usuario=Depends(obtener_usuario_gui), service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion("/gui/unidades",
                   lambda: service.crear_unidad(usuario, UnidadCrearSchema(
                       base_id=base_id, jefe_id=jefe_id, vehiculo_id=vehiculo_id, dotacion_ids=dotacion_ids,
                       equipamiento_ids=equipamiento_ids)),
                   "Unidad creada", lambda unidad: f"/gui/unidades/{unidad.identificador}")


@router.get("/unidades/{unidad_id}")
def ver_unidad(request: Request, unidad_id: str, usuario=Depends(obtener_usuario_gui),
               service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    unidad = _existente(service.obtener_unidad(usuario, unidad_id), f"No existe la unidad {unidad_id}")
    catalogo = None
    if usuario.tiene_perfil(PerfilUsuario.RESPONSABLE_RECURSOS):
        catalogo = _catalogo(service, usuario)
    return _pagina(request, "unidad.html", usuario, unidad=unidad, catalogo=catalogo, condiciones=CondicionServicio)


@router.post("/unidades/{unidad_id}/integrantes")
def agregar_integrante(unidad_id: str, personal_id: str = Form(""), usuario=Depends(obtener_usuario_gui),
                       service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion(f"/gui/unidades/{unidad_id}",
                   lambda: service.agregar_integrante(usuario, unidad_id, IntegranteSchema(personal_id=personal_id)),
                   "Integrante agregado")


@router.post("/unidades/{unidad_id}/integrantes/{personal_id}/retiro")
def retirar_integrante(unidad_id: str, personal_id: str, usuario=Depends(obtener_usuario_gui),
                       service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion(f"/gui/unidades/{unidad_id}",
                   lambda: service.retirar_integrante(usuario, unidad_id, personal_id), "Integrante retirado")


@router.post("/unidades/{unidad_id}/vehiculo")
def reemplazar_vehiculo(unidad_id: str, vehiculo_id: str = Form(""), usuario=Depends(obtener_usuario_gui),
                        service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion(f"/gui/unidades/{unidad_id}",
                   lambda: service.reemplazar_vehiculo(usuario, unidad_id, VehiculoAsignarSchema(vehiculo_id=vehiculo_id)),
                   "Vehículo reemplazado")


@router.post("/unidades/{unidad_id}/equipamiento")
def agregar_equipamiento(unidad_id: str, equipo_id: str = Form(""), usuario=Depends(obtener_usuario_gui),
                         service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion(f"/gui/unidades/{unidad_id}",
                   lambda: service.agregar_equipamiento(usuario, unidad_id, EquipoAsignarSchema(equipo_id=equipo_id)),
                   "Equipamiento agregado")


@router.post("/unidades/{unidad_id}/equipamiento/{equipo_id}/retiro")
def retirar_equipamiento(unidad_id: str, equipo_id: str, usuario=Depends(obtener_usuario_gui),
                         service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion(f"/gui/unidades/{unidad_id}",
                   lambda: service.retirar_equipamiento(usuario, unidad_id, equipo_id), "Equipamiento retirado")


@router.post("/unidades/{unidad_id}/condicion")
def cambiar_condicion(unidad_id: str, condicion: str = Form(""), usuario=Depends(obtener_usuario_gui),
                      service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion(f"/gui/unidades/{unidad_id}",
                   lambda: service.cambiar_condicion(usuario, unidad_id, CondicionSchema(condicion=condicion)),
                   "Condición de servicio actualizada")


@router.get("/recursos")
def ver_recursos(request: Request, usuario=Depends(obtener_usuario_gui),
                 service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _pagina(request, "recursos.html", usuario, catalogo=_catalogo(service, usuario), competencias=Competencia,
                   categorias_vehiculo=CATEGORIAS_VEHICULO, categorias_equipo=CategoriaEquipo,
                   estados_recurso=EstadoRecurso)


@router.post("/bases")
def registrar_base(ubicacion: str = Form(""), usuario=Depends(obtener_usuario_gui),
                   service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion("/gui/recursos", lambda: service.registrar_base(usuario, BaseCrearSchema(ubicacion=ubicacion)),
                   "Base registrada")


@router.post("/personal")
def registrar_personal(nombre: str = Form(""), competencias: list[str] = Form([]),
                       usuario=Depends(obtener_usuario_gui), service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion("/gui/recursos",
                   lambda: service.registrar_personal(usuario, PersonalCrearSchema(nombre=nombre,
                                                                                   competencias=competencias)),
                   "Personal registrado")


@router.post("/personal/{personal_id}/competencias")
def agregar_competencia(personal_id: str, competencia: str = Form(""), usuario=Depends(obtener_usuario_gui),
                        service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion("/gui/recursos",
                   lambda: service.agregar_competencia(usuario, personal_id, CompetenciaSchema(competencia=competencia)),
                   "Competencia agregada")


@router.post("/personal/{personal_id}/competencias/{competencia}/retiro")
def quitar_competencia(personal_id: str, competencia: str, usuario=Depends(obtener_usuario_gui),
                       service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion("/gui/recursos",
                   lambda: service.quitar_competencia(usuario, personal_id, CompetenciaSchema(competencia=competencia)),
                   "Competencia quitada")


@router.post("/vehiculos")
def registrar_vehiculo(categoria: str = Form(""), capacidad_evacuados: str = Form(""),
                       usuario=Depends(obtener_usuario_gui), service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion("/gui/recursos",
                   lambda: service.registrar_vehiculo(usuario, VehiculoCrearSchema(
                       categoria=categoria,
                       capacidad_evacuados=_enteroOpcional(capacidad_evacuados, "La capacidad de evacuados"))),
                   "Vehículo registrado")


@router.post("/vehiculos/{vehiculo_id}/estado")
def cambiar_estado_vehiculo(vehiculo_id: str, estado: str = Form(""), usuario=Depends(obtener_usuario_gui),
                            service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion("/gui/recursos",
                   lambda: service.cambiar_estado_vehiculo(usuario, vehiculo_id, EstadoRecursoSchema(estado=estado)),
                   "Estado del vehículo actualizado")


@router.post("/equipamiento")
def registrar_equipamiento(categoria: str = Form(""), usuario=Depends(obtener_usuario_gui),
                           service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion("/gui/recursos",
                   lambda: service.registrar_equipamiento(usuario, EquipamientoCrearSchema(categoria=categoria)),
                   "Equipamiento registrado")


@router.post("/equipamiento/{equipo_id}/estado")
def cambiar_estado_equipamiento(equipo_id: str, estado: str = Form(""), usuario=Depends(obtener_usuario_gui),
                                service: ServicioRecursos = Depends(obtener_servicio_recursos)):
    return _accion("/gui/recursos",
                   lambda: service.cambiar_estado_equipamiento(usuario, equipo_id, EstadoRecursoSchema(estado=estado)),
                   "Estado del equipamiento actualizado")


# ----- Historial (CU-22) -----
@router.get("/historial")
def ver_historial(request: Request, recurso_id: str = "", operacion: str = "", desde: str = "", hasta: str = "",
                  usuario=Depends(obtener_usuario_gui), service: ServicioHistorial = Depends(obtener_servicio_historial)):
    error = None
    registros = []
    try:
        registros = service.consultar(usuario, recurso_id.strip() or None, operacion.strip() or None,
                                      _fechaDelFormulario(desde), _fechaDelFormulario(hasta))
    except DatoInvalidoError as invalido:
        error = str(invalido)
    return _pagina(request, "historial.html", usuario, registros=registros, error_filtro=error,
                   filtros={"recurso_id": recurso_id, "operacion": operacion, "desde": desde, "hasta": hasta})


# ----- Uso interno -----
def _pagina(request, plantilla, usuario, **datos):
    # Contexto comun a todas las paginas: usuario, menu de su perfil y mensajes de la ultima accion
    contexto = {"usuario": usuario, "menu": _MENU[usuario.perfil], "Perfil": PerfilUsuario,
                "mensaje": request.query_params.get("mensaje"), "error": request.query_params.get("error")}
    contexto.update(datos)
    return plantillas.TemplateResponse(request, plantilla, contexto)


def _accion(volver_a, accion, mensaje, ir_a=None):
    # Ejecuta un caso de uso desde un formulario (patron Post/Redirect/Get):
    # si se completa, redirige con un mensaje; si no, vuelve a la pagina con el motivo
    try:
        resultado = accion()
    except CrceError as error:
        return _redirigir(volver_a, error=str(error))
    except ValidationError as error:
        return _redirigir(volver_a, error=_textoDeValidacion(error))
    destino = volver_a
    if ir_a is not None:
        destino = ir_a(resultado)
    return _redirigir(destino, mensaje=mensaje)


def _redirigir(destino, **parametros):
    separador = "&" if "?" in destino else "?"
    return RedirectResponse(destino + separador + urlencode(parametros), status_code=303)


def _textoDeValidacion(error):
    # Los datos de un formulario que no respetan el schema (por ejemplo un catalogo vacio)
    campos = []
    for detalle in error.errors():
        campo = str(detalle["loc"][-1]).replace("_", " ")
        if campo not in campos:
            campos.append(campo)
    return "Revisá los datos ingresados: " + ", ".join(campos)


def _existente(valor, mensaje):
    if valor is None:
        raise NoEncontradoError(mensaje)
    return valor


def _opcion(catalogo, texto):
    # Un filtro vacio o desconocido se ignora
    for valor in catalogo:
        if valor.value == texto:
            return valor
    return None


def _enteroOpcional(texto, nombre):
    texto = texto.strip()
    if texto == "":
        return None
    if not texto.isdigit():
        raise DatoInvalidoError(f"{nombre} debe ser un numero entero positivo")
    return int(texto)


def _fechaDelFormulario(texto):
    # Un campo datetime-local llega como 2026-12-21T10:30, en hora de Argentina
    if texto.strip() == "":
        return None
    try:
        return datetime.fromisoformat(texto).replace(tzinfo=ZONA_INTERFAZ)
    except ValueError:
        raise DatoInvalidoError(f"La fecha {texto} no tiene un formato valido")


def _catalogo(service, usuario):
    # Recursos para los formularios del responsable; los libres son los que se pueden asignar
    personal = service.listar_personal(usuario)
    vehiculos = service.listar_vehiculos(usuario)
    equipamiento = service.listar_equipamiento(usuario)
    return {
        "bases": service.listar_bases(usuario),
        "personal": personal,
        "vehiculos": vehiculos,
        "equipamiento": equipamiento,
        "personal_libre": [p for p in personal if p.unidad_id is None],
        "vehiculos_libres": [v for v in vehiculos if v.unidad_id is None],
        "equipamiento_libre": [e for e in equipamiento if e.unidad_id is None],
    }
