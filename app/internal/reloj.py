import uuid
from datetime import datetime, timezone


class Reloj:
    # El dominio no lee la hora del sistema: la recibe desde aca.
    # Hora UTC sin zona y con milisegundos, que es la precision que guarda Mongo
    def ahora(self):
        momento = datetime.now(timezone.utc)
        return momento.replace(tzinfo=None, microsecond=(momento.microsecond // 1000) * 1000)


class GeneradorIdentificadores:
    # Identificadores legibles para la demo y para Bruno, por ejemplo AV-3f2a9c1d
    def nuevo(self, prefijo):
        return f"{prefijo}-{uuid.uuid4().hex[:8]}"


def normalizarFecha(momento):
    # Una fecha recibida con zona horaria (por ejemplo 2026-12-01T09:00:00Z) se lleva
    # a la forma en que el sistema guarda las fechas: UTC sin zona
    if momento is None or momento.tzinfo is None:
        return momento
    return momento.astimezone(timezone.utc).replace(tzinfo=None)
