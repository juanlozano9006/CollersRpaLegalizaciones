"""Union de los PDF de soporte, en el mismo orden del Excel que se carga."""

import os
import unicodedata

from pypdf import PdfWriter

from lectura import buscar_columna

COLUMNA_REFERENCIA = "Referencia"


def _norm(texto):
    plano = unicodedata.normalize("NFKD", str(texto))
    sin_tildes = "".join(c for c in plano if not unicodedata.combining(c))
    return sin_tildes.strip().lower()


def buscar_pdf(carpeta, referencia):
    """Ubica el PDF cuyo nombre corresponde a la referencia."""
    objetivo = _norm(referencia)
    if not objetivo:
        return None

    archivos = [f for f in os.listdir(carpeta) if f.lower().endswith(".pdf")]
    # Primero por nombre exacto, luego por coincidencia parcial.
    for archivo in archivos:
        if _norm(os.path.splitext(archivo)[0]) == objetivo:
            return os.path.join(carpeta, archivo)
    for archivo in archivos:
        if objetivo in _norm(archivo):
            return os.path.join(carpeta, archivo)
    return None


def unir_pdfs(carpeta, filas, destino, log=print):
    """Une los PDF de las filas pendientes respetando su orden.

    Devuelve (ruta_destino, referencias_sin_pdf).
    """
    columna = buscar_columna(filas, COLUMNA_REFERENCIA)
    writer = PdfWriter()
    faltantes = []
    unidos = 0

    for referencia in filas[columna]:
        ruta = buscar_pdf(carpeta, referencia)
        if ruta is None:
            faltantes.append(str(referencia))
            continue
        writer.append(ruta)
        unidos += 1
        log(f"  PDF {referencia}: {os.path.basename(ruta)}")

    if unidos == 0:
        raise ValueError(
            f"No se encontro ningun PDF en {carpeta} para las referencias del Excel."
        )

    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "wb") as salida:
        writer.write(salida)
    writer.close()

    log(f"{unidos} PDF unidos en {destino}")
    return destino, faltantes
