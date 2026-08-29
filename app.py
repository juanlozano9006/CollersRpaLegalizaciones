"""Interfaz PySide6 para la legalizacion de caja menor."""

import os
import sys
import traceback

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from automation import LegalisBot
from automation import CARPETA_DESCARGAS
from lectura import leer_pendientes, llenar_plantilla, marcar_legalizadas
from pdfs import unir_pdfs


class Worker(QThread):
    mensaje = Signal(str)
    terminado = Signal(bool, str)

    def __init__(
        self, usuario, clave, comentario, headless, pendientes, origen, carpeta_pdf
    ):
        super().__init__()
        self.usuario = usuario
        self.clave = clave
        self.comentario = comentario
        self.headless = headless
        self.pendientes = pendientes
        self.origen = origen
        self.carpeta_pdf = carpeta_pdf
        self.bot = None

    def run(self):
        self.bot = LegalisBot(log=self.mensaje.emit, headless=self.headless)
        try:
            self.mensaje.emit("Uniendo PDF de soporte...")
            consolidado, faltantes = unir_pdfs(
                self.carpeta_pdf,
                self.pendientes,
                os.path.join(CARPETA_DESCARGAS, "consolidado.pdf"),
                log=self.mensaje.emit,
            )
            if faltantes:
                self.mensaje.emit(f"Aviso: sin PDF para {faltantes}")

            plantilla = self.bot.ejecutar(self.usuario, self.clave, self.comentario)

            escritas = llenar_plantilla(
                plantilla, self.pendientes, self.bot.codigo_tarjeta
            )
            self.mensaje.emit(f"{escritas} filas escritas en {plantilla}")

            self.bot.cargar_archivo(plantilla)
            self.bot.cerrar_modal_carga()

            self.bot.abrir_tarjeta()
            self.bot.editar_primera_factura()
            self.bot.subir_pdf(consolidado)
            self.bot.actualizar_factura()

            self.bot.enviar_legalizacion()

            # El origen se marca solo al final: si algo falla antes, queda
            # intacto para volver a correr el proceso.
            marcadas = marcar_legalizadas(self.origen)
            self.mensaje.emit(
                f"{marcadas} filas marcadas como legalizadas en {self.origen} "
                f"(respaldo en {self.origen}.bak)"
            )


            os.startfile(plantilla)
            self.terminado.emit(True, "Proceso completado.")
        except Exception as exc:
            self.mensaje.emit(traceback.format_exc())
            self.bot.cerrar()
            self.terminado.emit(False, str(exc))

    def cerrar_navegador(self):
        if self.bot:
            self.bot.cerrar()


