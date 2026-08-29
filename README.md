# CollersRpaLegalizaciones

Automatiza la legalizacion de caja menor en legalisappweb.com: crea la
legalizacion, llena la plantilla de gastos con las filas pendientes de un Excel
propio, une los PDF de soporte en uno solo, los sube y envia.

## Uso

```powershell
.\venv2\Scripts\python.exe app.py
```

En el formulario se indican usuario, contrasena, el comentario de la
legalizacion, el Excel de origen (hoja `COMPLETA`) y la carpeta con los PDF.

## Modulos

- `app.py` - interfaz PySide6; la automatizacion corre en un `QThread`.
- `automation.py` - flujo web con Selenium.
- `lectura.py` - lee la hoja `COMPLETA`, filtra `Legalizado = no` y llena la plantilla.
- `pdfs.py` - une los PDF por la columna `Referencia`, en el orden del Excel.

## Requisitos

Python 3.14, Chrome instalado y las dependencias de `requirements.txt`.
