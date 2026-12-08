import json
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

GITHUB_OWNER = "larpcity"
GITHUB_REPO = "larp"

LINEA_ANCLA = "$env:LARP_FSR_PATH = Join-Path $bin 'fsr'"
LINEA_STREAMLINE = "$env:LARP_STREAMLINE_PATH = Join-Path $bin 'streamline'"

RUTAS_TIPICAS_LARP = [
    Path.home() / "Desktop" / "Larp",
    Path.home() / "Escritorio" / "Larp",
    Path.home() / "Documents" / "Larp",
    Path.home() / "Documentos" / "Larp",
    Path.home() / "OneDrive" / "Desktop" / "Larp",
    Path.home() / "OneDrive" / "Escritorio" / "Larp",
    Path.home() / "OneDrive" / "Documents" / "Larp",
    Path.home() / "OneDrive" / "Documentos" / "Larp",
    Path("C:/Games/Larp"),
    Path("D:/Games/Larp"),
]

MARCADORES_LARP = ("bin", "series-s.cmd", "series-x.cmd", "configure.cmd")


def _es_carpeta_larp(ruta: Path) -> bool:
  if not ruta.exists() or not ruta.is_dir():
    return False
  return any((ruta / m).exists() for m in MARCADORES_LARP)


def detectar_carpeta_larp_automatica(ruta_inicial: str = "", log=print) -> str:
  """Busca automáticamente la carpeta Larp o normaliza la ruta elegida."""
  candidatas: list[Path] = []

  if ruta_inicial.strip():
    base = Path(ruta_inicial.strip())
    candidatas.append(base)
    candidatas.append(base / "Larp")

  candidatas.extend(RUTAS_TIPICAS_LARP)

  for cand in candidatas:
    if _es_carpeta_larp(cand):
      resuelta = str(cand.resolve())
      log(f"Carpeta Larp detectada: {resuelta}")
      return resuelta

  if ruta_inicial.strip():
    base = Path(ruta_inicial.strip())
    destino = base if base.name.lower() == "larp" else (base / "Larp")
    resuelta = str(destino.resolve())
    log(f"Se usará carpeta de destino: {resuelta}")
    return resuelta

  return ""


def detectar_gpu(log=print) -> dict:
  """Detecta automáticamente la GPU principal en Windows (NVIDIA o AMD)."""
  nombres = []
  try:
    cmd = [
        "powershell",
        "-NoProfile",
        "-Command",
        (
            "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty"
            " Name"
        ),
    ]
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    out = subprocess.check_output(
        cmd,
        text=True,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
    )
    nombres = [line.strip() for line in out.splitlines() if line.strip()]
  except Exception:
    pass

  texto_unido = " | ".join(nombres).lower()
  if "nvidia" in texto_unido or "geforce" in texto_unido or "rtx" in texto_unido:
    marca = "NVIDIA"
  elif "amd" in texto_unido or "radeon" in texto_unido or "rx " in texto_unido:
    marca = "AMD"
  else:
    marca = "DESCONOCIDA"

  info = {"marca": marca, "dispositivos": nombres}
  log(f"GPU detectada: {marca}")
  return info


def consultar_release_larp(log=print) -> dict:
  """Consulta la última release de larpcity/larp en GitHub."""
  api_url = (
      f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
  )
  req = urllib.request.Request(api_url, headers={"User-Agent": "Larp-Manager"})
  with urllib.request.urlopen(req, timeout=20) as resp:
    data = json.loads(resp.read().decode("utf-8"))

  tag = (data.get("tag_name") or data.get("name") or "").strip()
  assets = [
      {
          "name": a.get("name", ""),
          "url": a.get("browser_download_url", ""),
      }
      for a in data.get("assets", [])
      if a.get("name", "").lower().endswith(".zip")
      and a.get("browser_download_url")
  ]
  if not assets:
    raise RuntimeError(
        "No se encontraron archivos .zip en la última release de larpcity/larp."
    )

  log(f"Última versión en GitHub: {tag or 'sin etiqueta'}")
  return {"tag": tag, "assets": assets}


def evaluar_estado_larp(carpeta_larp: str, log=print) -> dict:
  """Distingue si la carpeta está vacía (instalar) o ya tiene archivos (actualizar)."""
  ruta_resuelta = detectar_carpeta_larp_automatica(carpeta_larp, log=log)
  base = Path(ruta_resuelta or carpeta_larp)
  tiene_archivos = base.exists() and (
      _es_carpeta_larp(base) or any(p.is_file() for p in base.iterdir())
  )

  release = consultar_release_larp(log=log)
  tag_remoto = release["tag"]

  if not tiene_archivos:
    modo = "INSTALAR"
    mensaje = f"Instalación inicial lista ({tag_remoto})."
  else:
    modo = "ACTUALIZAR"
    mensaje = f"Carpeta detectada: actualización disponible ({tag_remoto})."

  log(mensaje)
  return {
      "modo": modo,
      "version_remota": tag_remoto,
      "mensaje": mensaje,
      "assets": release["assets"],
      "carpeta_resuelta": str(base),
  }


