import json
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

from modulos.actualizador import detectar_carpeta_larp_automatica

GITHUB_OWNER = "NVIDIAGameWorks"
GITHUB_REPO = "Streamline"
URL_STREAMLINE_ZIP = ""

ARCHIVOS_STREAMLINE = [
    "sl.interposer.dll",
    "sl.common.dll",
    "sl.dlss.dll",
    "sl.dlss_g.dll",
    "sl.reflex.dll",
    "sl.nis.dll",
    "sl.pcl.dll",
]


def _ruta_streamline(carpeta_larp: str, log=print) -> Path:
  resuelta = detectar_carpeta_larp_automatica(carpeta_larp, log=log)
  base = Path(resuelta or carpeta_larp).resolve()

  if base.name.lower() != "larp" and not (base / "bin").exists():
    base = base / "Larp"

  bin_dir = base / "bin"
  bin_dir.mkdir(parents=True, exist_ok=True)
  return bin_dir / "streamline"


def _obtener_url_streamline(
    owner: str = GITHUB_OWNER, repo: str = GITHUB_REPO, log=print
) -> str:
  api_url = f"https://api.github.com/repos/{owner}/{repo}/releases/latest"
  req = urllib.request.Request(api_url, headers={"User-Agent": "Larp-Manager"})
  with urllib.request.urlopen(req, timeout=20) as resp:
    data = json.loads(resp.read().decode("utf-8"))

  zips = [
      (a.get("name", ""), a.get("browser_download_url", ""))
      for a in data.get("assets", [])
      if a.get("name", "").lower().endswith(".zip")
      and a.get("browser_download_url")
  ]
  if not zips:
    raise RuntimeError("No hay archivo .zip en la última release de Streamline.")

  for nombre, url in zips:
    bajo = nombre.lower()
    if (
        ("x64" in bajo or "win64" in bajo or "windows" in bajo)
        and "aarch64" not in bajo
        and "arm64" not in bajo
    ):
      log(f"Streamline release: {nombre}")
      return url

  nombre, url = zips[0]
  log(f"Streamline release: {nombre}")
  return url


def _descargar_y_copiar_streamline(
    carpeta_larp: str, url_zip: str, accion: str, log=print
) -> int:
  if not url_zip.strip():
    raise ValueError("Falta la URL del .zip de Streamline.")

  destino = _ruta_streamline(carpeta_larp, log=log)
  destino.mkdir(parents=True, exist_ok=True)
  objetivos = {nombre.lower() for nombre in ARCHIVOS_STREAMLINE}

  with tempfile.TemporaryDirectory() as tmp_dir:
    tmp = Path(tmp_dir)
    zip_file = tmp / "streamline.zip"
    extraido = tmp / "extraido"

    urllib.request.urlretrieve(url_zip.strip(), zip_file)
    with zipfile.ZipFile(zip_file, "r") as zf:
      zf.extractall(extraido)

    copiados = 0
    for archivo in extraido.rglob("*"):
      if archivo.is_file() and archivo.name.lower() in objetivos:
        shutil.copy2(archivo, destino / archivo.name)
        copiados += 1

  log(
      f"Streamline ({accion}): {copiados}/{len(ARCHIVOS_STREAMLINE)} archivos"
      f" en {destino}."
  )
  return copiados


def verificar_streamline(carpeta_larp: str, log=print) -> list[str]:
  destino = _ruta_streamline(carpeta_larp, log=log)
  if not destino.exists():
    log(f"Streamline: sin archivos en {destino}.")
    return []
  archivos = [p.name for p in sorted(destino.rglob("*")) if p.is_file()]
  if not archivos:
    log(f"Streamline: sin archivos en {destino}.")
    return []
  log(f"Streamline ({len(archivos)}): {', '.join(archivos)}")
  return archivos


def instalar_streamline(
    carpeta_larp: str, url_fija: str = URL_STREAMLINE_ZIP, log=print
) -> int:
  url = url_fija.strip() or _obtener_url_streamline(log=log)
  return _descargar_y_copiar_streamline(
      carpeta_larp, url, "instalación", log=log
  )


def actualizar_streamline(
    carpeta_larp: str, url_fija: str = URL_STREAMLINE_ZIP, log=print
) -> int:
  url = url_fija.strip() or _obtener_url_streamline(log=log)
  return _descargar_y_copiar_streamline(
      carpeta_larp, url, "actualización", log=log
  )