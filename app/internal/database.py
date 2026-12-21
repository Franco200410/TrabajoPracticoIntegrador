import os

from dotenv import load_dotenv
from pymongo import MongoClient


class DatabaseConnection:
    # Se configura desde variables de entorno; MongoClient no abre la conexion
    # hasta la primera operacion, asi que crear el objeto no bloquea el arranque
    def __init__(self):
        # Fuera de Docker, load_dotenv() toma los valores de un .env local
        load_dotenv()
        host = os.getenv("MONGO_HOST", "localhost")
        puerto = int(os.getenv("MONGO_PORT", "27017"))
        usuario = os.getenv("MONGO_USER", "root")
        clave = os.getenv("MONGO_PASSWORD", "example")
        nombre_base = os.getenv("MONGO_DB", "crce")
        self._cliente = MongoClient(host=host, port=puerto, username=usuario, password=clave)
        self._base = self._cliente[nombre_base]

    def coleccion(self, nombre):
        return self._base[nombre]

    def cerrar(self):
        self._cliente.close()