def seleccionar_zip_adecuado(
    assets: list[dict], modo: str, marca_gpu: str, log=print
) -> dict:
  """Elige el .zip adecuado según instalación o actualización y GPU."""
  es_update = modo == "ACTUALIZAR"
  es_amd = marca_gpu.upper() == "AMD"

  def puntuar(nombre: str) -> int:
    b = nombre.lower()
    puntaje = 0
    if es_update:
      puntaje += 10 if ("update" in b or "-update" in b) else -10
    else:
      puntaje += 10 if ("update" not in b and "-update" not in b) else -5

    if es_amd:
      puntaje += 8 if ("amd" in b) else -3
    else:
      puntaje += 8 if ("amd" not in b) else -8

    if "windows" in b or "win64" in b or "x64" in b:
      puntaje += 3
    return puntaje

  elegido = sorted(assets, key=lambda x: puntuar(x["name"]), reverse=True)[0]
  log(f"Paquete elegido: {elegido['name']}")
  return elegido


def _extraer_zip_en_larp(zip_local: Path, base_larp: Path) -> None:
  """Extrae el zip evitando subcarpeta Larp\\Larp y borrando INSTALL-UPDATE.txt."""
  with tempfile.TemporaryDirectory() as extract_tmp:
    tmp_dir = Path(extract_tmp)
    with zipfile.ZipFile(zip_local, "r") as zf:
      zf.extractall(tmp_dir)

    items = list(tmp_dir.iterdir())
    origen = tmp_dir
    if (
        len(items) == 1
        and items[0].is_dir()
        and items[0].name.lower() == "larp"
    ):
      origen = items[0]

    for item in origen.rglob("*"):
      rel = item.relative_to(origen)
      if rel.name.lower() == "install-update.txt":
        continue
      destino = base_larp / rel
      if item.is_dir():
        destino.mkdir(parents=True, exist_ok=True)
      else:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(item.read_bytes())

  archivo_txt = base_larp / "INSTALL-UPDATE.txt"
  if archivo_txt.exists():
    archivo_txt.unlink()


def asegurar_streamline_en_launch_ps1(carpeta_larp: str, log=print) -> bool:
  ps1 = Path(carpeta_larp) / "bin" / "launch.ps1"
  if not ps1.exists():
    return False

  texto = ps1.read_text(encoding="utf-8", errors="ignore")
  if LINEA_STREAMLINE in texto:
    return True

  lineas = texto.splitlines()
  nuevas = []
  insertado = False
  for linea in lineas:
    nuevas.append(linea)
    if not insertado and LINEA_ANCLA in linea:
      nuevas.append(LINEA_STREAMLINE)
      insertado = True
  if not insertado:
    nuevas.append(LINEA_STREAMLINE)

  ps1.write_text("\n".join(nuevas) + "\n", encoding="utf-8")
  log("Streamline restaurado en bin\\launch.ps1.")
  return True


def ejecutar_instalacion_o_actualizacion_auto(
    carpeta_larp: str,
    marca_gpu: str | None = None,
    log=print,
) -> dict:
  """Descarga y aplica instalación o actualización sin crear respaldos extra."""
  ruta_resuelta = detectar_carpeta_larp_automatica(carpeta_larp, log=log)
  base = Path(ruta_resuelta or carpeta_larp)
  base.mkdir(parents=True, exist_ok=True)

  gpu = (
      marca_gpu
      if marca_gpu in ("NVIDIA", "AMD")
      else detectar_gpu(log=log)["marca"]
  )
  estado = evaluar_estado_larp(str(base), log=log)
  modo = estado["modo"]
  asset = seleccionar_zip_adecuado(estado["assets"], modo, gpu, log=log)

  with tempfile.TemporaryDirectory() as tmp_dir:
    zip_local = Path(tmp_dir) / "paquete.zip"
    log(f"Descargando {asset['name']}...")
    urllib.request.urlretrieve(asset["url"], zip_local)
    _extraer_zip_en_larp(zip_local, base)

  if modo == "ACTUALIZAR":
    asegurar_streamline_en_launch_ps1(str(base), log=log)

  return {
      **estado,
      "modo_aplicado": modo,
      "archivo": asset["name"],
      "carpeta_resuelta": str(base),
  }


def limpiar_cache_shaders(carpeta_larp: str, log=print) -> int:
  """Limpia archivos/carpetas de caché de shaders dentro de Larp."""
  ruta_resuelta = detectar_carpeta_larp_automatica(carpeta_larp, log=log)
  base = Path(ruta_resuelta or carpeta_larp)
  if not base.exists():
    raise FileNotFoundError(f"No existe la carpeta de Larp: {base}")

  nombres_cache = {
      "shadercache",
      "shader_cache",
      "dxvk_cache",
      "vk_cache",
      "gpucache",
  }
  eliminados = 0

  for ruta in list(base.rglob("*")):
    if not ruta.exists():
      continue
    nombre = ruta.name.lower()
    if (
        ruta.is_dir()
        and (nombre in nombres_cache or ("shader" in nombre and "cache" in nombre))
    ) or (ruta.is_file() and ruta.suffix.lower() in {".cache", ".dxbc", ".spv"}):
      try:
        if ruta.is_dir():
          for sub in sorted(ruta.rglob("*"), reverse=True):
            if sub.is_file() or sub.is_symlink():
              sub.unlink(missing_ok=True)
            elif sub.is_dir():
              sub.rmdir()
          ruta.rmdir()
        else:
          ruta.unlink(missing_ok=True)
        eliminados += 1
      except Exception as exc:
        log(f"No se pudo eliminar {ruta.name}: {exc}")

  return eliminados