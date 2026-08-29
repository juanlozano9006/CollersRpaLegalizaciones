"""Automatiza el flujo de legalizacion de caja menor en legalisappweb.com."""

import os
import re
import sys
import time
import unicodedata

from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

URL = "https://legalisappweb.com/#/login"
URL_LISTADO = "https://legalisappweb.com/#/legalisapp"

BTN_INICIO = '//*[@id="content"]/div/app-login/div[1]/div/div/a'
MODAL_LOGIN = '//*[@id="modal"]/div[2]'
IN_USER = '//*[@id="floatingInputUsername"]'
IN_PASS = '//*[@id="floatingPasswordConfirm"]'
BTN_LOGIN = '//*[@id="modal"]/div[2]/div/div[2]/form/div[3]/button'
BTN_NUEVA = '//*[@id="lega"]/div/div[3]/div/div/div[2]/div/div[2]/a'
MODAL = '//*[@id="modal"]'
SEL_COMPANIA = '//*[@id="compania"]'
SEL_PERFIL = '//*[@id="perfil"] | //select[contains(@formcontrolname,"perfil")]'
IN_DESC = '//*[@id="modal"]/div[2]/div/div/form/div/div[4]/input'
BTN_CONTINUAR = '//*[@id="modal"]/div[3]/button[2]'
LISTA_ABIERTAS = '//*[@id="legalizaciones"]/div/div[1]'
LINK_PLANTILLA = '//*[@id="modal2"]/div[2]/p/a[2]'
BTN_SELECCIONAR = '//*[@id="modal2"]/div[2]/div[2]/button[1]'
BTN_CERRAR_CARGA = '//*[@id="modal2"]/div[2]/div[2]/button[3]'
INPUT_ARCHIVO = '//*[@id="modal2"]//input[@type="file"] | //input[@type="file"]'
TARJETA = '//*[@id="legalizaciones"]/div/div[1]/div[1]/app-cards/div/p[1]'
LAPIZ_FACTURA = '//*[@id="facturas"]/div/div/div[1]/div/div[2]/div/a[1]/i'
BTN_SUBIR_PDF = '//*[@id="ibox2"]/div/form/div/div[2]/div/div/a'
INPUT_PDF = '//*[@id="ibox2"]//input[@type="file"] | //input[@type="file"]'
BTN_ACTUALIZAR = '//*[@id="ibox2"]/div/div/div[2]/div[3]/div/button'
BTN_ENVIAR = '//*[@id="ibox2"]/div/div/div[2]/div[3]/div/button'
def _carpeta_trabajo():
    """Carpeta donde quedan la plantilla y el PDF consolidado.

    Empaquetado con PyInstaller, __file__ apunta a la carpeta temporal que se
    borra al cerrar; hay que colgarse del .exe. Si esa ruta no es escribible
    (por ejemplo en Archivos de programa), se usa Documentos.
    """
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))

    destino = os.path.join(base, "descargas")
    try:
        os.makedirs(destino, exist_ok=True)
        prueba = os.path.join(destino, ".escritura")
        with open(prueba, "w"):
            pass
        os.remove(prueba)
        return destino
    except OSError:
        alterno = os.path.join(
            os.path.expanduser("~"), "Documents", "Legalisapp", "descargas"
        )
        os.makedirs(alterno, exist_ok=True)
        return alterno


CARPETA_DESCARGAS = _carpeta_trabajo()

COMPANIA = "CORPORATIVO"
PERSONA = "Maria Fernanda Salazar Betancur"



class BotError(Exception):
    pass


def _norm(texto):
    """Minusculas sin tildes, para comparar textos del sitio."""
    plano = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in plano if not unicodedata.combining(c)).lower().strip()


