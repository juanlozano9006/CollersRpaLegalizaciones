"""Lectura del Excel de origen: hoja COMPLETA, filas sin legalizar."""

import unicodedata

import pandas as pd

HOJA = "COMPLETA"
COLUMNA = "Legalizado"


def _norm(texto):
    plano = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in plano if not unicodedata.combining(c)).strip().lower()


def buscar_columna(df, nombre):
    """Ubica la columna sin importar mayusculas, tildes ni espacios sobrantes."""
    objetivo = _norm(nombre)
    for col in df.columns:
        if _norm(col) == objetivo:
            return col
    for col in df.columns:
        if objetivo in _norm(col):
            return col
    raise ValueError(f"No existe la columna '{nombre}'. Columnas: {list(df.columns)}")


def leer_pendientes(ruta):
    """Devuelve las filas de la hoja COMPLETA cuyo 'Legalizado' dice no."""
    try:
        df = pd.read_excel(ruta, sheet_name=HOJA)
    except ValueError as exc:
        raise ValueError(f"El archivo no tiene una hoja '{HOJA}'.") from exc

    col = buscar_columna(df, COLUMNA)
    pendientes = df[df[col].map(_norm) == "no"]
    return pendientes, col


COLUMNAS = [
    "Socio_Negocio",
    "Referencia",
    "Fecha",
    "Moneda",
    "Tipo_Gasto",
    "Descripcion",
    "M-Municipio o Ciudad",
    "DIV-Division",
    "D-Departamento",
    "Centro de costo",
    "Rubro Presupuestal",
    "Impuesto",
    "Valor",
]


def _valor(v):
    """Convierte un valor de pandas a algo que openpyxl acepte."""
    if pd.isna(v):
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    if hasattr(v, "item"):  # escalares de numpy
        return v.item()
    return v


def _fila_encabezado(ws, buscado):
    """Numero de fila del encabezado y {nombre normalizado: columna}."""
    objetivo = _norm(buscado)
    for fila in ws.iter_rows(min_row=1, max_row=20):
        mapa = {_norm(c.value): c.column for c in fila if c.value is not None}
        if objetivo in mapa:
            return fila[0].row, mapa
    raise ValueError(f"No se encontro el encabezado '{buscado}' en la hoja.")


def llenar_plantilla(ruta_plantilla, filas, prefijo=None):
    """Copia las filas pendientes a la plantilla descargada, respetando el
    encabezado de la plantilla (los nombres coinciden 1 a 1 con el origen).

    Si se pasa `prefijo` (el codigo de la tarjeta), la referencia queda como
    '<codigo> <consecutivo> <referencia original>', numerando desde 01.
    """
    if not prefijo:
        raise ValueError(
            "No se recibio el numero de la legalizacion; la columna Referencia "
            "quedaria sin prefijo."
        )

    from openpyxl import load_workbook

    wb = load_workbook(ruta_plantilla)
    ws = wb.active
    encabezado, mapa = _fila_encabezado(ws, COLUMNAS[0])

    faltantes = [c for c in COLUMNAS if _norm(c) not in mapa]
    if faltantes:
        raise ValueError(f"La plantilla no tiene las columnas: {faltantes}")

    origen = {c: buscar_columna(filas, c) for c in COLUMNAS}

    destino = encabezado + 1
    while any(
        ws.cell(row=destino, column=mapa[_norm(c)]).value is not None for c in COLUMNAS
    ):
        destino += 1

    for consecutivo, (_, fila) in enumerate(filas.iterrows(), 1):
        for col in COLUMNAS:
            valor = _valor(fila[origen[col]])
            if prefijo and col == "Referencia":
                valor = f"{prefijo} {consecutivo:02d} {valor}"
            ws.cell(row=destino, column=mapa[_norm(col)], value=valor)
        destino += 1

    wb.save(ruta_plantilla)
    return len(filas)


def marcar_legalizadas(ruta_origen):
    """Pone 'si' en la columna Legalizado de todas las filas que decian no."""
    import shutil

    from openpyxl import load_workbook

    shutil.copy2(ruta_origen, ruta_origen + ".bak")
    wb = load_workbook(ruta_origen)
    if HOJA not in wb.sheetnames:
        raise ValueError(f"El archivo no tiene una hoja '{HOJA}'.")
    ws = wb[HOJA]
    encabezado, mapa = _fila_encabezado(ws, COLUMNA)
    columna = mapa[_norm(COLUMNA)]

    # Reutiliza la forma de escribir 'si' que ya use el archivo.
    marca = "SI"
    for fila in range(encabezado + 1, ws.max_row + 1):
        valor = ws.cell(row=fila, column=columna).value
        if valor is not None and _norm(valor) == "si":
            marca = valor
            break

    cambiadas = 0
    for fila in range(encabezado + 1, ws.max_row + 1):
        celda = ws.cell(row=fila, column=columna)
        if celda.value is not None and _norm(celda.value) == "no":
            celda.value = marca
            cambiadas += 1

    wb.save(ruta_origen)
    return cambiadas
