import ctypes
import json
import math
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, font as tkfont
import customtkinter as ctk

from modulos.actualizador import (
    detectar_carpeta_larp_automatica,
    detectar_gpu,
    ejecutar_instalacion_o_actualizacion_auto,
    evaluar_estado_larp,
    limpiar_cache_shaders,
)
from modulos.lanzador import (
    guardar_ruta_juego_larp,
    lanzar_perfil,
    tiene_game_dir_configurado,
)
from modulos.mfg import (
    actualizar_mfg,
    instalar_mfg,
    verificar_mfg,
)
from modulos.presets_f10 import (
    aplicar_preset_calidad_larp,
    aplicar_ray_tracing_manual,
)
from modulos.streamline import (
    actualizar_streamline,
    instalar_streamline,
    verificar_streamline,
)

if getattr(sys, "frozen", False):
  _CARPETA_APP = Path(sys.executable).resolve().parent
else:
  _CARPETA_APP = Path(__file__).resolve().parent

ARCHIVO_CONFIG = _CARPETA_APP / "config_larp.json"
CARPETAS_PARTIDA = ("saves", "storage")

OPCIONES_RT = [
    ("OFF", "off"),
    ("BAJO", "bajo"),
    ("MEDIO", "medio"),
    ("ALTO", "alto"),
    ("ULTRA", "ultra"),
]

OPCIONES_RESOLUCION = [
    ("Por defecto", "default"),
    ("3840x2160", "3840x2160"),
    ("5120x1440", "5120x1440"),
    ("3440x1440", "3440x1440"),
    ("2560x1440", "2560x1440"),
    ("1920x1080", "1920x1080"),
    ("1664x936", "1664x936"),
    ("1280x720", "1280x720"),
]

OPCIONES_ESCALADO = [
    ("Ultra Rendimiento", "ultra performance"),
    ("Rendimiento", "performance"),
    ("Balanceado", "balanced"),
    ("Calidad", "quality"),
    ("Ultra Calidad", "ultra quality"),
    ("Nativo / Desactivado", "off"),
    ("Por defecto", "default"),
]

# Paleta inspirada en GTA VI (crepúsculo / azul océano / coral atardecer) con saturación contenida
BG_NOCHE = "#0d0a18"
BG_GLASS = "#151226"
BG_GLASS_ELEVADO = "#1e1a36"
BG_INPUT = "#0e0b1a"
BORDE_GLASS = "#372f5e"
BORDE_SUAVE = "#272245"

TEXTO_PRINCIPAL = "#f4f1fb"
TEXTO_SECUNDARIO = "#bab2d1"

ACENTO_CIAN = "#6bbad9"
ACENTO_CIAN_BG = "#162b3f"
ACENTO_CORAL = "#e07a6d"
ACENTO_CORAL_BG = "#2e1a26"

# Colores corporativos de marca para el badge superior de GPU
NVIDIA_VERDE_BG = "#76b900"
NVIDIA_VERDE_HOVER = "#88d100"
NVIDIA_TEXTO = "#0a0f04"

AMD_ROJO_BG = "#ed1c24"
AMD_ROJO_HOVER = "#ff2e36"
AMD_TEXTO = "#ffffff"

ctk.set_appearance_mode("dark")


def _elegir_fuente(candidatas: tuple[str, ...], respaldo: str) -> str:
  try:
    disponibles = {f.lower() for f in tkfont.families()}
    for nombre in candidatas:
      if nombre.lower() in disponibles:
        return nombre
  except Exception:
    pass
  return respaldo


def _estilo_marca_gpu(marca: str) -> tuple[str, str, str]:
  """Devuelve (bg_color, hover_color, fg_color) según marca ('NVIDIA' o 'AMD')."""
  if (marca or "").strip().upper() == "AMD":
    return (AMD_ROJO_BG, AMD_ROJO_HOVER, AMD_TEXTO)
  return (NVIDIA_VERDE_BG, NVIDIA_VERDE_HOVER, NVIDIA_TEXTO)


def _normalizar_gpu(valor_gpu) -> tuple[str, str]:
  """Extrae siempre solo la marca ('NVIDIA' o 'AMD')."""
  if isinstance(valor_gpu, dict):
    partes_dict = [str(v) for v in valor_gpu.values() if v]
    crudo = " ".join(partes_dict)
  elif isinstance(valor_gpu, (list, tuple)):
    crudo = " ".join(str(x) for x in valor_gpu if x)
  else:
    crudo = str(valor_gpu or "")

  mayus = re.sub(r"[\[\]\{\}\"'']", "", crudo).upper()
  tiene_amd = any(k in mayus for k in ("AMD", "RADEON"))
  tiene_nvidia = any(k in mayus for k in ("NVIDIA", "GEFORCE", "RTX", "GTX"))

  if tiene_amd and not tiene_nvidia:
    return ("AMD", "AMD")
  if tiene_nvidia and not tiene_amd:
    return ("NVIDIA", "NVIDIA")
  if tiene_amd:
    return ("AMD", "AMD")
  return ("NVIDIA", "NVIDIA")


def _extraer_version(texto: str) -> str:
  if not texto:
    return ""
  m = re.search(r"v?\d+\.\d+(?:\.\d+)?", texto, flags=re.IGNORECASE)
  return m.group(0).lower().lstrip("v") if m else ""


def _ejecutar_powershell_oculto(script_ps: str, timeout: int = 4) -> str:
  """Ejecuta un comando de PowerShell sin mostrar ventana de consola en Windows."""
  if sys.platform != "win32":
    return ""
  flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
  cmd = ["powershell", "-NoProfile", "-Command", script_ps]
  return subprocess.check_output(
      cmd,
      text=True,
      stderr=subprocess.DEVNULL,
      timeout=timeout,
      creationflags=flags,
  ).strip()