class LegalisBot:
    def __init__(self, log=print, headless=False, descargas=CARPETA_DESCARGAS):
        self.log = log
        self.headless = headless
        self.descargas = descargas
        self.driver = None
        self.wait = None
        self.codigo_tarjeta = None

    # -- infraestructura --------------------------------------------------

    def iniciar(self):
        opts = Options()
        if self.headless:
            opts.add_argument("--headless=new")
        opts.add_argument("--start-maximized")
        opts.add_argument("--disable-blink-features=AutomationControlled")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)
        os.makedirs(self.descargas, exist_ok=True)
        opts.add_experimental_option(
            "prefs",
            {
                "download.default_directory": self.descargas,
                "download.prompt_for_download": False,
                "download.directory_upgrade": True,
                "safebrowsing.enabled": True,
            },
        )
        self.driver = webdriver.Chrome(options=opts)
        self.wait = WebDriverWait(self.driver, 40)

    def cerrar(self):
        if self.driver:
            self.driver.quit()
            self.driver = None

    def _click(self, xpath, descripcion):
        el = self.wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
        self.driver.execute_script(
            "arguments[0].scrollIntoView({block:'center'});", el
        )
        try:
            el.click()
        except Exception:
            self.driver.execute_script("arguments[0].click();", el)
        self.log(f"Click: {descripcion}")
        return el

    def _escribir(self, xpath, texto, descripcion):
        el = self.wait.until(EC.visibility_of_element_located((By.XPATH, xpath)))
        el.clear()
        el.send_keys(texto)
        self.log(f"{descripcion}: {texto}")
        return el

    # -- pasos del flujo --------------------------------------------------

    def login(self, usuario, clave):
        self.log(f"Abriendo {URL}")
        self.driver.get(URL)
        self._click(BTN_INICIO, "Inicio de sesion")
        self.wait.until(EC.visibility_of_element_located((By.XPATH, MODAL_LOGIN)))
        self._escribir(IN_USER, usuario, "Usuario")
        self._escribir(IN_PASS, clave, "Clave")
        self._click(BTN_LOGIN, "Entrar")
        self.wait.until(EC.presence_of_element_located((By.XPATH, BTN_NUEVA)))
        self.log("Sesion iniciada.")

    def nueva_legalizacion(self, comentario):
        self._click(BTN_NUEVA, "Nueva legalizacion")
        self.wait.until(EC.visibility_of_element_located((By.XPATH, MODAL)))

        self._seleccionar_compania()

        self._escribir(IN_DESC, comentario, "Descripcion")
        self._click(BTN_CONTINUAR, "Continuar")
        self.log("Procesando legalizacion...")

    @staticmethod
    def _opciones(select_el):
        return [o for o in Select(select_el).options if _norm(o.text)]

    def _elegir(self, select_el, buscado):
        """Selecciona por coincidencia de palabras. Devuelve el texto o None."""
        opciones = self._opciones(select_el)
        palabras = _norm(buscado).split()
        elegida = next(
            (o for o in opciones if all(p in _norm(o.text) for p in palabras)), None
        )
        if elegida is None:
            # Fallback: apellidos, por si el sitio invierte el orden o abrevia.
            claves = [p for p in palabras if len(p) > 4][-2:]
            if claves:
                elegida = next(
                    (o for o in opciones if all(c in _norm(o.text) for c in claves)),
                    None,
                )
        if elegida is None:
            return None
        Select(select_el).select_by_value(elegida.get_attribute("value"))
        self.driver.execute_script(
            "arguments[0].dispatchEvent(new Event('change', {bubbles:true}));",
            select_el,
        )
        return elegida.text.strip()

    def _seleccionar_compania(self):
        """Elige la compania en el <select>, esperando a que Angular la cargue."""
        select_el = self.wait.until(
            EC.presence_of_element_located((By.XPATH, SEL_COMPANIA))
        )
        # El listado llega por AJAX: al abrir el modal solo esta el placeholder.
        for _ in range(30):
            if len(self._opciones(select_el)) > 1:
                break
            time.sleep(1)

        textos = [o.text.strip() for o in self._opciones(select_el)]
        self.log(f"Opciones de compania: {textos}")

        nombre = self._elegir(select_el, COMPANIA)
        if nombre is None:
            raise BotError(f"No aparece '{COMPANIA}'. Opciones: {textos}")
        self.log(f"Compania: {nombre}")

        self._seleccionar_persona(select_el)

    def _volcar_desplegables(self):
        """Imprime todos los desplegables de la pagina con sus opciones."""
        self.log("--- Desplegables encontrados ---")
        for el in self.driver.find_elements(By.TAG_NAME, "select"):
            ident = (
                el.get_attribute("id")
                or el.get_attribute("formcontrolname")
                or el.get_attribute("name")
                or el.get_attribute("class")
                or "(sin id)"
            )
            estado = "visible" if el.is_displayed() else "oculto"
            textos = [o.text.strip() for o in self._opciones(el)]
            self.log(f"  <select> '{ident}' [{estado}]: {textos}")
        for el in self.driver.find_elements(
            By.CSS_SELECTOR, "ng-select, [role='combobox'], [class*='ng-select']"
        ):
            if el.is_displayed():
                self.log(f"  combobox '{el.get_attribute('class')}': {el.text!r}")
        self.log("--- fin desplegables ---")

    def _seleccionar_persona(self, select_compania):
        """La persona vive en el desplegable 'Perfil'. Ojo: el sitio le pone el
        mismo id="compania" que al de compania, asi que se descarta por
        identidad de elemento, no por id."""
        for intento in range(20):
            candidatos = [
                el
                for el in self.driver.find_elements(By.TAG_NAME, "select")
                if el != select_compania
            ]
            for el in candidatos:
                if not el.is_displayed():
                    continue
                nombre = self._elegir(el, PERSONA)
                if nombre:
                    self.log(f"Perfil: {nombre}")
                    return
            if intento == 2:
                self._volcar_desplegables()
            time.sleep(1)

        self._volcar_desplegables()
        raise BotError(
            f"No se encontro '{PERSONA}' en ningun desplegable. "
            "Revisa la lista de arriba y dime cual es el correcto."
        )

    def _texto(self, el):
        """textContent via JS: incluye texto que .text omite por estar oculto."""
        return _norm(self.driver.execute_script("return arguments[0].textContent;", el))

    def _volcar_legalizaciones(self):
        self.log("--- Contenido de #legalizaciones ---")
        try:
            cont = self.driver.find_element(By.ID, "legalizaciones")
        except Exception:
            self.log("  no existe el elemento #legalizaciones")
            return
        for i, el in enumerate(cont.find_elements(By.XPATH, ".//div"), 1):
            texto = self._texto(el)
            if not texto or len(texto) > 300:
                continue
            self.log(f"  [{i}] class={el.get_attribute('class')!r} -> {texto[:200]!r}")
        self.log("--- fin #legalizaciones ---")

    def _buscar_tarjeta_abierta(self, volcar_en=4, segundos=30):
        """Devuelve, recien localizada, la tarjeta en estado Abierto."""
        for intento in range(segundos):
            # 'abiert' cubre Abierto/Abierta y cualquier combinacion de mayusculas.
            for etiqueta in self.driver.find_elements(
                By.XPATH, '//*[@id="labelminutes"]'
            ):
                try:
                    if "abiert" not in self._texto(etiqueta):
                        continue
                    tarjeta = etiqueta.find_elements(
                        By.XPATH, 'ancestor::div[.//*[@id="dropdownMenuButton"]][1]'
                    )
                except StaleElementReferenceException:
                    continue
                if tarjeta:
                    return tarjeta[0]
            if intento == volcar_en:
                self._volcar_legalizaciones()
            time.sleep(1)
        return None

    def _leer_codigo(self, puntos):
        """Numero de la legalizacion, leido de la card que contiene esos 3
        puntos. Se sube por el ancestro <app-cards> para no confundirse con
        otra tarjeta del listado."""
        arriba = puntos.find_elements(By.XPATH, "ancestor::app-cards[1]")
        card = arriba[0] if arriba else puntos.find_element(By.XPATH, "ancestor::div[1]")

        fuentes = [self._innertext(card)]
        fuentes += [self._innertext(el) for el in card.find_elements(By.XPATH, ".//p")]
        fuentes = [" ".join(f.split()) for f in fuentes if f and f.strip()]
        self.log(f"Textos de la card: {[f[:80] for f in fuentes]}")

        for texto in fuentes:
            encontrado = re.search(r"#\s*(\d+)", texto) or re.search(
                r"(?<![\d.,/])(\d{4,})(?![\d.,/])", texto
            )
            if encontrado:
                self.codigo_tarjeta = encontrado.group(1)
                self.log(f"Codigo de la tarjeta: {self.codigo_tarjeta}")
                return self.codigo_tarjeta

        raise BotError(
            "No se pudo leer el numero de la legalizacion en la card. "
            f"Textos encontrados: {fuentes}"
        )

    def _innertext(self, el):
        try:
            return self.driver.execute_script(
                "return arguments[0].innerText || arguments[0].textContent || '';", el
            )
        except (StaleElementReferenceException, WebDriverException):
            return ""

    def _contenedor_menu(self, puntos):
        cerca = puntos.find_elements(
            By.XPATH, "ancestor::*[contains(@class,'dropdown')][1]"
        )
        return cerca[0] if cerca else None

    def _abrir_dropdown(self, puntos):
        """Abre el menu de 3 puntos y confirma que quedo abierto.
        Bootstrap a veces se come el primer click."""
        for intento in range(3):
            try:
                ActionChains(self.driver).move_to_element(puntos).pause(
                    0.3
                ).click().perform()
            except WebDriverException:
                self.driver.execute_script("arguments[0].click();", puntos)

            for _ in range(12):
                if puntos.get_attribute("aria-expanded") == "true":
                    self.log("Menu de los 3 puntos abierto.")
                    return True
                time.sleep(0.25)
            self.log(f"El menu no se abrio (intento {intento + 1}).")
        return False

    def _opciones_menu_visible(self, puntos=None):
        """Items del menu abierto. Si se conoce el boton, se busca SOLO dentro
        de su contenedor: si no, se termina agarrando el menu de 'cerrar
        sesion' del encabezado, que si esta en el documento."""
        if puntos is not None:
            contenedor = self._contenedor_menu(puntos)
            if contenedor is None:
                return []
            try:
                encontrados = contenedor.find_elements(
                    By.XPATH,
                    ".//a[not(@id='dropdownMenuButton')] | .//button | .//li",
                )
            except StaleElementReferenceException:
                return []
            return [el for el in encontrados if self._texto(el)]

        return [
            el
            for el in self.driver.find_elements(
                By.XPATH,
                "//*[contains(@class,'dropdown-item')]"
                " | //*[contains(@class,'dropdown-menu')]//a"
                " | //*[contains(@class,'dropdown-menu')]//button",
            )
            if el.is_displayed() and self._texto(el)
        ]

    def _volcar_menu(self, puntos):
        self.log("--- HTML del menu de 3 puntos ---")
        try:
            contenedor = puntos.find_element(
                By.XPATH, "ancestor::*[contains(@class,'dropdown')][1]"
            )
        except Exception:
            contenedor = puntos
        html = self.driver.execute_script(
            "return arguments[0].outerHTML;", contenedor
        )
        self.log(html[:2000])
        self.log("--- fin HTML ---")

    def abrir_cargar_excel(self):
        """Ubica la tarjeta en estado Abierto y elige 'Cargar Excel'."""
        # El modal debe cerrarse antes de que se repinte el listado.
        try:
            WebDriverWait(self.driver, 30).until(
                EC.invisibility_of_element_located((By.XPATH, MODAL))
            )
        except TimeoutException:
            self.log("Aviso: el modal sigue visible tras Continuar.")
        self._accion_en_tarjeta("excel", indice=1)

    def enviar_legalizacion(self):
        """Vuelve al listado, busca la ultima tarjeta y elige 'Enviar'."""
        self.driver.get(URL_LISTADO)
        # Cambiar solo el hash no vuelve a montar el componente ni repide los
        # datos: sin este refresh el listado queda vacio.
        self._recargar_listado()
        self._accion_en_tarjeta("enviar", ultima=True)

    def cerrar_modal_carga(self):
        self._click(BTN_CERRAR_CARGA, "Cerrar modal de carga")
        try:
            WebDriverWait(self.driver, 20).until(
                EC.invisibility_of_element_located((By.ID, "modal2"))
            )
        except TimeoutException:
            self.log("Aviso: el modal de carga sigue visible.")

    def _accion_en_tarjeta(self, buscado, indice=None, ultima=False):
        """Abre los 3 puntos de la legalizacion Abierta y elige una opcion.
        Angular repinta el listado por su cuenta, asi que se reintenta entero."""
        self.wait.until(EC.presence_of_element_located((By.ID, "legalizaciones")))

        for intento in range(3):
            try:
                self._abrir_menu_y_elegir(
                    buscado, indice, volcar=intento == 0, ultima=ultima
                )
                return
            except StaleElementReferenceException:
                self.log("El listado se repinto, reintentando...")
                time.sleep(2)

        raise BotError("El listado se repinta constantemente; no se pudo abrir el menu.")

    def _ultima_tarjeta(self, segundos=30):
        """La card de esta legalizacion, ubicada por su numero. Buscar 'la
        ultima' del listado agarraba tarjetas de otras legalizaciones."""
        for _ in range(segundos):
            try:
                cards = [
                    c
                    for c in self.driver.find_elements(By.TAG_NAME, "app-cards")
                    if c.find_elements(By.XPATH, './/*[@id="dropdownMenuButton"]')
                ]
                if self.codigo_tarjeta:
                    propia = [
                        c for c in cards if self.codigo_tarjeta in self._innertext(c)
                    ]
                    if propia:
                        return propia[0]
                elif cards:
                    return cards[-1]
            except StaleElementReferenceException:
                pass
            time.sleep(1)
        return None

    def _abrir_menu_y_elegir(self, buscado, indice, volcar, ultima=False):
        if ultima:
            tarjeta = self._ultima_tarjeta()
        else:
            tarjeta = self._buscar_tarjeta_abierta(volcar_en=4 if volcar else 99)
        if tarjeta is None:
            self._volcar_legalizaciones()
            cual = "la ultima tarjeta" if ultima else "ninguna legalizacion 'Abierto'"
            raise BotError(
                f"No se encontro {cual} con menu de 3 puntos. "
                "Revisa el volcado de arriba."
            )

        self.log("Legalizacion abierta encontrada.")
        puntos = tarjeta.find_element(By.XPATH, './/*[@id="dropdownMenuButton"]')
        if not ultima:
            self._leer_codigo(puntos)
        self.driver.execute_script(
            "arguments[0].scrollIntoView({block:'center'});", puntos
        )
        if not self._abrir_dropdown(puntos):
            self._volcar_menu(puntos)
            raise BotError("No se pudo abrir el menu de los 3 puntos.")

        opciones = []
        for _ in range(20):
            opciones = self._opciones_menu_visible(puntos)
            if opciones:
                break
            time.sleep(0.5)
        if not opciones:
            self._volcar_menu(puntos)
            raise BotError(
                "El menu de los 3 puntos no mostro opciones. Revisa el HTML de arriba."
            )

        # Se usa textContent: los items del menu suelen tener .text vacio
        # porque Selenium los considera ocultos durante la animacion.
        textos = [self._texto(o) for o in opciones]
        self.log(f"Opciones del menu: {textos}")

        destino = next((el for el in opciones if buscado in self._texto(el)), None)
        if destino is None and indice is not None and len(opciones) > indice:
            destino = opciones[indice]
        if destino is None:
            self._volcar_menu(puntos)
            raise BotError(f"El menu no tiene la opcion '{buscado}'. Opciones: {textos}")

        etiqueta = self._texto(destino) or f"opcion {indice}"
        try:
            destino.click()
        except Exception:
            self.driver.execute_script("arguments[0].click();", destino)
        self.log(f"Seleccionado: {etiqueta}")

    def descargar_plantilla(self, abrir=True):
        """Descarga la plantilla del modal2 y la abre con la app por defecto."""
        previos = set(os.listdir(self.descargas))
        self._click(LINK_PLANTILLA, "Descargar plantilla")

        archivo = None
        for _ in range(60):
            nuevos = [
                f
                for f in os.listdir(self.descargas)
                if f not in previos and not f.endswith((".crdownload", ".tmp"))
            ]
            if nuevos:
                archivo = os.path.join(self.descargas, nuevos[0])
                break
            time.sleep(1)

        if archivo is None:
            raise BotError(f"No llego ningun archivo a {self.descargas}")

        self.log(f"Descargado: {archivo}")
        self._desbloquear(archivo)
        if abrir:
            os.startfile(archivo)
            self.log("Archivo abierto y editable.")
        return archivo

    def _desbloquear(self, archivo):
        """Borra la marca de 'archivo bajado de internet' (Zone.Identifier).
        Sin ella Excel no abre en Vista protegida y no hay que darle
        'Habilitar edicion'."""
        try:
            os.remove(archivo + ":Zone.Identifier")
            self.log("Vista protegida desactivada para este archivo.")
        except FileNotFoundError:
            pass
        except OSError as exc:
            self.log(f"Aviso: no se pudo quitar la marca de internet ({exc}).")

    def _subir(self, ruta, xpath_input, xpath_boton, descripcion):
        """Entrega un archivo al formulario escribiendole la ruta al
        <input type=file>. No se pulsa el boton: abre un dialogo nativo de
        Windows que Selenium no puede manejar."""
        ruta = os.path.abspath(ruta)
        campos = self.driver.find_elements(By.XPATH, xpath_input)

        if not campos:
            self.log(f"No hay input de archivo para {descripcion}; se pulsa el boton.")
            self._click(xpath_boton, f"Seleccionar {descripcion}")
            for _ in range(10):
                campos = self.driver.find_elements(By.XPATH, xpath_input)
                if campos:
                    break
                time.sleep(0.5)

        if not campos:
            raise BotError(
                f"No se encontro el <input type=file> para {descripcion}. Si el boton "
                "abre un dialogo nativo de Windows, hay que seleccionarlo a mano."
            )

        campo = campos[0]
        self.driver.execute_script(
            "arguments[0].removeAttribute('hidden');"
            "arguments[0].style.display='block';"
            "arguments[0].style.visibility='visible';"
            "arguments[0].style.opacity=1;"
            "arguments[0].style.width='1px';"
            "arguments[0].style.height='1px';",
            campo,
        )
        campo.send_keys(ruta)
        self.log(f"{descripcion.capitalize()} entregado al formulario: {ruta}")

    def cargar_archivo(self, ruta):
        self._subir(ruta, INPUT_ARCHIVO, BTN_SELECCIONAR, "el Excel")

    def _limpiar_backdrop(self):
        """Quita el velo gris que a veces queda tras cerrar un modal y que
        intercepta los clicks."""
        self.driver.execute_script(
            "document.querySelectorAll('.modal-backdrop,.fade.show')"
            ".forEach(e => e.remove());"
            "document.body.classList.remove('modal-open');"
            "document.body.style.overflow='';"
        )

    def _esperar_listado(self, segundos=60):
        """Tras cerrar el modal, Angular vuelve a pedir el listado y lo deja
        vacio un rato. Hay que esperar a que se repueble."""
        for _ in range(segundos):
            try:
                cont = self.driver.find_element(By.ID, "legalizaciones")
                if self._texto(cont) and cont.find_elements(By.TAG_NAME, "app-cards"):
                    return True
            except (NoSuchElementException, StaleElementReferenceException):
                pass
            time.sleep(1)
        self.log("Aviso: #legalizaciones sigue vacio tras esperar.")
        return False

    def _recargar_listado(self):
        self.driver.refresh()
        self.wait.until(EC.presence_of_element_located((By.ID, "legalizaciones")))
        time.sleep(2)  # Angular tarda un poco en repintar el listado
        # self._esperar_listado()

    def _click_en_card(self, card, segundos=10):
        """Click dentro de la card pero lejos de los 3 puntos (arriba a la
        derecha), usando un desplazamiento desde el centro del elemento."""
        url_previa = self.driver.current_url
        ancho = card.size.get("width", 0)
        alto = card.size.get("height", 0)
        dx, dy = -int(ancho / 4) or -20, int(alto / 4) or 20
        self.driver.execute_script(
            "arguments[0].scrollIntoView({block:'center'});", card
        )
        try:
            ActionChains(self.driver).move_to_element_with_offset(
                card, dx, dy
            ).click().perform()
        except WebDriverException as exc:
            self.log(f"No se pudo clickear con desplazamiento ({exc.__class__.__name__}).")
            return False

        self.log(f"Click dentro de la card en ({dx}, {dy}).")
        try:
            WebDriverWait(self.driver, segundos).until(
                lambda d: d.current_url != url_previa or d.find_elements(By.ID, "facturas")
            )
        except TimeoutException:
            return False

        self.log(f"Detalle abierto: {self.driver.current_url}")
        self._verificar_codigo()
        try:
            WebDriverWait(self.driver, 25).until(
                EC.presence_of_element_located((By.ID, "facturas"))
            )
        except TimeoutException:
            self.log("Aviso: navego pero no aparecio #facturas.")
        return True

    def _verificar_codigo(self):
        """La URL del detalle (#/facturas/356448) trae el numero real."""
        en_url = re.search(r"/facturas/(\d+)", self.driver.current_url)
        if en_url and en_url.group(1) != self.codigo_tarjeta:
            self.log(
                f"AVISO: la card decia {self.codigo_tarjeta} pero el detalle es "
                f"{en_url.group(1)}. Se usa el de la URL."
            )
            self.codigo_tarjeta = en_url.group(1)

    def _click_y_navega(self, objetivo, segundos=8):
        """Hace click y verifica si llevo al detalle. Devuelve True si si."""
        url_previa = self.driver.current_url
        try:
            self.driver.execute_script(
                "arguments[0].scrollIntoView({block:'center'});", objetivo
            )
            etiqueta = f"<{objetivo.tag_name}> {self._texto(objetivo)[:40]!r}"
            try:
                ActionChains(self.driver).move_to_element(objetivo).click().perform()
            except (ElementClickInterceptedException, WebDriverException):
                self.driver.execute_script("arguments[0].click();", objetivo)
        except StaleElementReferenceException:
            return False

        try:
            WebDriverWait(self.driver, segundos).until(
                lambda d: d.current_url != url_previa or d.find_elements(By.ID, "facturas")
            )
        except TimeoutException:
            self.log(f"Click en {etiqueta} no llevo a ningun lado.")
            return False

        self.log(f"Click en {etiqueta} -> {self.driver.current_url}")
        try:
            WebDriverWait(self.driver, 25).until(
                EC.presence_of_element_located((By.ID, "facturas"))
            )
        except TimeoutException:
            self.log("Aviso: navego pero no aparecio #facturas.")
        return True

    def abrir_tarjeta(self):
        """Entra al detalle de la legalizacion abierta."""
        try:
            WebDriverWait(self.driver, 15).until(
                EC.invisibility_of_element_located((By.ID, "modal2"))
            )
        except TimeoutException:
            self.log("Aviso: modal2 sigue visible al entrar a la tarjeta.")
        self._limpiar_backdrop()
        # El listado no se refresca solo al cerrar el modal: hay que recargar.
        self._recargar_listado()

        for intento in range(3):
            if intento:
                self._recargar_listado()

            tarjeta = self._buscar_tarjeta_abierta(volcar_en=99, segundos=20)
            if tarjeta is None:
                sueltas = self.driver.find_elements(By.TAG_NAME, "app-cards")
                tarjeta = sueltas[-1] if sueltas else None
                if tarjeta is not None:
                    self.log("Se usa la ultima app-cards del listado.")

            if tarjeta is None:
                if intento < 2:
                    self.log("Listado sin tarjetas, se recarga y se reintenta.")
                    continue
                self._volcar_legalizaciones()
                raise BotError("No se encontro la tarjeta para abrir el detalle.")

            # La card correcta es la que contiene los 3 puntos que ya se usaron.
            card = None
            puntos = tarjeta.find_elements(By.XPATH, './/*[@id="dropdownMenuButton"]')
            if puntos:
                arriba = puntos[0].find_elements(By.XPATH, "ancestor::app-cards[1]")
                card = arriba[0] if arriba else None
            if card is None:
                dentro = tarjeta.find_elements(By.XPATH, ".//app-cards")
                card = dentro[0] if dentro else tarjeta

            if self._click_en_card(card):
                return

            # Si el desplazamiento no dio, se prueban elementos concretos.
            candidatos = card.find_elements(By.XPATH, "./div | ./div/p | ./div/*")
            for objetivo in candidatos:
                if self._click_y_navega(objetivo):
                    return

        raise BotError(
            "El click en la tarjeta no llevo al detalle (#facturas). "
            f"URL: {self.driver.current_url}"
        )

    def editar_primera_factura(self):
        self._click(LAPIZ_FACTURA, "Editar primera factura")
        self.wait.until(EC.presence_of_element_located((By.ID, "ibox2")))

    def subir_pdf(self, ruta):
        self._subir(ruta, INPUT_PDF, BTN_SUBIR_PDF, "el PDF consolidado")

    def actualizar_factura(self):
        self._click(BTN_ACTUALIZAR, "Actualizar")

    # -- orquestacion -----------------------------------------------------

    def ejecutar(self, usuario, clave, comentario):
        self.iniciar()
        self.login(usuario, clave)
        self.nueva_legalizacion(comentario)
        self.abrir_cargar_excel()
        plantilla = self.descargar_plantilla(abrir=False)
        self.log("El navegador queda abierto para cargar el archivo.")
        return plantilla
