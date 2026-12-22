import re
import pytest
from fastapi.testclient import TestClient

from app.internal import seguridad
from app.main import app

# Tests de la interfaz grafica: la aplicacion completa con repositorios en memoria.
# El cliente sigue las redirecciones y guarda la cookie de sesion, como un navegador

CLAVE = "clave-de-la-gui"


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("CRCE_REPOSITORIOS", "memoria")
    monkeypatch.setenv("CRCE_CLAVE_DEMO", CLAVE)
    # Pocas iteraciones de hash: se prueba la interfaz, no la demora del hash
    monkeypatch.setattr(seguridad, "ITERACIONES", 1000)
    with TestClient(app) as cliente:
        yield cliente


def ingresar(cliente, usuario):
    respuesta = cliente.post("/gui/login", data={"username": usuario, "password": CLAVE})
    assert respuesta.status_code == 200
    return respuesta

def ultimoTramo(respuesta):
    # Identificador al final de la URL a la que se redirigio (por ejemplo /gui/avisos/AV-1a2b3c4d)
    return respuesta.url.path.rstrip("/").split("/")[-1]

def textoVisible(respuesta):
    return re.sub(r"\s+", " ", respuesta.text)

#--------------------------------------  Sesion
def test_sin_sesion_redirige_al_login(cliente):
    respuesta = cliente.get("/gui/avisos")
    assert respuesta.url.path == "/gui/login"

def test_contrasena_incorrecta_muestra_el_motivo(cliente):
    respuesta = cliente.post("/gui/login", data={"username": "O1", "password": "otra"})
    assert respuesta.status_code == 401
    assert "Usuario o contrasena incorrectos" in respuesta.text

def test_cada_perfil_entra_a_su_pagina_de_inicio(cliente):
    assert ingresar(cliente, "R1").url.path == "/gui/avisos"
    assert ingresar(cliente, "RR1").url.path == "/gui/unidades"
    assert ingresar(cliente, "J1").url.path == "/gui/mi-unidad"
    assert ingresar(cliente, "S1").url.path == "/gui/emergencias"
    pagina = textoVisible(ingresar(cliente, "O1"))
    assert "Luis Operador" in pagina and "Operador" in pagina

def test_salir_cierra_la_sesion(cliente):
    ingresar(cliente, "O1")
    assert cliente.post("/gui/salir").url.path == "/gui/login"
    assert cliente.get("/gui/emergencias").url.path == "/gui/login"

#--------------------------------------  Permisos y mensajes
def test_un_reportante_no_ve_las_unidades(cliente):
    ingresar(cliente, "R1")
    respuesta = cliente.get("/gui/unidades")
    assert respuesta.status_code == 403
    assert "no puede realizar esta operacion" in respuesta.text

def test_el_menu_depende_del_perfil(cliente):
    pagina = ingresar(cliente, "R1").text
    assert "Mis avisos" in pagina
    assert "/gui/unidades" not in pagina
    assert "/gui/historial" not in pagina

def test_un_dato_invalido_vuelve_con_un_mensaje_comprensible(cliente):
    ingresar(cliente, "R1")
    respuesta = cliente.post("/gui/avisos", data={"ubicacion": "Centro", "tipo": "INUNDACION",
                                                  "gravedad_estimada": "ALTA", "descripcion": "   "})
    assert respuesta.url.path == "/gui/avisos"
    assert "No se pudo completar la operación" in respuesta.text

def test_historial_con_intervalo_invertido(cliente):
    ingresar(cliente, "S1")
    respuesta = cliente.get("/gui/historial", params={"desde": "2026-12-31T10:00", "hasta": "2026-12-01T10:00"})
    assert respuesta.status_code == 200
    assert "no puede ser posterior" in respuesta.text

