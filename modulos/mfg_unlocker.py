import json
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

GITHUB_OWNER = "dashdogy"
GITHUB_REPO = "MFG-Unlocker"
URL_MFG_UNLOCKER_ZIP = ""

ARCHIVOS_MFG_UNLOCKER = [
    "MFGUnlocker.dll",
]


def _ruta_mfg_unlocker(carpeta_larp: str) -> Path:
  base = Path(carpeta_larp)
  if not base.exists():
    raise FileNotFoundError(f"No existe la carpeta de Larp: {base}")
  return base / "bin" / "mfg-unlocker"


def _obtener_url_mfg_unlocker(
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
    raise RuntimeError(
        "No hay archivo .zip en la última release de MFG-Unlocker."
    )

  for nombre, url in zips:
    bajo = nombre.lower()
    if (
        ("x64" in bajo or "win64" in bajo or "windows" in bajo)
        and "aarch64" not in bajo
        and "arm64" not in bajo
    ):
      log(f"MFG-Unlocker release: {nombre}")
      return url

  nombre, url = zips[0]
  log(f"MFG-Unlocker release: {nombre}")
  return url


def _descargar_y_copiar_mfg_unlocker(
    carpeta_larp: str, url_zip: str, accion: str, log=print
) -> int:
  if not url_zip.strip():
    raise ValueError("Falta la URL del .zip de MFG-Unlocker.")

  destino = _ruta_mfg_unlocker(carpeta_larp)
  destino.mkdir(parents=True, exist_ok=True)
  objetivos = {nombre.lower() for nombre in ARCHIVOS_MFG_UNLOCKER}

  with tempfile.TemporaryDirectory() as tmp_dir:
    tmp = Path(tmp_dir)
    zip_file = tmp / "mfg_unlocker.zip"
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
      f"MFG-Unlocker ({accion}): {copiados}/{len(ARCHIVOS_MFG_UNLOCKER)}"
      f" archivos en {destino}."
  )
  return copiados


def verificar_mfg_unlocker(carpeta_larp: str, log=print) -> list[str]:
  destino = _ruta_mfg_unlocker(carpeta_larp)
  archivos = [p.name for p in sorted(destino.rglob("*")) if p.is_file()]
  if not archivos:
    log(f"MFG-Unlocker: sin archivos en {destino}.")
    return []
  log(f"MFG-Unlocker ({len(archivos)}): {', '.join(archivos)}")
  return archivos


def instalar_mfg_unlocker(
    carpeta_larp: str, url_fija: str = URL_MFG_UNLOCKER_ZIP, log=print
) -> int:
  url = url_fija.strip() or _obtener_url_mfg_unlocker(log=log)
  return _descargar_y_copiar_mfg_unlocker(
      carpeta_larp, url, "instalación", log=log
  )


def actualizar_mfg_unlocker(
    carpeta_larp: str, url_fija: str = URL_MFG_UNLOCKER_ZIP, log=print
) -> int:
  url = url_fija.strip() or _obtener_url_mfg_unlocker(log=log)
  return _descargar_y_copiar_mfg_unlocker(
      carpeta_larp, url, "actualización", log=log
  )