import hashlib
import hmac
import secrets

from app.comun.domain import validarTexto

# Todo con la libreria estandar de Python: no se agregan dependencias para la seguridad

# Iteraciones de PBKDF2-HMAC-SHA256 recomendadas por OWASP. Hacen lento cada intento de adivinar
# una contrasena; los tests la bajan para correr rapido
ITERACIONES = 600_000


class HasheadorContrasenas:
    # PBKDF2-HMAC-SHA256 con una sal aleatoria por cuenta. El hash guardado lleva el algoritmo,
    # las iteraciones y la sal, asi se puede verificar aunque despues cambien las iteraciones:
    #     pbkdf2_sha256$600000$<sal en hexadecimal>$<hash en hexadecimal>
    ALGORITMO = "pbkdf2_sha256"

    def __init__(self, iteraciones=None):
        if iteraciones is None:
            iteraciones = ITERACIONES
        self._iteraciones = iteraciones

    def hashear(self, contrasena):
        validarTexto(contrasena, "La contrasena")
        sal = secrets.token_bytes(16)
        derivada = hashlib.pbkdf2_hmac("sha256", contrasena.encode(), sal, self._iteraciones)
        return f"{self.ALGORITMO}${self._iteraciones}${sal.hex()}${derivada.hex()}"

    def verificar(self, contrasena, hash_guardado):
        algoritmo, iteraciones, sal, esperada = hash_guardado.split("$")
        if algoritmo != self.ALGORITMO:
            return False
        derivada = hashlib.pbkdf2_hmac("sha256", contrasena.encode(), bytes.fromhex(sal), int(iteraciones))
        # Comparacion en tiempo constante: no revela cuantos caracteres coinciden
        return hmac.compare_digest(derivada.hex(), esperada)

    def simular_verificacion(self, contrasena):
        # Para un usuario inexistente se hace el mismo calculo: el tiempo de respuesta
        # no permite averiguar que cuentas existen
        hashlib.pbkdf2_hmac("sha256", contrasena.encode(), b"sin-cuenta-16byt", self._iteraciones)


def nuevoToken():
    # 32 bytes aleatorios: imposible de adivinar
    return secrets.token_urlsafe(32)

def huellaToken(token):
    # En la base se guarda la huella del token, no el token: quien lea la base no puede usar las sesiones
    return hashlib.sha256(token.encode()).hexdigest()