def _obtener_info_gpu_sistema(respaldo_nombre: str = "GPU") -> tuple[str, int]:
  """Detecta nombre y VRAM en MB priorizando la GPU dedicada sobre gráficas integradas."""
  if sys.platform != "win32":
    return (respaldo_nombre or "GPU", 0)
  try:
    out = _ejecutar_powershell_oculto(
        "Get-CimInstance Win32_VideoController | "
        "Where-Object { $_.Name -notmatch 'Microsoft Basic|Virtual|Parsec|Remote' } | "
        "Select-Object Name,AdapterRAM | ConvertTo-Json -Compress"
    )
    if not out:
      return (respaldo_nombre or "GPU", 0)
    raw_items = json.loads(out)
    items = raw_items if isinstance(raw_items, list) else [raw_items]

    candidatos = []
    for item in items:
      if not isinstance(item, dict):
        continue
      nombre = str(item.get("Name") or "").strip()
      if not nombre:
        continue
      ram_raw = item.get("AdapterRAM") or 0
      ram_int = int(ram_raw) if str(ram_raw).lstrip("-").isdigit() else 0
      vram_mb = max(0, ram_int // (1024 * 1024)) if ram_int > 0 else 0
      up = nombre.upper()
      es_dedicada = any(
          k in up
          for k in (
              "NVIDIA",
              "GEFORCE",
              "RTX",
              "GTX",
              "RX ",
              "RADEON RX",
              "ARC ",
          )
      ) and "RADEON(TM) GRAPHICS" not in up
      puntaje = (1 if es_dedicada else 0, vram_mb)
      candidatos.append((puntaje, nombre, vram_mb))

    if not candidatos:
      return (respaldo_nombre or "GPU", 0)

    candidatos.sort(key=lambda x: x[0], reverse=True)
    _, mejor_nombre, mejor_vram = candidatos[0]
    return (mejor_nombre, mejor_vram)
  except Exception:
    return (respaldo_nombre or "GPU", 0)


def _obtener_specs_hardware(respaldo_gpu: str = "GPU") -> tuple[str, str, str]:
  """Devuelve (gpu_nombre, cpu_nombre, ram_texto) sin depender de stream_budget."""
  gpu_nombre, _ = _obtener_info_gpu_sistema(respaldo_gpu)
  cpu_nombre = (platform.processor() or "CPU").strip()
  ram_texto = "RAM N/D"

  if sys.platform == "win32":
    try:
      out = _ejecutar_powershell_oculto(
          "$cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name).Trim(); "
          "$ramBytes = (Get-CimInstance Win32_ComputerSystem | Select-Object -First 1 -ExpandProperty TotalPhysicalMemory); "
          "@{ cpu = $cpu; ram_bytes = $ramBytes } | ConvertTo-Json -Compress"
      )
      if out:
        data = json.loads(out)
        if isinstance(data, dict):
          if data.get("cpu"):
            cpu_nombre = str(data["cpu"]).strip()
          ram_bytes = int(data.get("ram_bytes") or 0)
          if ram_bytes > 0:
            ram_gb = math.ceil(ram_bytes / (1024**3))
            ram_texto = f"{ram_gb} GB"
    except Exception:
      pass

  if (
      ram_texto == "RAM N/D"
      and hasattr(ctypes, "windll")
      and sys.platform == "win32"
  ):
    try:

      class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

      mem = MEMORYSTATUSEX()
      mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
      if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
        ram_gb = math.ceil(mem.ullTotalPhys / (1024**3))
        ram_texto = f"{ram_gb} GB"
    except Exception:
      pass

  return (gpu_nombre or respaldo_gpu or "GPU", cpu_nombre or "CPU", ram_texto)


def _leer_perfil_options_ini(ruta_larp: str) -> str:
  if not ruta_larp:
    return "series-x"
  ini = Path(ruta_larp) / "options.ini"
  if not ini.exists():
    return "series-x"
  try:
    txt = ini.read_text(encoding="utf-8", errors="ignore").lower()
    if "series-s" in txt and "series-x" not in txt:
      return "series-s"
  except Exception:
    pass
  return "series-x"


def _calcular_stream_budget_moderado(
    nombre_gpu: str, vram_mb: int, perfil: str = "series-x"
) -> str:
  """Calcula stream_budget evitando falsos topes de 4 GB por límite uint32 en WMI."""
  nombre_up = (nombre_gpu or "").upper()
  limite_perfil = 3977 if perfil == "series-s" else 6236

  es_nueva_gen = any(
      k in nombre_up
      for k in (
          "RTX 40",
          "RTX 50",
          "RX 7",
          "RX 8",
          "RX 9",
          "ARC B",
      )
  )
  es_gama_media_alta = any(
      k in nombre_up
      for k in (
          "5060 TI",
          "4060 TI",
          "4070",
          "4080",
          "4090",
          "5070",
          "5080",
          "5090",
          "3060 TI",
          "3070",
          "3080",
          "3090",
          "6700",
          "6800",
          "6900",
          "7700",
          "7800",
          "7900",
          "9060",
          "9070",
      )
  )

  if 4000 <= vram_mb <= 4100 and (es_nueva_gen or es_gama_media_alta):
    return "default"

  if vram_mb <= 0 or vram_mb >= 8000:
    return "default"

  if es_gama_media_alta and es_nueva_gen:
    return "default"

  if vram_mb >= 5500:
    if perfil == "series-s":
      return "default" if es_nueva_gen else "3600"
    return "default" if es_nueva_gen else "4500"

  if perfil == "series-s":
    objetivo = 3200 if es_nueva_gen else 2900
  else:
    objetivo = 3800 if es_nueva_gen else 3400

  return str(min(objetivo, limite_perfil - 200))


def _escribir_stream_budget_ini(ruta_larp: str, valor: str) -> Path | None:
  if not ruta_larp:
    return None
  ini = Path(ruta_larp) / "options.ini"
  if not ini.exists():
    return None

  lineas = ini.read_text(encoding="utf-8", errors="ignore").splitlines()
  actualizada = False
  for i, linea in enumerate(lineas):
    limpia = linea.strip()
    if (
        limpia
        and not limpia.startswith((";", "#"))
        and "=" in linea
        and linea.split("=", 1)[0].strip().lower() == "stream_budget"
    ):
      lineas[i] = f"stream_budget = {valor}"
      actualizada = True
      break

  if not actualizada:
    lineas.append(f"stream_budget = {valor}")

  ini.write_text("\n".join(lineas) + "\n", encoding="utf-8")
  return ini


class LarpManagerGUI:

  def __init__(self, root: tk.Tk):
    self.root = root
    self.root.title("Manager Launcher")
    self.root.geometry("980x770")
    self.root.minsize(850, 690)
    self.root.configure(bg=BG_NOCHE)
    self._aplicar_icono_ventana()
    self._aplicar_barra_oscura_windows()

    fuente_vice = _elegir_fuente(
        ("Pricedown Bl", "Pricedown", "Impact", "Arial Black"), "Impact"
    )
    fuente_ui = _elegir_fuente(
        ("Segoe UI", "Calibri", "Arial", "Helvetica"), "Arial"
    )

    self.fuente_titulo = (fuente_vice, 27, "normal")
    self.fuente_seccion = (fuente_vice, 16, "normal")
    self.fuente_boton = (fuente_vice, 15, "normal")
    self.fuente_normal = (fuente_ui, 12, "normal")
    self.fuente_desc = (fuente_ui, 12, "normal")
    self.fuente_specs = (fuente_ui, 11, "normal")

    config = self._cargar_config()
    self._aplicar_opacidad(0.99)

    ruta_inicial = detectar_carpeta_larp_automatica(
        config.get("larp_dir", ""), log=lambda _: None
    ) or config.get("larp_dir", "")
    self.larp_dir = ctk.StringVar(value=ruta_inicial)
    self.saves_dir_guardada = str(config.get("saves_dir", "")).strip()
    self.stream_budget_modo = str(
        config.get("stream_budget_modo", "auto")
    ).strip()
    self.gpu_var = ctk.StringVar(value="NVIDIA")
    self.gpu_badge_var = ctk.StringVar(value="NVIDIA")
    self.specs_3lineas_var = ctk.StringVar(
        value="GPU: detectando...\nCPU: detectando...\nRAM: detectando..."
    )
    self.estado_var = ctk.StringVar(value="Listo.")
    self.version_actual_var = ctk.StringVar(
        value="Versión actual: detectando..."
    )
    self.aviso_update_var = ctk.StringVar(
        value="Comprobando actualizaciones..."
    )
    self.notificacion_principal_var = ctk.StringVar(value="")

    self.hay_update_pendiente = False
    self.seccion_activa = "lanzar"
    self.calidad_activa = ""
    self.estado_rt_actual = "bajo"
    self.resolucion_actual = "1920x1080"
    self.escalado_actual = "balanced"
    self._vigilando_juego = False
    self._sincronizando_gpu = False
    self._ultimo_mensaje_accion = "Listo."

    self.canvas_fondo = None
    self._items_canvas_tarjetas = {}
    self.banner = None
    self.marco_ruta = None
    self.barra_menu = None
    self.contenedor_secciones = None
    self.marco_estado = None
    self.btn_configurar = None
    self.btn_rt_manual = None
    self.btn_resolucion = None
    self.btn_escalado = None
    self.lbl_gpu_badge = None
    self.radio_nvidia = None
    self.radio_amd = None
    self.botones_calidad = {}
    self.lbl_info_config = None
    self.lbl_aviso_update = None
    self.banner_notificacion = None
    self.lbl_notificacion = None
    self.btn_ir_actualizador = None
    self.frames_seccion = {}
    self.botones_menu = {}

    self._construir_interfaz()
    self._aplicar_estilo_gpu_activo()
    self._actualizar_estado_hardware()
    self.root.protocol("WM_DELETE_WINDOW", self._al_cerrar_programa)
    self.larp_dir.trace_add(
        "write", lambda *_: self._refrescar_todo_al_cambiar_ruta()
    )
    self.gpu_var.trace_add("write", lambda *_: self._al_cambiar_gpu_radio())
    self._refrescar_estado_config()
    self._sincronizar_ajustes_ini()
    self._detectar_version_local()
    self._seleccionar_seccion("lanzar")
    self.root.after(150, self._iniciar_arranque_automatico)

  def _dibujar_fondo_gta6(self, event=None):
    if not self.canvas_fondo:
      return
    w = max(1, self.canvas_fondo.winfo_width())
    h = max(1, self.canvas_fondo.winfo_height())
    self.canvas_fondo.delete("bg_gta6")

    franjas = (
        "#130926",
        "#200c38",
        "#351047",
        "#521754",
        "#782257",
        "#a13352",
        "#c94c4a",
        "#e67347",
        "#29143d",
        "#130924",
    )
    n = len(franjas)
    alto_franja = max(1, h // n + 1)
    for i, color in enumerate(franjas):
      y0 = i * alto_franja
      y1 = h if i == n - 1 else (i + 1) * alto_franja
      self.canvas_fondo.create_rectangle(
          0, y0, w, y1, fill=color, outline=color, tags="bg_gta6"
      )

    cx = int(w * 0.50)
    cy = int(h * 0.86)
    radio = max(55, int(min(w, h) * 0.17))
    self.canvas_fondo.create_oval(
        cx - radio,
        cy - radio,
        cx + radio,
        cy + radio,
        fill="#f08b54",
        outline="",
        tags="bg_gta6",
    )
    for idx_linea in range(1, 6):
      y_l = cy - int(radio * 0.10) + (idx_linea * 11)
      grosor = max(2, idx_linea + 1)
      self.canvas_fondo.create_rectangle(
          cx - radio - 12,
          y_l,
          cx + radio + 12,
          y_l + grosor,
          fill="#29143d",
          outline="",
          tags="bg_gta6",
      )

    for base_x, altura, dir_x in (
        (int(w * 0.06), int(h * 0.28), 1),
        (int(w * 0.12), int(h * 0.21), 1),
        (int(w * 0.94), int(h * 0.28), -1),
        (int(w * 0.88), int(h * 0.21), -1),
    ):
      base_y = h
      punta_x = base_x + (16 * dir_x)
      punta_y = base_y - altura
      self.canvas_fondo.create_line(
          base_x,
          base_y,
          punta_x,
          punta_y,
          fill="#0b0614",
          width=max(4, int(w * 0.005)),
          tags="bg_gta6",
      )
      for dx, dy in (
          (34 * dir_x, -12),
          (26 * dir_x, 9),
          (-18 * dir_x, -8),
          (14 * dir_x, -20),
          (38 * dir_x, 2),
      ):
        self.canvas_fondo.create_line(
            punta_x,
            punta_y,
            punta_x + dx,
            punta_y + dy,
            fill="#0b0614",
            width=3,
            tags="bg_gta6",
        )

    self.canvas_fondo.tag_lower("bg_gta6")
    self._posicionar_tarjetas_en_canvas(w, h)

  def _posicionar_tarjetas_en_canvas(self, w: int, h: int):
    if not self.canvas_fondo or not self._items_canvas_tarjetas:
      return
    margen_x = 18
    ancho_util = max(320, w - (margen_x * 2))

    y_actual = 12
    bloques_fijos = [
        (self.banner, 84, 8),
        (self.marco_ruta, 92, 8),
        (
            self.banner_notificacion
            if (self.banner_notificacion and self.hay_update_pendiente)
            else None,
            52,
            8,
        ),
        (self.barra_menu, 42, 8),
    ]

    for widget, alto_fijo, gap in bloques_fijos:
      item_id = self._items_canvas_tarjetas.get(widget)
      if not item_id:
        continue
      if widget is None:
        self.canvas_fondo.itemconfigure(item_id, state="hidden")
        continue
      self.canvas_fondo.itemconfigure(item_id, state="normal")
      self.canvas_fondo.coords(item_id, margen_x, y_actual)
      self.canvas_fondo.itemconfigure(item_id, width=ancho_util, height=alto_fijo)
      y_actual += alto_fijo + gap

    alto_estado = 94
    y_estado = max(y_actual + 140, h - alto_estado - 12)
    alto_central = max(210, y_estado - y_actual - 8)

    item_central = self._items_canvas_tarjetas.get(self.contenedor_secciones)
    if item_central:
      self.canvas_fondo.coords(item_central, margen_x, y_actual)
      self.canvas_fondo.itemconfigure(
          item_central, width=ancho_util, height=alto_central
      )

    item_estado = self._items_canvas_tarjetas.get(self.marco_estado)
    if item_estado:
      self.canvas_fondo.coords(item_estado, margen_x, y_estado)
      self.canvas_fondo.itemconfigure(
          item_estado, width=ancho_util, height=alto_estado
      )

  def _al_cambiar_gpu_radio(self):
    if self._sincronizando_gpu:
      return
    marca = (self.gpu_var.get() or "NVIDIA").strip().upper()
    if marca not in ("NVIDIA", "AMD"):
      marca = "NVIDIA"
    self.gpu_badge_var.set(marca)
    self._aplicar_estilo_gpu_activo()
    self._actualizar_estado_hardware()

  def _aplicar_estilo_gpu_activo(self):
    marca = self.gpu_badge_var.get() or self.gpu_var.get() or "NVIDIA"
    bg_marca, _, fg_marca = _estilo_marca_gpu(marca)
    if self.lbl_gpu_badge:
      self.lbl_gpu_badge.configure(bg=bg_marca, fg=fg_marca)
    if self.radio_nvidia:
      self.radio_nvidia.configure(
          fg_color=ACENTO_CIAN,
          hover_color="#82c9e3",
          border_color=ACENTO_CIAN,
      )
    if self.radio_amd:
      self.radio_amd.configure(
          fg_color=ACENTO_CIAN,
          hover_color="#82c9e3",
          border_color=ACENTO_CIAN,
      )

  def _actualizar_estado_hardware(self, prefijo_accion: str = ""):
    if prefijo_accion:
      self._ultimo_mensaje_accion = prefijo_accion
      self.estado_var.set(prefijo_accion)

    def _worker():
      gpu_sys, cpu_sys, ram_sys = _obtener_specs_hardware(
          self.gpu_badge_var.get()
      )
      marca_real, marca_etiqueta = _normalizar_gpu(gpu_sys)
      bloque_3lineas = (
          f"GPU: {gpu_sys}\nCPU: {cpu_sys}\nRAM: {ram_sys}"
      )

      def _aplicar():
        self.specs_3lineas_var.set(bloque_3lineas)
        if gpu_sys and gpu_sys != "GPU":
          self._sincronizando_gpu = True
          try:
            self.gpu_var.set(marca_real)
            self.gpu_badge_var.set(marca_etiqueta)
          finally:
            self._sincronizando_gpu = False
          self._aplicar_estilo_gpu_activo()

      self.root.after(0, _aplicar)

    threading.Thread(target=_worker, daemon=True).start()

  def _aplicar_icono_ventana(self):
    base_interno = Path(getattr(sys, "_MEIPASS", _CARPETA_APP))
    candidatos = (
        _CARPETA_APP / "icono.ico",
        _CARPETA_APP / "logo.ico",
        _CARPETA_APP / "assets" / "icono.ico",
        _CARPETA_APP / "assets" / "logo.ico",
        base_interno / "icono.ico",
        base_interno / "logo.ico",
        base_interno / "assets" / "icono.ico",
        base_interno / "assets" / "logo.ico",
    )
    for ruta in candidatos:
      if ruta.exists() and ruta.is_file():
        try:
          self.root.iconbitmap(str(ruta))
          return
        except Exception:
          pass

  def _aplicar_barra_oscura_windows(self):
    if sys.platform != "win32":
      return
    try:
      self.root.update_idletasks()
      hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
      if not hwnd:
        hwnd = self.root.winfo_id()
      oscuro = ctypes.c_int(1)
      for attr in (20, 19):
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, attr, ctypes.byref(oscuro), ctypes.sizeof(oscuro)
        )
      color_barra = ctypes.c_int(0x00180B12)
      ctypes.windll.dwmapi.DwmSetWindowAttribute(
          hwnd, 35, ctypes.byref(color_barra), ctypes.sizeof(color_barra)
      )
    except Exception:
      pass

  def _aplicar_opacidad(self, valor: float):
    try:
      limpio = max(0.75, min(1.0, float(valor)))
      self.root.attributes("-alpha", limpio)
    except Exception:
      pass

  def _cargar_config(self) -> dict:
    if ARCHIVO_CONFIG.exists():
      try:
        data = json.loads(ARCHIVO_CONFIG.read_text(encoding="utf-8"))
        if isinstance(data, dict):
          return data
      except Exception:
        pass
    return {}

  def _guardar_config(self) -> None:
    try:
      payload = {
          "larp_dir": self.larp_dir.get().strip(),
          "saves_dir": self.saves_dir_guardada,
          "stream_budget_modo": self.stream_budget_modo,
      }
      ARCHIVO_CONFIG.write_text(
          json.dumps(payload, indent=2), encoding="utf-8"
      )
    except Exception:
      pass

  def _resolver_ruta_larp(self, ruta_cruda: str, crear: bool = False) -> str:
    limpia = ruta_cruda.strip()
    if not limpia:
      return ""
    resuelta = detectar_carpeta_larp_automatica(limpia, log=lambda _: None)
    base = Path(resuelta or limpia).resolve()
    if base.name.lower() != "larp" and not (base / "bin").exists():
      base = base / "Larp"
    if crear:
      base.mkdir(parents=True, exist_ok=True)
    return str(base)

  def _buscar_todos_settings_ini(self) -> list[Path]:
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta:
      return []
    base = Path(ruta)
    candidatos = [
        base / "data" / "0" / "settings.ini",
        base / "bin" / "data" / "0" / "settings.ini",
        base / "settings.ini",
        base / "bin" / "settings.ini",
        base.parent / "data" / "0" / "settings.ini",
        base.parent / "settings.ini",
    ]
    for sub in ("data", "bin"):
      carpeta_sub = base / sub
      if carpeta_sub.exists() and carpeta_sub.is_dir():
        for encontrado in carpeta_sub.rglob("settings.ini"):
          if encontrado not in candidatos:
            candidatos.insert(0, encontrado)

    encontrados: list[Path] = []
    for c in candidatos:
      if c.exists() and c.is_file() and c not in encontrados:
        encontrados.append(c)
    return encontrados

  def _buscar_settings_ini(self) -> Path | None:
    encontrados = self._buscar_todos_settings_ini()
    if encontrados:
      return encontrados[0]
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta:
      return None
    return Path(ruta) / "data" / "0" / "settings.ini"

  def _leer_clave_picture_ini(self, clave_objetivo: str, defecto: str) -> str:
    ini = self._buscar_settings_ini()
    if not ini or not ini.exists():
      return defecto
    seccion = None
    try:
      for linea in ini.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = linea.strip()
        if not s or s.startswith((";", "#")):
          continue
        if s.startswith("[") and s.endswith("]"):
          seccion = s[1:-1].strip().lower()
          continue
        if seccion == "picture" and "=" in s:
          clave, val = [x.strip() for x in s.split("=", 1)]
          if clave.lower() == clave_objetivo.lower() and val:
            return val.replace("_", " ")
    except Exception:
      pass
    return defecto

  def _escribir_clave_en_archivo_ini(
      self, ini: Path, clave: str, valor: str
  ) -> None:
    ini.parent.mkdir(parents=True, exist_ok=True)
    if not ini.exists():
      ini.write_text("[picture]\n", encoding="utf-8")

    lineas = ini.read_text(encoding="utf-8", errors="ignore").splitlines()
    seccion_actual = None
    indice_picture = None
    actualizada = False

    for i, linea in enumerate(lineas):
      s = linea.strip()
      if s.startswith("[") and s.endswith("]"):
        seccion_actual = s[1:-1].strip().lower()
        if seccion_actual == "picture":
          indice_picture = i
        continue
      if (
          seccion_actual == "picture"
          and not s.startswith((";", "#"))
          and "=" in linea
      ):
        nombre = linea.split("=", 1)[0].strip().lower()
        if nombre == clave.lower():
          lineas[i] = f"{clave} = {valor}"
          actualizada = True
          break

    if not actualizada:
      if indice_picture is not None:
        lineas.insert(indice_picture + 1, f"{clave} = {valor}")
      else:
        lineas.extend(["", "[picture]", f"{clave} = {valor}"])

    ini.write_text("\n".join(lineas) + "\n", encoding="utf-8")

  def _guardar_clave_picture_ini(self, clave: str, valor: str) -> Path:
    objetivos = self._buscar_todos_settings_ini()
    principal = self._buscar_settings_ini()
    if not principal:
      raise RuntimeError("No se encontró la ruta de Larp para settings.ini.")
    if not objetivos:
      objetivos = [principal]
    for archivo in objetivos:
      self._escribir_clave_en_archivo_ini(archivo, clave, valor)
    return principal

  def _sincronizar_ajustes_ini(self):
    self.resolucion_actual = self._leer_clave_picture_ini(
        "resolution", "1920x1080"
    )
    if self.btn_resolucion:
      self.btn_resolucion.configure(
          text=f"Resolución: {self.resolucion_actual} ▾"
      )

    self.escalado_actual = self._leer_clave_picture_ini(
        "upscaler_mode", "balanced"
    )
    etiqueta_esc = next(
        (lbl for lbl, val in OPCIONES_ESCALADO if val == self.escalado_actual),
        self.escalado_actual,
    )
    if self.btn_escalado:
      self.btn_escalado.configure(text=f"Escalado: {etiqueta_esc} ▾")

  def _obtener_version_local_limpia(self) -> str:
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta or not Path(ruta).exists():
      return ""

    base = Path(ruta)
    for nombre_archivo in ("version.txt", "VERSION", "build.txt", "release.txt"):
      for candidato in (base / nombre_archivo, base / "bin" / nombre_archivo):
        if candidato.exists() and candidato.is_file():
          try:
            contenido = candidato.read_text(
                encoding="utf-8", errors="ignore"
            ).strip()
            if contenido:
              return contenido.splitlines()[0].strip()
          except Exception:
            pass

    for nombre_json in ("version.json", "manifest.json", "info.json"):
      for candidato in (base / nombre_json, base / "bin" / nombre_json):
        if candidato.exists() and candidato.is_file():
          try:
            datos = json.loads(
                candidato.read_text(encoding="utf-8", errors="ignore")
            )
            if isinstance(datos, dict):
              for clave in ("version", "tag", "tag_name", "build"):
                if datos.get(clave):
                  return str(datos[clave]).strip()
          except Exception:
            pass

    return ""

  def _detectar_version_local(self):
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta or not Path(ruta).exists():
      self.version_actual_var.set("Versión actual: no instalada")
      return

    version_str = self._obtener_version_local_limpia()
    if version_str:
      self.version_actual_var.set(f"Versión actual: {version_str}")
    elif (Path(ruta) / "bin").exists():
      self.version_actual_var.set(
          "Versión actual: instalada (sin etiqueta de versión)"
      )
    else:
      self.version_actual_var.set("Versión actual: no instalada")

  def _refrescar_todo_al_cambiar_ruta(self):
    self._refrescar_estado_config()
    self._sincronizar_ajustes_ini()
    self._detectar_version_local()

  def _refrescar_estado_config(self):
    if not self.btn_configurar or not self.lbl_info_config:
      return
    ruta = self.larp_dir.get().strip()
    if not ruta:
      self.btn_configurar.configure(
          text="Juego",
          fg_color=BG_GLASS_ELEVADO,
          hover_color="#292447",
          text_color=TEXTO_PRINCIPAL,
          border_color=ACENTO_CIAN,
      )
      self.lbl_info_config.configure(
          text="Selecciona primero la carpeta de Larp."
      )
      return

    if tiene_game_dir_configurado(ruta):
      self.btn_configurar.configure(
          text="Juego (listo)",
          fg_color=ACENTO_CIAN_BG,
          hover_color="#1d3852",
          text_color=ACENTO_CIAN,
          border_color=ACENTO_CIAN,
      )
      self.lbl_info_config.configure(
          text="Ruta configurada. Selecciona Series S o Series X para iniciar."
      )
    else:
      self.btn_configurar.configure(
          text="Juego (requerido)",
          fg_color=ACENTO_CORAL_BG,
          hover_color="#402230",
          text_color=ACENTO_CORAL,
          border_color=ACENTO_CORAL,
      )
      self.lbl_info_config.configure(
          text="Configura la carpeta de tu copia del juego antes de lanzar."
      )

  def _centrar_ventana(self, win: ctk.CTkToplevel, ancho: int, alto: int) -> None:
    self.root.update_idletasks()
    rx = self.root.winfo_rootx()
    ry = self.root.winfo_rooty()
    rw = self.root.winfo_width()
    rh = self.root.winfo_height()
    x = rx + max(0, (rw - ancho) // 2)
    y = ry + max(0, (rh - alto) // 2)
    win.geometry(f"{ancho}x{alto}+{x}+{y}")

  def _abrir_selector_flotante(
      self,
      titulo: str,
      opciones: list[tuple[str, str]],
      valor_actual: str,
      al_elegir,
      acento: str = ACENTO_CIAN,
  ):
    alto_ventana = max(250, 115 + len(opciones) * 42)
    ancho_ventana = 360
    win = ctk.CTkToplevel(self.root)
    win.title(titulo)
    self._centrar_ventana(win, ancho_ventana, alto_ventana)
    win.resizable(False, False)
    win.transient(self.root)
    win.grab_set()
    try:
      win.attributes("-alpha", 0.99)
    except Exception:
      pass

    tarjeta = ctk.CTkFrame(
        win,
        fg_color=BG_GLASS,
        border_color=acento,
        border_width=1,
        corner_radius=12,
    )
    tarjeta.pack(fill="both", expand=True, padx=12, pady=12)

    tk.Label(
        tarjeta,
        text=titulo.upper(),
        bg=BG_GLASS,
        fg=acento,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=14, pady=(10, 8))

    for etiqueta, valor in opciones:
      es_actual = str(valor) == str(valor_actual)
      texto_btn = f"{etiqueta}  [actual]" if es_actual else etiqueta

      def _elegir(v=valor, lbl=etiqueta):
        win.destroy()
        al_elegir(v, lbl)

      ctk.CTkButton(
          tarjeta,
          text=texto_btn,
          fg_color=ACENTO_CIAN_BG if es_actual else BG_GLASS_ELEVADO,
          hover_color="#1d3852" if es_actual else "#292447",
          text_color=ACENTO_CIAN if es_actual else TEXTO_PRINCIPAL,
          border_color=ACENTO_CIAN if es_actual else BORDE_GLASS,
          border_width=1,
          font=self.fuente_boton,
          height=35,
          corner_radius=8,
          command=_elegir,
      ).pack(fill="x", padx=14, pady=3)

    self.root.wait_window(win)

  def _popup(self, titulo: str, mensaje: str, acento: str = ACENTO_CIAN):
    ancho, alto = 490, 220
    win = ctk.CTkToplevel(self.root)
    win.title(titulo)
    self._centrar_ventana(win, ancho, alto)
    win.resizable(False, False)
    win.transient(self.root)
    win.grab_set()

    tarjeta = ctk.CTkFrame(
        win,
        fg_color=BG_GLASS,
        border_color=acento,
        border_width=1,
        corner_radius=12,
    )
    tarjeta.pack(fill="both", expand=True, padx=12, pady=12)

    tk.Label(
        tarjeta,
        text=titulo.upper(),
        bg=BG_GLASS,
        fg=acento,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=16, pady=(14, 6))

    tk.Label(
        tarjeta,
        text=mensaje,
        bg=BG_GLASS,
        fg=TEXTO_PRINCIPAL,
        font=self.fuente_desc,
        wraplength=435,
        justify="left",
    ).pack(anchor="w", padx=16, pady=(0, 14))

    ctk.CTkButton(
        tarjeta,
        text="Aceptar",
        fg_color=ACENTO_CIAN_BG,
        hover_color="#1d3852",
        text_color=ACENTO_CIAN,
        border_color=ACENTO_CIAN,
        border_width=1,
        font=self.fuente_boton,
        height=40,
        corner_radius=8,
        command=win.destroy,
    ).pack(anchor="e", padx=16, pady=(0, 14))

    self.root.wait_window(win)

  def _iniciar_progreso(self, texto: str):
    self._ultimo_mensaje_accion = texto
    self.estado_var.set(texto)
    self.barra.configure(mode="indeterminate")
    self.barra.start()

  def _finalizar_progreso(self, texto: str):
    self.barra.stop()
    self.barra.configure(mode="determinate")
    self.barra.set(0)
    self._actualizar_estado_hardware(texto)

  def _actualizar_apariencia_menu(self):
    for nombre, btn in self.botones_menu.items():
      es_actualizador = nombre == "actualizador"
      etiqueta = (
          "ACTUALIZADOR • 1"
          if (es_actualizador and self.hay_update_pendiente)
          else ("ACTUALIZADOR" if es_actualizador else btn.cget("text"))
      )

      if nombre == self.seccion_activa:
        btn.configure(
            text=etiqueta,
            fg_color=ACENTO_CIAN_BG,
            text_color=ACENTO_CIAN,
            border_color=ACENTO_CORAL
            if (self.hay_update_pendiente and es_actualizador)
            else ACENTO_CIAN,
        )
      elif es_actualizador and self.hay_update_pendiente:
        btn.configure(
            text=etiqueta,
            fg_color=ACENTO_CORAL_BG,
            text_color=ACENTO_CORAL,
            border_color=ACENTO_CORAL,
        )
      else:
        btn.configure(
            text=etiqueta,
            fg_color=BG_GLASS,
            text_color=TEXTO_PRINCIPAL,
            border_color=BORDE_GLASS,
        )

  def _establecer_notificacion_update(self, activa: bool, texto: str = ""):
    self.hay_update_pendiente = activa
    self._actualizar_apariencia_menu()
    if self.banner_notificacion:
      if activa and texto:
        self.notificacion_principal_var.set(texto)
      else:
        self.notificacion_principal_var.set("")
    if self.canvas_fondo:
      self._posicionar_tarjetas_en_canvas(
          max(1, self.canvas_fondo.winfo_width()),
          max(1, self.canvas_fondo.winfo_height()),
      )

  def _seleccionar_seccion(self, clave: str):
    if clave not in self.frames_seccion:
      return
    self.seccion_activa = clave
    for nombre, frame in self.frames_seccion.items():
      if nombre == clave:
        frame.pack(fill="both", expand=True)
      else:
        frame.pack_forget()

    if clave == "lanzar":
      self._sincronizar_ajustes_ini()

    self._actualizar_apariencia_menu()

  def _construir_interfaz(self):
    self.canvas_fondo = tk.Canvas(
        self.root, bg=BG_NOCHE, highlightthickness=0, bd=0
    )
    self.canvas_fondo.pack(fill="both", expand=True)
    self.canvas_fondo.bind("<Configure>", self._dibujar_fondo_gta6)

    self.banner = ctk.CTkFrame(
        self.canvas_fondo,
        fg_color=BG_GLASS,
        border_color=BORDE_GLASS,
        border_width=1,
        corner_radius=12,
    )

    zona_titulo = ctk.CTkFrame(self.banner, fg_color="transparent")
    zona_titulo.pack(side="left", padx=18, pady=10)

    tk.Label(
        zona_titulo,
        text="MANAGER LAUNCHER",
        bg=BG_GLASS,
        fg=ACENTO_CORAL,
        font=self.fuente_titulo,
    ).pack(anchor="w")

    zona_der = ctk.CTkFrame(self.banner, fg_color="transparent")
    zona_der.pack(side="right", padx=16, pady=8)

    self.lbl_gpu_badge = tk.Label(
        zona_der,
        textvariable=self.gpu_badge_var,
        bg=NVIDIA_VERDE_BG,
        fg=NVIDIA_TEXTO,
        font=self.fuente_boton,
        padx=14,
        pady=6,
    )
    self.lbl_gpu_badge.pack(side="right", padx=(14, 0))

    tk.Label(
        zona_der,
        textvariable=self.specs_3lineas_var,
        bg=BG_GLASS,
        fg=TEXTO_SECUNDARIO,
        font=self.fuente_specs,
        justify="left",
        anchor="w",
    ).pack(side="left")

    self.marco_ruta = ctk.CTkFrame(
        self.canvas_fondo,
        fg_color=BG_GLASS,
        border_color=BORDE_GLASS,
        border_width=1,
        corner_radius=12,
    )

    tk.Label(
        self.marco_ruta,
        text="CARPETA DE LARP",
        bg=BG_GLASS,
        fg=ACENTO_CIAN,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=14, pady=(8, 4))

    fila_ruta = ctk.CTkFrame(self.marco_ruta, fg_color="transparent")
    fila_ruta.pack(fill="x", padx=14, pady=(0, 10))

    ctk.CTkEntry(
        fila_ruta,
        textvariable=self.larp_dir,
        fg_color=BG_INPUT,
        text_color=TEXTO_PRINCIPAL,
        border_color=BORDE_SUAVE,
        font=self.fuente_normal,
        height=38,
        corner_radius=8,
    ).pack(side="left", fill="x", expand=True, padx=(0, 10))

    ctk.CTkButton(
        fila_ruta,
        text="Cambiar carpeta",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=TEXTO_PRINCIPAL,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=40,
        corner_radius=8,
        command=self._seleccionar_carpeta,
    ).pack(side="right")

    self.banner_notificacion = ctk.CTkFrame(
        self.canvas_fondo,
        fg_color=ACENTO_CORAL_BG,
        border_color=ACENTO_CORAL,
        border_width=1,
        corner_radius=12,
    )

    self.lbl_notificacion = tk.Label(
        self.banner_notificacion,
        textvariable=self.notificacion_principal_var,
        bg=ACENTO_CORAL_BG,
        fg=TEXTO_PRINCIPAL,
        font=self.fuente_desc,
        anchor="w",
        justify="left",
    )
    self.lbl_notificacion.pack(
        side="left", fill="x", expand=True, padx=14, pady=6
    )

    self.btn_ir_actualizador = ctk.CTkButton(
        self.banner_notificacion,
        text="Ver actualización",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=ACENTO_CORAL,
        border_color=ACENTO_CORAL,
        border_width=1,
        font=self.fuente_boton,
        height=34,
        corner_radius=8,
        command=lambda: self._seleccionar_seccion("actualizador"),
    )
    self.btn_ir_actualizador.pack(side="right", padx=(8, 14), pady=6)

    self.barra_menu = ctk.CTkFrame(
        self.canvas_fondo,
        fg_color="transparent",
    )

    secciones = [
        ("lanzar", "LANZAR"),
        ("actualizador", "ACTUALIZADOR"),
        ("optimizacion", "STREAMLINE Y MFG"),
        ("shaders", "SHADERS"),
        ("partidas", "PARTIDAS"),
    ]

    for idx, (clave, etiqueta) in enumerate(secciones):
      btn = ctk.CTkButton(
          self.barra_menu,
          text=etiqueta,
          fg_color=BG_GLASS,
          hover_color=BG_GLASS_ELEVADO,
          text_color=TEXTO_PRINCIPAL,
          border_color=BORDE_GLASS,
          border_width=1,
          font=self.fuente_boton,
          height=40,
          corner_radius=8,
          command=lambda c=clave: self._seleccionar_seccion(c),
      )
      btn.pack(
          side="left",
          fill="x",
          expand=True,
          padx=(0, 8 if idx < len(secciones) - 1 else 0),
      )
      self.botones_menu[clave] = btn

    self.contenedor_secciones = ctk.CTkFrame(
        self.canvas_fondo,
        fg_color=BG_GLASS,
        border_color=BORDE_GLASS,
        border_width=1,
        corner_radius=12,
    )

    for clave in (
        "lanzar",
        "actualizador",
        "optimizacion",
        "shaders",
        "partidas",
    ):
      frame = ctk.CTkFrame(self.contenedor_secciones, fg_color="transparent")
      self.frames_seccion[clave] = frame

    self._poblar_lanzar(self.frames_seccion["lanzar"])
    self._poblar_actualizador(self.frames_seccion["actualizador"])
    self._poblar_optimizacion(self.frames_seccion["optimizacion"])
    self._poblar_shaders(self.frames_seccion["shaders"])
    self._poblar_partidas(self.frames_seccion["partidas"])

    self.marco_estado = ctk.CTkFrame(
        self.canvas_fondo,
        fg_color=BG_GLASS,
        border_color=BORDE_GLASS,
        border_width=1,
        corner_radius=12,
    )

    tk.Label(
        self.marco_estado,
        text="ESTADO",
        bg=BG_GLASS,
        fg=ACENTO_CIAN,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=14, pady=(6, 2))

    tk.Label(
        self.marco_estado,
        textvariable=self.estado_var,
        bg=BG_GLASS,
        fg=TEXTO_SECUNDARIO,
        font=self.fuente_desc,
        wraplength=910,
        justify="left",
    ).pack(anchor="w", padx=14, pady=(0, 6))

    self.barra = ctk.CTkProgressBar(
        self.marco_estado,
        fg_color=BG_INPUT,
        progress_color=ACENTO_CORAL,
        height=12,
        corner_radius=6,
    )
    self.barra.pack(fill="x", padx=14, pady=(0, 10))
    self.barra.set(0)

    self._items_canvas_tarjetas = {
        self.banner: self.canvas_fondo.create_window(
            18, 12, window=self.banner, anchor="nw"
        ),
        self.marco_ruta: self.canvas_fondo.create_window(
            18, 104, window=self.marco_ruta, anchor="nw"
        ),
        self.banner_notificacion: self.canvas_fondo.create_window(
            18, 204, window=self.banner_notificacion, anchor="nw", state="hidden"
        ),
        self.barra_menu: self.canvas_fondo.create_window(
            18, 264, window=self.barra_menu, anchor="nw"
        ),
        self.contenedor_secciones: self.canvas_fondo.create_window(
            18, 314, window=self.contenedor_secciones, anchor="nw"
        ),
        self.marco_estado: self.canvas_fondo.create_window(
            18, 640, window=self.marco_estado, anchor="nw"
        ),
    }

  def _poblar_lanzar(self, contenedor: ctk.CTkFrame):
    tk.Label(
        contenedor,
        text="PERFILES DE LANZAMIENTO",
        bg=BG_GLASS,
        fg=ACENTO_CIAN,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=18, pady=(12, 2))

    self.lbl_info_config = tk.Label(
        contenedor,
        text="Inicia Series S o Series X, o configura la carpeta de tu juego.",
        bg=BG_GLASS,
        fg=TEXTO_SECUNDARIO,
        font=self.fuente_desc,
        wraplength=880,
        justify="left",
    )
    self.lbl_info_config.pack(anchor="w", padx=18, pady=(0, 10))

    fila = ctk.CTkFrame(contenedor, fg_color="transparent")
    fila.pack(fill="x", padx=18, pady=(0, 14))

    ctk.CTkButton(
        fila,
        text="Series S",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=TEXTO_PRINCIPAL,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=42,
        width=170,
        corner_radius=8,
        command=lambda: self._solicitar_lanzamiento("series-s"),
    ).pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        fila,
        text="Series X",
        fg_color=ACENTO_CIAN_BG,
        hover_color="#1d3852",
        text_color=ACENTO_CIAN,
        border_color=ACENTO_CIAN,
        border_width=1,
        font=self.fuente_boton,
        height=42,
        width=170,
        corner_radius=8,
        command=lambda: self._solicitar_lanzamiento("series-x"),
    ).pack(side="left")

    self.btn_configurar = ctk.CTkButton(
        fila,
        text="Juego",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=ACENTO_CIAN,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=42,
        corner_radius=8,
        command=self._configurar_carpeta_juego,
    )
    self.btn_configurar.pack(side="right")

    tk.Label(
        contenedor,
        text="CALIDAD GRÁFICA",
        bg=BG_GLASS,
        fg=ACENTO_CIAN,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=18, pady=(4, 2))

    tk.Label(
        contenedor,
        text="Aplica una base estándar con Ray Tracing en Bajo y elige el modo de escalado.",
        bg=BG_GLASS,
        fg=TEXTO_SECUNDARIO,
        font=self.fuente_desc,
        wraplength=880,
        justify="left",
    ).pack(anchor="w", padx=18, pady=(0, 8))

    fila_presets = ctk.CTkFrame(contenedor, fg_color="transparent")
    fila_presets.pack(fill="x", padx=18, pady=(0, 14))

    self.botones_calidad.clear()
    for etiqueta, nivel in (
        ("Bajo", "bajo"),
        ("Medio", "medio"),
        ("Alto", "alto"),
        ("Ultra", "ultra"),
    ):
      btn_p = ctk.CTkButton(
          fila_presets,
          text=etiqueta,
          fg_color=BG_GLASS_ELEVADO,
          hover_color="#292447",
          text_color=TEXTO_PRINCIPAL,
          border_color=BORDE_GLASS,
          border_width=1,
          font=self.fuente_boton,
          height=40,
          width=125,
          corner_radius=8,
          command=lambda n=nivel: self._aplicar_preset_graficos(n),
      )
      btn_p.pack(side="left", padx=(0, 10))
      self.botones_calidad[nivel] = btn_p

    tk.Label(
        contenedor,
        text="OPCIONES AVANZADAS",
        bg=BG_GLASS,
        fg=ACENTO_CIAN,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=18, pady=(2, 6))

    fila_selectores = ctk.CTkFrame(contenedor, fg_color="transparent")
    fila_selectores.pack(fill="x", padx=18, pady=(0, 10))

    etiqueta_esc = next(
        (lbl for lbl, val in OPCIONES_ESCALADO if val == self.escalado_actual),
        self.escalado_actual,
    )
    self.btn_escalado = ctk.CTkButton(
        fila_selectores,
        text=f"Escalado: {etiqueta_esc} ▾",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=TEXTO_PRINCIPAL,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=40,
        width=250,
        corner_radius=8,
        command=self._abrir_menu_escalado,
    )
    self.btn_escalado.pack(side="left", padx=(0, 10))

    self.btn_resolucion = ctk.CTkButton(
        fila_selectores,
        text=f"Resolución: {self.resolucion_actual} ▾",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=ACENTO_CIAN,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=40,
        width=225,
        corner_radius=8,
        command=self._abrir_menu_resolucion,
    )
    self.btn_resolucion.pack(side="left", padx=(0, 10))

    self.btn_rt_manual = ctk.CTkButton(
        fila_selectores,
        text=f"Ray Tracing: {self.estado_rt_actual.upper()} ▾",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=TEXTO_SECUNDARIO,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=40,
        width=220,
        corner_radius=8,
        command=self._abrir_menu_rt,
    )
    self.btn_rt_manual.pack(side="left")
    self._refrescar_estilo_rt()

  def _refrescar_estilo_rt(self):
    if not self.btn_rt_manual:
      return
    etiqueta_rt = next(
        (lbl for lbl, val in OPCIONES_RT if val == self.estado_rt_actual),
        self.estado_rt_actual.upper(),
    )
    activo = self.estado_rt_actual != "off"
    self.btn_rt_manual.configure(
        text=f"Ray Tracing: {etiqueta_rt} ▾",
        fg_color=ACENTO_CORAL_BG if activo else BG_GLASS_ELEVADO,
        hover_color="#402230" if activo else "#292447",
        text_color=ACENTO_CORAL if activo else TEXTO_SECUNDARIO,
        border_color=ACENTO_CORAL if activo else BORDE_GLASS,
    )

  def _refrescar_estilo_calidad(self):
    for nivel, btn in self.botones_calidad.items():
      activo = nivel == self.calidad_activa
      btn.configure(
          fg_color=ACENTO_CIAN_BG if activo else BG_GLASS_ELEVADO,
          hover_color="#1d3852" if activo else "#292447",
          text_color=ACENTO_CIAN if activo else TEXTO_PRINCIPAL,
          border_color=ACENTO_CIAN if activo else BORDE_GLASS,
      )

  def _aplicar_preset_graficos(self, nivel: str):
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta:
      self._popup(
          "Carpeta faltante",
          "Selecciona primero la carpeta de Larp.",
          ACENTO_CORAL,
      )
      return

    try:
      archivo_ini, total = aplicar_preset_calidad_larp(ruta, nivel)
      aplicar_ray_tracing_manual(ruta, "bajo")
      self.estado_rt_actual = "bajo"
      self.calidad_activa = nivel
      self._refrescar_estilo_calidad()
      self._refrescar_estilo_rt()
      self._sincronizar_ajustes_ini()
      self._finalizar_progreso(
          f"Preset {nivel.upper()} con RT BAJO aplicado ({total} ajustes) en: {archivo_ini}"
      )
      self._abrir_selector_flotante(
          titulo=f"Escalado para {nivel.upper()}",
          opciones=OPCIONES_ESCALADO,
          valor_actual=self.escalado_actual,
          al_elegir=self._aplicar_escalado_seleccionado,
          acento=ACENTO_CIAN,
      )
    except Exception as exc:
      self._finalizar_progreso("No se pudo aplicar el preset de gráficos.")
      self._popup("Error al aplicar preset", str(exc), ACENTO_CORAL)

  def _abrir_menu_rt(self):
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta:
      self._popup(
          "Carpeta faltante",
          "Selecciona primero la carpeta de Larp.",
          ACENTO_CORAL,
      )
      return

    self._abrir_selector_flotante(
        titulo="Seleccionar Ray Tracing",
        opciones=OPCIONES_RT,
        valor_actual=self.estado_rt_actual,
        al_elegir=self._aplicar_rt_seleccionado,
        acento=ACENTO_CORAL,
    )

  def _aplicar_rt_seleccionado(self, modo: str, etiqueta: str):
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta:
      return

    try:
      archivo_ini, total = aplicar_ray_tracing_manual(ruta, modo)
      self.estado_rt_actual = modo
      self._refrescar_estilo_rt()
      self._finalizar_progreso(
          f"Ray Tracing {etiqueta} ({total} ajustes) en: {archivo_ini}"
      )
    except Exception as exc:
      self._finalizar_progreso("No se pudo cambiar Ray Tracing.")
      self._popup("Error de Ray Tracing", str(exc), ACENTO_CORAL)

  def _abrir_menu_resolucion(self):
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta:
      self._popup(
          "Carpeta faltante",
          "Selecciona primero la carpeta de Larp.",
          ACENTO_CORAL,
      )
      return

    self._abrir_selector_flotante(
        titulo="Seleccionar Resolución",
        opciones=OPCIONES_RESOLUCION,
        valor_actual=self.resolucion_actual,
        al_elegir=self._aplicar_resolucion_seleccionada,
        acento=ACENTO_CIAN,
    )

  def _aplicar_resolucion_seleccionada(self, valor_ini: str, etiqueta: str):
    try:
      archivo_ini = self._guardar_clave_picture_ini("resolution", valor_ini)
      self._sincronizar_ajustes_ini()
      self._finalizar_progreso(
          f"Resolución {etiqueta} guardada en {archivo_ini} (aplica al reiniciar el juego)."
      )
    except Exception as exc:
      self._finalizar_progreso("No se pudo guardar la resolución.")
      self._popup("Error de Resolución", str(exc), ACENTO_CORAL)

  def _abrir_menu_escalado(self):
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta:
      self._popup(
          "Carpeta faltante",
          "Selecciona primero la carpeta de Larp.",
          ACENTO_CORAL,
      )
      return

    self._abrir_selector_flotante(
        titulo="Seleccionar Escalado",
        opciones=OPCIONES_ESCALADO,
        valor_actual=self.escalado_actual,
        al_elegir=self._aplicar_escalado_seleccionado,
        acento=ACENTO_CIAN,
    )

  def _aplicar_escalado_seleccionado(self, valor_ini: str, etiqueta: str):
    try:
      archivo_ini = self._guardar_clave_picture_ini("upscaler_mode", valor_ini)
      self._sincronizar_ajustes_ini()
      self._finalizar_progreso(
          f"Escalado {etiqueta} ({valor_ini}) guardado en {archivo_ini}."
      )
    except Exception as exc:
      self._finalizar_progreso("No se pudo guardar el escalado.")
      self._popup("Error de Escalado", str(exc), ACENTO_CORAL)

  def _configurar_carpeta_juego(self):
    ruta = self._resolver_ruta_larp(self.larp_dir.get(), crear=True)
    if not ruta:
      self._popup(
          "Carpeta faltante",
          "Selecciona primero la carpeta de Larp.",
          ACENTO_CORAL,
      )
      return

    self.larp_dir.set(ruta)
    self._guardar_config()

    carpeta_juego = filedialog.askdirectory(
        title="Selecciona la carpeta donde tienes tu copia del juego"
    )
    if not carpeta_juego:
      return

    try:
      guardar_ruta_juego_larp(ruta, carpeta_juego, log=lambda _: None)
      self._refrescar_estado_config()
      self._finalizar_progreso(
          f"Juego configurado en: {Path(carpeta_juego).resolve()}"
      )
    except Exception as exc:
      self._popup("Error al configurar", str(exc), ACENTO_CORAL)

  def _poblar_actualizador(self, contenedor: ctk.CTkFrame):
    tk.Label(
        contenedor,
        text="ACTUALIZADOR Y VERSIONES",
        bg=BG_GLASS,
        fg=ACENTO_CIAN,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=18, pady=(12, 6))

    banner_version = ctk.CTkFrame(
        contenedor,
        fg_color=BG_GLASS_ELEVADO,
        border_color=BORDE_GLASS,
        border_width=1,
        corner_radius=10,
    )
    banner_version.pack(fill="x", padx=18, pady=(0, 12))

    tk.Label(
        banner_version,
        textvariable=self.version_actual_var,
        bg=BG_GLASS_ELEVADO,
        fg=ACENTO_CIAN,
        font=self.fuente_boton,
    ).pack(anchor="w", padx=14, pady=(8, 2))

    self.lbl_aviso_update = tk.Label(
        banner_version,
        textvariable=self.aviso_update_var,
        bg=BG_GLASS_ELEVADO,
        fg=TEXTO_SECUNDARIO,
        font=self.fuente_desc,
        wraplength=860,
        justify="left",
    )
    self.lbl_aviso_update.pack(anchor="w", padx=14, pady=(0, 8))

    fila_gpu = ctk.CTkFrame(contenedor, fg_color="transparent")
    fila_gpu.pack(anchor="w", padx=18, pady=(0, 12))

    tk.Label(
        fila_gpu,
        text="GPU:",
        bg=BG_GLASS,
        fg=TEXTO_PRINCIPAL,
        font=self.fuente_normal,
    ).pack(side="left", padx=(0, 10))

    self.radio_nvidia = ctk.CTkRadioButton(
        fila_gpu,
        text="NVIDIA",
        variable=self.gpu_var,
        value="NVIDIA",
        text_color=TEXTO_PRINCIPAL,
        fg_color=ACENTO_CIAN,
        hover_color="#82c9e3",
        border_color=ACENTO_CIAN,
        font=self.fuente_boton,
    )
    self.radio_nvidia.pack(side="left", padx=(0, 14))

    self.radio_amd = ctk.CTkRadioButton(
        fila_gpu,
        text="AMD",
        variable=self.gpu_var,
        value="AMD",
        text_color=TEXTO_PRINCIPAL,
        fg_color=ACENTO_CIAN,
        hover_color="#82c9e3",
        border_color=ACENTO_CIAN,
        font=self.fuente_boton,
    )
    self.radio_amd.pack(side="left", padx=(0, 14))

    ctk.CTkButton(
        fila_gpu,
        text="Detectar GPU",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=TEXTO_PRINCIPAL,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=38,
        corner_radius=8,
        command=self._detectar_gpu_inicio,
    ).pack(side="left")

    fila_acciones = ctk.CTkFrame(contenedor, fg_color="transparent")
    fila_acciones.pack(anchor="w", padx=18, pady=(0, 12))

    ctk.CTkButton(
        fila_acciones,
        text="Instalar / Actualizar",
        fg_color=ACENTO_CIAN_BG,
        hover_color="#1d3852",
        text_color=ACENTO_CIAN,
        border_color=ACENTO_CIAN,
        border_width=1,
        font=self.fuente_boton,
        height=42,
        corner_radius=8,
        command=self._ejecutar_actualizacion_auto,
    ).pack(side="left", padx=(0, 12))

    ctk.CTkButton(
        fila_acciones,
        text="Buscar actualizaciones",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=TEXTO_PRINCIPAL,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=42,
        corner_radius=8,
        command=self._comprobar_actualizaciones,
    ).pack(side="left")

  def _poblar_optimizacion(self, contenedor: ctk.CTkFrame):
    tk.Label(
        contenedor,
        text="STREAMLINE (BIN\\STREAMLINE)",
        bg=BG_GLASS,
        fg=ACENTO_CIAN,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=18, pady=(12, 2))

    tk.Label(
        contenedor,
        text="Administra los archivos de Streamline para escalado y rendimiento gráfico.",
        bg=BG_GLASS,
        fg=TEXTO_SECUNDARIO,
        font=self.fuente_desc,
        wraplength=880,
        justify="left",
    ).pack(anchor="w", padx=18, pady=(0, 8))

    fila_sl = ctk.CTkFrame(contenedor, fg_color="transparent")
    fila_sl.pack(anchor="w", padx=18, pady=(0, 12))

    ctk.CTkButton(
        fila_sl,
        text="Verificar",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=TEXTO_PRINCIPAL,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=38,
        corner_radius=8,
        command=lambda: self._ejecutar_tarea(
            "Verificando Streamline...",
            lambda log: verificar_streamline(
                self._resolver_ruta_larp(self.larp_dir.get()), log=log
            ),
        ),
    ).pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        fila_sl,
        text="Instalar",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=ACENTO_CIAN,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=38,
        corner_radius=8,
        command=lambda: self._ejecutar_tarea(
            "Instalando Streamline...",
            lambda log: instalar_streamline(
                self._resolver_ruta_larp(self.larp_dir.get(), crear=True),
                log=log,
            ),
        ),
    ).pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        fila_sl,
        text="Actualizar",
        fg_color=ACENTO_CIAN_BG,
        hover_color="#1d3852",
        text_color=ACENTO_CIAN,
        border_color=ACENTO_CIAN,
        border_width=1,
        font=self.fuente_boton,
        height=38,
        corner_radius=8,
        command=lambda: self._ejecutar_tarea(
            "Actualizando Streamline...",
            lambda log: actualizar_streamline(
                self._resolver_ruta_larp(self.larp_dir.get(), crear=True),
                log=log,
            ),
        ),
    ).pack(side="left")

    tk.Label(
        contenedor,
        text="MFG / FRAME GENERATION",
        bg=BG_GLASS,
        fg=ACENTO_CIAN,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=18, pady=(6, 2))

    tk.Label(
        contenedor,
        text="Verifica, instala o actualiza los componentes de generación de cuadros.",
        bg=BG_GLASS,
        fg=TEXTO_SECUNDARIO,
        font=self.fuente_desc,
        wraplength=880,
        justify="left",
    ).pack(anchor="w", padx=18, pady=(0, 8))

    fila_mfg = ctk.CTkFrame(contenedor, fg_color="transparent")
    fila_mfg.pack(anchor="w", padx=18, pady=(0, 12))

    ctk.CTkButton(
        fila_mfg,
        text="Verificar MFG",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=TEXTO_PRINCIPAL,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=38,
        corner_radius=8,
        command=lambda: self._ejecutar_tarea(
            "Verificando MFG...",
            lambda log: verificar_mfg(
                self._resolver_ruta_larp(self.larp_dir.get()), log=log
            ),
        ),
    ).pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        fila_mfg,
        text="Instalar MFG",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=ACENTO_CIAN,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=38,
        corner_radius=8,
        command=lambda: self._ejecutar_tarea(
            "Instalando MFG...",
            lambda log: instalar_mfg(
                self._resolver_ruta_larp(self.larp_dir.get(), crear=True),
                log=log,
            ),
        ),
    ).pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        fila_mfg,
        text="Actualizar MFG",
        fg_color=ACENTO_CIAN_BG,
        hover_color="#1d3852",
        text_color=ACENTO_CIAN,
        border_color=ACENTO_CIAN,
        border_width=1,
        font=self.fuente_boton,
        height=38,
        corner_radius=8,
        command=lambda: self._ejecutar_tarea(
            "Actualizando MFG...",
            lambda log: actualizar_mfg(
                self._resolver_ruta_larp(self.larp_dir.get(), crear=True),
                log=log,
            ),
        ),
    ).pack(side="left")

  def _poblar_shaders(self, contenedor: ctk.CTkFrame):
    tk.Label(
        contenedor,
        text="CACHÉ DE SHADERS",
        bg=BG_GLASS,
        fg=ACENTO_CIAN,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=18, pady=(14, 4))

    tk.Label(
        contenedor,
        text="Limpia la caché de shaders compilados si notas tirones o artefactos tras cambiar ajustes.",
        bg=BG_GLASS,
        fg=TEXTO_SECUNDARIO,
        font=self.fuente_desc,
        wraplength=880,
        justify="left",
    ).pack(anchor="w", padx=18, pady=(0, 12))

    ctk.CTkButton(
        contenedor,
        text="Limpiar caché de shaders",
        fg_color=ACENTO_CIAN_BG,
        hover_color="#1d3852",
        text_color=ACENTO_CIAN,
        border_color=ACENTO_CIAN,
        border_width=1,
        font=self.fuente_boton,
        height=40,
        corner_radius=8,
        command=lambda: self._ejecutar_tarea(
            "Limpiando caché de shaders...",
            lambda log: limpiar_cache_shaders(
                self._resolver_ruta_larp(self.larp_dir.get()), log=log
            ),
        ),
    ).pack(anchor="w", padx=18)

  def _poblar_partidas(self, contenedor: ctk.CTkFrame):
    tk.Label(
        contenedor,
        text="RESPALDO DE PARTIDAS (SAVES / STORAGE)",
        bg=BG_GLASS,
        fg=ACENTO_CIAN,
        font=self.fuente_seccion,
    ).pack(anchor="w", padx=18, pady=(14, 4))

    tk.Label(
        contenedor,
        text="Copia o restaura tus carpetas de partidas guardadas en una ruta segura.",
        bg=BG_GLASS,
        fg=TEXTO_SECUNDARIO,
        font=self.fuente_desc,
        wraplength=880,
        justify="left",
    ).pack(anchor="w", padx=18, pady=(0, 12))

    fila = ctk.CTkFrame(contenedor, fg_color="transparent")
    fila.pack(anchor="w", padx=18)

    ctk.CTkButton(
        fila,
        text="Elegir carpeta de respaldo...",
        fg_color=BG_GLASS_ELEVADO,
        hover_color="#292447",
        text_color=TEXTO_PRINCIPAL,
        border_color=BORDE_GLASS,
        border_width=1,
        font=self.fuente_boton,
        height=40,
        corner_radius=8,
        command=self._elegir_carpeta_partidas,
    ).pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        fila,
        text="Respaldar partidas",
        fg_color=ACENTO_CIAN_BG,
        hover_color="#1d3852",
        text_color=ACENTO_CIAN,
        border_color=ACENTO_CIAN,
        border_width=1,
        font=self.fuente_boton,
        height=40,
        corner_radius=8,
        command=self._respaldar_partidas,
    ).pack(side="left")

  def _elegir_carpeta_partidas(self):
    carpeta = filedialog.askdirectory(
        title="Selecciona la carpeta para respaldar tus partidas"
    )
    if carpeta:
      self.saves_dir_guardada = str(Path(carpeta).resolve())
      self._guardar_config()
      self._finalizar_progreso(
          f"Carpeta de respaldo guardada: {self.saves_dir_guardada}"
      )

  def _respaldar_partidas(self):
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta:
      self._popup(
          "Carpeta faltante",
          "Selecciona primero la carpeta de Larp.",
          ACENTO_CORAL,
      )
      return
    if not self.saves_dir_guardada:
      self._elegir_carpeta_partidas()
      if not self.saves_dir_guardada:
        return

    destino_base = Path(self.saves_dir_guardada)
    destino_base.mkdir(parents=True, exist_ok=True)
    origen_base = Path(ruta)
    copiadas = 0

    for sub in CARPETAS_PARTIDA:
      src = origen_base / sub
      if src.exists() and src.is_dir():
        dst = destino_base / sub
        shutil.copytree(src, dst, dirs_exist_ok=True)
        copiadas += 1

    self._finalizar_progreso(
        f"Respaldo completado ({copiadas} carpetas) en: {destino_base}"
    )

  def _seleccionar_carpeta(self):
    carpeta = filedialog.askdirectory(title="Selecciona la carpeta de Larp")
    if not carpeta:
      return
    resuelta = self._resolver_ruta_larp(carpeta, crear=False) or str(
        Path(carpeta).resolve()
    )
    self.larp_dir.set(resuelta)
    self._guardar_config()
    self._comprobar_actualizaciones()

  def _sincronizar_stream_budget_auto(self):
    if self.stream_budget_modo == "manual":
      return
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta:
      return
    nombre_gpu, vram_mb = _obtener_info_gpu_sistema(self.gpu_badge_var.get())
    perfil = _leer_perfil_options_ini(ruta)
    valor = _calcular_stream_budget_moderado(nombre_gpu, vram_mb, perfil)
    _escribir_stream_budget_ini(ruta, valor)

  def _ejecutar_tarea(self, mensaje_inicio: str, fn):
    self._iniciar_progreso(mensaje_inicio)

    def _worker():
      try:
        fn(
            lambda msg: self.root.after(
                0, lambda m=msg: self._actualizar_estado_hardware(m)
            )
        )
        self.root.after(0, lambda: self._finalizar_progreso("Listo."))
        self.root.after(0, self._detectar_version_local)
      except Exception as exc:
        self.root.after(
            0, lambda e=exc: self._finalizar_progreso(f"Error: {e}")
        )

    threading.Thread(target=_worker, daemon=True).start()

  def _detectar_gpu_inicio(self):
    def _worker():
      try:
        gpu_sys, _ = _obtener_info_gpu_sistema("")
        gpu_mod = detectar_gpu()
        fuente_gpu = gpu_sys or gpu_mod
        if fuente_gpu:
          marca, etiqueta = _normalizar_gpu(fuente_gpu)

          def _aplicar_gpu():
            self._sincronizando_gpu = True
            try:
              self.gpu_var.set(marca)
              self.gpu_badge_var.set(etiqueta)
            finally:
              self._sincronizando_gpu = False
            self._aplicar_estilo_gpu_activo()
            self._sincronizar_stream_budget_auto()
            self._actualizar_estado_hardware()

          self.root.after(0, _aplicar_gpu)
      except Exception:
        pass

    threading.Thread(target=_worker, daemon=True).start()

  def _comprobar_actualizaciones(self):
    ruta = self._resolver_ruta_larp(self.larp_dir.get()) or str(
        _CARPETA_APP / "Larp"
    )
    self.aviso_update_var.set("Comprobando actualizaciones...")

    def _worker():
      try:
        estado = evaluar_estado_larp(ruta, log=lambda _: None)

        def _aplicar_ui():
          ver_local_texto = (
              self._obtener_version_local_limpia()
              or self.version_actual_var.get()
          )
          ver_local = _extraer_version(ver_local_texto)

          if isinstance(estado, dict):
            raw_update = bool(
                estado.get("hay_actualizacion")
                or estado.get("update_disponible")
                or estado.get("requiere_instalacion")
            )
            detalle = (
                estado.get("mensaje")
                or estado.get("detalle")
                or (
                    "Actualización disponible."
                    if raw_update
                    else "Todo actualizado."
                )
            )
            ver_remota = str(
                estado.get("version_remota")
                or estado.get("version")
                or _extraer_version(detalle)
                or ""
            ).strip()
          else:
            detalle = str(estado or "").strip() or "Estado comprobado."
            raw_update = (
                "actualiz" in detalle.lower()
                or "disponible" in detalle.lower()
            )
            ver_remota = _extraer_version(detalle)

          ver_local_num = _extraer_version(ver_local)
          ver_remota_num = _extraer_version(ver_remota)
          misma_version = bool(
              ver_local_num
              and ver_remota_num
              and ver_local_num == ver_remota_num
          )
          hay_update = raw_update and not misma_version

          if misma_version:
            detalle = (
                f"Carpeta detectada: ya estás en la versión v{ver_local_num}."
            )

          self.aviso_update_var.set(detalle)
          self._establecer_notificacion_update(hay_update, detalle)

        self.root.after(0, _aplicar_ui)
      except Exception as exc:
        self.root.after(
            0,
            lambda e=exc: self.aviso_update_var.set(
                f"No se pudo comprobar: {e}"
            ),
        )

    threading.Thread(target=_worker, daemon=True).start()

  def _ejecutar_actualizacion_auto(self):
    ruta = self._resolver_ruta_larp(self.larp_dir.get(), crear=True)
    if not ruta:
      self._popup(
          "Carpeta faltante",
          "Selecciona primero la carpeta de Larp.",
          ACENTO_CORAL,
      )
      return

    self._guardar_config()
    self._iniciar_progreso("Instalando o actualizando Larp...")

    def _worker():
      try:
        ejecutar_instalacion_o_actualizacion_auto(
            ruta,
            gpu=self.gpu_var.get(),
            log=lambda msg: self.root.after(
                0, lambda m=msg: self._actualizar_estado_hardware(m)
            ),
        )
        self.root.after(
            0, lambda: self._finalizar_progreso("Actualización completada.")
        )
        self.root.after(0, self._detectar_version_local)
        self.root.after(
            0, lambda: self._establecer_notificacion_update(False, "")
        )
      except Exception as exc:
        self.root.after(
            0, lambda e=exc: self._finalizar_progreso(f"Error: {e}")
        )
        self.root.after(
            0,
            lambda e=exc: self._popup(
                "Error de actualización", str(e), ACENTO_CORAL
            ),
        )

    threading.Thread(target=_worker, daemon=True).start()

  def _solicitar_lanzamiento(self, perfil: str):
    ruta = self._resolver_ruta_larp(self.larp_dir.get())
    if not ruta:
      self._popup(
          "Carpeta faltante",
          "Selecciona primero la carpeta de Larp.",
          ACENTO_CORAL,
      )
      return

    if not tiene_game_dir_configurado(ruta):
      self._popup(
          "Juego no configurado",
          "Pulsa primero el botón 'Juego' para indicar dónde está tu copia del juego.",
          ACENTO_CORAL,
      )
      return

    self._guardar_config()
    self._iniciar_progreso(f"Iniciando perfil {perfil.upper()}...")

    def _worker():
      try:
        proceso = lanzar_perfil(
            ruta,
            perfil,
            log=lambda msg: self.root.after(
                0, lambda m=msg: self._actualizar_estado_hardware(m)
            ),
        )
        self.root.after(
            0,
            lambda: self._finalizar_progreso(
                f"Juego lanzado ({perfil.upper()})."
            ),
        )
        if proceso is not None and hasattr(proceso, "poll"):
          self.root.after(0, lambda p=proceso: self._vigilar_cierre_juego(p))
      except Exception as exc:
        self.root.after(
            0, lambda e=exc: self._finalizar_progreso(f"Error al lanzar: {e}")
        )
        self.root.after(
            0,
            lambda e=exc: self._popup(
                "Error al lanzar", str(e), ACENTO_CORAL
            ),
        )

    threading.Thread(target=_worker, daemon=True).start()

  def _vigilar_cierre_juego(self, proceso):
    if self._vigilando_juego:
      return
    self._vigilando_juego = True

    def _esperar():
      try:
        proceso.wait()
      except Exception:
        pass
      finally:
        self._vigilando_juego = False
        self.root.after(
            0, lambda: self._finalizar_progreso("Juego cerrado. Listo.")
        )

    threading.Thread(target=_esperar, daemon=True).start()

  def _iniciar_arranque_automatico(self):
    self._detectar_gpu_inicio()
    self._comprobar_actualizaciones()

  def _al_cerrar_programa(self):
    self._guardar_config()
    self.root.destroy()


def main():
  root = ctk.CTk()
  LarpManagerGUI(root)
  root.mainloop()


if __name__ == "__main__":
  main()