class Ventana(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Legalizacion caja menor")
        self.resize(620, 520)
        self.worker = None

        self.usuario = QLineEdit()
        self.usuario.setPlaceholderText("correo@collierscolombia.com")
        self.clave = QLineEdit()
        self.clave.setEchoMode(QLineEdit.Password)

        credenciales = QFormLayout()
        credenciales.addRow("Usuario:", self.usuario)
        credenciales.addRow("Contrasena:", self.clave)
        caja_cred = QGroupBox("Credenciales")
        caja_cred.setLayout(credenciales)

        self.comentario = QLineEdit()
        self.comentario.setPlaceholderText("Texto que va en la descripcion")

        corte_layout = QVBoxLayout()
        corte_layout.addWidget(self.comentario)
        caja_corte = QGroupBox("Comentario")
        caja_corte.setLayout(corte_layout)

        self.archivo = QLineEdit()
        self.archivo.setPlaceholderText("Excel de origen (hoja COMPLETA)")
        boton_buscar = QPushButton("Examinar...")
        boton_buscar.clicked.connect(self.elegir_archivo)
        fila_archivo = QHBoxLayout()
        fila_archivo.addWidget(self.archivo)
        fila_archivo.addWidget(boton_buscar)
        caja_archivo = QGroupBox("Archivo de origen")
        caja_archivo.setLayout(fila_archivo)

        self.carpeta_pdf = QLineEdit()
        self.carpeta_pdf.setPlaceholderText("Carpeta con los PDF de soporte")
        boton_carpeta = QPushButton("Examinar...")
        boton_carpeta.clicked.connect(self.elegir_carpeta)
        fila_carpeta = QHBoxLayout()
        fila_carpeta.addWidget(self.carpeta_pdf)
        fila_carpeta.addWidget(boton_carpeta)
        caja_carpeta = QGroupBox("Carpeta de PDF")
        caja_carpeta.setLayout(fila_carpeta)

        self.headless = QCheckBox("Ejecutar sin mostrar el navegador")

        self.boton = QPushButton("Ejecutar")
        self.boton.clicked.connect(self.ejecutar)
        self.boton_cerrar = QPushButton("Cerrar navegador")
        self.boton_cerrar.clicked.connect(self.cerrar_navegador)
        self.boton_cerrar.setEnabled(False)

        botones = QHBoxLayout()
        botones.addWidget(self.boton)
        botones.addWidget(self.boton_cerrar)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)

        layout = QVBoxLayout(self)
        layout.addWidget(caja_cred)
        layout.addWidget(caja_corte)
        layout.addWidget(caja_archivo)
        layout.addWidget(caja_carpeta)
        layout.addWidget(self.headless)
        layout.addLayout(botones)
        layout.addWidget(QLabel("Registro:"))
        layout.addWidget(self.log)

    def elegir_archivo(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar Excel", "", "Excel (*.xlsx *.xlsm *.xls)"
        )
        if ruta:
            self.archivo.setText(ruta)

    def elegir_carpeta(self):
        ruta = QFileDialog.getExistingDirectory(self, "Carpeta con los PDF")
        if ruta:
            self.carpeta_pdf.setText(ruta)

    def escribir(self, texto):
        self.log.appendPlainText(texto)

    def ejecutar(self):
        if not self.usuario.text().strip() or not self.clave.text():
            QMessageBox.warning(self, "Faltan datos", "Ingrese usuario y contrasena.")
            return
        if not self.comentario.text().strip():
            QMessageBox.warning(self, "Faltan datos", "Escriba el comentario.")
            return
        if not self.archivo.text().strip():
            QMessageBox.warning(self, "Faltan datos", "Seleccione el Excel de origen.")
            return
        if not os.path.isdir(self.carpeta_pdf.text().strip()):
            QMessageBox.warning(
                self, "Faltan datos", "Seleccione la carpeta con los PDF."
            )
            return

        self.log.clear()

        try:
            pendientes, columna = leer_pendientes(self.archivo.text().strip())
        except Exception as exc:
            QMessageBox.critical(self, "Error leyendo el Excel", str(exc))
            return

        self.pendientes = pendientes
        self.escribir(
            f"Hoja COMPLETA: {len(pendientes)} filas con '{columna}' = no."
        )
        if pendientes.empty:
            QMessageBox.information(
                self, "Sin pendientes", "No hay filas por legalizar en ese archivo."
            )
            return
        self.boton.setEnabled(False)
        self.boton_cerrar.setEnabled(True)

        self.worker = Worker(
            self.usuario.text().strip(),
            self.clave.text(),
            self.comentario.text().strip(),
            self.headless.isChecked(),
            pendientes,
            self.archivo.text().strip(),
            self.carpeta_pdf.text().strip(),
        )
        self.worker.mensaje.connect(self.escribir)
        self.worker.terminado.connect(self.finalizar)
        self.worker.start()

    def finalizar(self, ok, mensaje):
        self.boton.setEnabled(True)
        self.escribir(mensaje)
        if not ok:
            self.boton_cerrar.setEnabled(False)
            QMessageBox.critical(self, "Error", mensaje)

    def cerrar_navegador(self):
        if self.worker:
            self.worker.cerrar_navegador()
        self.boton_cerrar.setEnabled(False)
        self.escribir("Navegador cerrado.")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    ventana = Ventana()
    ventana.show()
    sys.exit(app.exec())