#--------------------------------------  PV19 Demostracion integral
def test_pv19_recorrido_completo_de_los_cinco_perfiles(cliente):
    # Reportante: registra el aviso
    ingresar(cliente, "R1")
    respuesta = cliente.post("/gui/avisos", data={"ubicacion": "Barrio Costanero", "tipo": "INUNDACION",
                                                  "gravedad_estimada": "ALTA", "descripcion": "Agua en las casas"})
    aviso = ultimoTramo(respuesta)
    assert "Aviso registrado" in respuesta.text and "Pendiente" in respuesta.text

    # Operador: lo ve entre los pendientes, lo acepta y crea una mision de rescate
    ingresar(cliente, "O1")
    assert aviso in cliente.get("/gui/avisos", params={"estado": "Pendiente"}).text
    respuesta = cliente.post(f"/gui/avisos/{aviso}/aceptacion",
                             data={"tipo_confirmado": "INUNDACION", "gravedad_confirmada": "ALTA"})
    emergencia = ultimoTramo(respuesta)
    assert respuesta.url.path == f"/gui/emergencias/{emergencia}"
    respuesta = cliente.post(f"/gui/emergencias/{emergencia}/misiones",
                             data={"tipo_mision": "RESCATE", "objetivo": "Rescatar vecinos", "cantidad_evacuados": ""})
    mision = ultimoTramo(respuesta)
    # U2 tiene un solo rescatista: la asignacion se rechaza con el motivo y la mision sigue pendiente
    respuesta = cliente.post(f"/gui/misiones/{mision}/asignacion", data={"unidad_id": "U2"})
    assert "No se pudo completar la operación" in respuesta.text
    assert "Pendiente" in respuesta.text

    # Responsable de recursos: suma a Hugo (rescatista libre) a U2
    ingresar(cliente, "RR1")
    respuesta = cliente.post("/gui/unidades/U2/integrantes", data={"personal_id": "P8"})
    assert "Integrante agregado" in respuesta.text

    # Operador: ahora U2 cumple los requisitos
    ingresar(cliente, "O1")
    respuesta = cliente.post(f"/gui/misiones/{mision}/asignacion", data={"unidad_id": "U2"})
    assert "Unidad asignada" in respuesta.text
    assert "Asignada" in respuesta.text

    # Jefe de U2: la ve en su unidad, la inicia, registra una novedad y la finaliza
    respuesta = ingresar(cliente, "J2")
    assert mision in respuesta.text
    assert "Iniciar misión" in cliente.get(f"/gui/misiones/{mision}").text
    assert "Misión iniciada" in cliente.post(f"/gui/misiones/{mision}/inicio").text
    assert "Novedad registrada" in cliente.post(f"/gui/misiones/{mision}/novedades",
                                                data={"texto": "Tres personas rescatadas"}).text
    respuesta = cliente.post(f"/gui/misiones/{mision}/finalizacion",
                             data={"resultado": "SATISFACTORIO", "tareas_realizadas": "Rescate completo"})
    assert respuesta.url.path == "/gui/mi-unidad"
    assert "Misión finalizada" in respuesta.text

    # Otro jefe no ve esa mision
    ingresar(cliente, "J1")
    assert cliente.get(f"/gui/misiones/{mision}").status_code == 404

    # Supervisor: cierra la emergencia y consulta el historial
    ingresar(cliente, "S1")
    respuesta = cliente.post(f"/gui/emergencias/{emergencia}/cierre")
    assert "Emergencia cerrada" in respuesta.text
    historial = cliente.get("/gui/historial", params={"recurso_id": emergencia}).text
    for operacion in ("CREAR_EMERGENCIA", "CREAR_MISION", "ASIGNAR_MISION", "INICIAR_MISION", "REGISTRAR_NOVEDAD",
                      "FINALIZAR_MISION", "CERRAR_EMERGENCIA"):
        assert operacion in historial

    # Reportante: sigue su aviso con la vista restringida, sin misiones ni recursos
    ingresar(cliente, "R1")
    pagina = textoVisible(cliente.get(f"/gui/avisos/{aviso}"))
    assert "Estado de la emergencia" in pagina
    assert "Cerrada" in pagina
    assert mision not in pagina
