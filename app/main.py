import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI

from app.avisos.router import router as avisos_router
from app.bitacora.router import router as bitacora_router
from app.comun.domain import CrceError
from app.emergencias.router import router as emergencias_router
from app.gui.router import router as gui_router, mostrarErrorGui
from app.identidad.router import router as identidad_router
from app.recursos.router import router as recursos_router
from app.internal.carga_inicial import cargarCuentasDemo, cargarRecursosDemo
from app.internal.database import DatabaseConnection
from app.internal.errores_http import manejarErrorDeNegocio
from app.internal.repositorios import crearRepositoriosEnMemoria, crearRepositoriosMongo, crearIndicesMongo
from app.internal.seguridad import HasheadorContrasenas


@asynccontextmanager
async def lifespan(app: FastAPI):
    # La base se conecta al arrancar la API, no al importar el modulo.
    # CRCE_REPOSITORIOS=memoria permite levantarla sin MongoDB (los datos se pierden al reiniciar)
    load_dotenv()
    clave_demo = os.getenv("CRCE_CLAVE_DEMO")
    if clave_demo is None or clave_demo.strip() == "":
        raise RuntimeError("Falta la variable CRCE_CLAVE_DEMO con la contrasena de las cuentas de demo")
    conexion = None
    if os.getenv("CRCE_REPOSITORIOS", "mongo") == "memoria":
        repositorios = crearRepositoriosEnMemoria()
        app.state.crear_repositorios = lambda: repositorios
    else:
        conexion = DatabaseConnection()
        crearIndicesMongo(conexion)
        app.state.crear_repositorios = lambda: crearRepositoriosMongo(conexion)
    # Carga inicial reproducible: cuentas de demo y unidades con sus recursos
    iniciales = app.state.crear_repositorios()
    cargarCuentasDemo(iniciales.cuentas, HasheadorContrasenas(), clave_demo)
    cargarRecursosDemo(iniciales.recursos)
    yield
    if conexion is not None:
        conexion.cerrar()


app = FastAPI(title="CRCE - Centro Regional de Coordinacion de Emergencias", lifespan=lifespan)

async def manejarError(request, error):
    # Todos los errores de negocio pasan por un unico traductor: la API responde JSON
    # y la interfaz grafica muestra una pagina o vuelve al inicio de sesion
    if request.url.path.startswith("/gui"):
        return mostrarErrorGui(request, error)
    return await manejarErrorDeNegocio(request, error)


app.add_exception_handler(CrceError, manejarError)

app.include_router(identidad_router)
app.include_router(avisos_router)
app.include_router(emergencias_router)
app.include_router(recursos_router)
app.include_router(bitacora_router)
app.include_router(gui_router)


@app.get("/")
def raiz():
    return {"servicio": "CRCE", "documentacion": "/docs", "interfaz": "/gui"}
