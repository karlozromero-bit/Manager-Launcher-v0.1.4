import json
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

from modulos.actualizador import detectar_carpeta_larp_automatica

GITHUB_OWNER = "dashdogy"
GITHUB_REPO = "MFG-Unlocker"
URL_MFG_ZIP = ""

ARCHIVO_ORIGEN_DLL = "MFGUnlocker.dll"


def _validar_carpeta_larp(carpeta_larp: str, log=print) -> Path:
  resuelta = detectar_carpeta_larp_automatica(carpeta_larp, log=log)
  base = Path(resuelta or carpeta_larp).resolve()

  if base.name.lower() != "larp" and not (base / "bin").exists():
    base = base / "Larp"

  (base / "bin").mkdir(parents=True, exist_ok=True)
  return base


def _carpeta_mfg(base: Path) -> Path:
  return base / "bin" / "mfg"


def _carpeta_mfg_unlocker(base: Path) -> Path:
  return base / "bin" / "mfg-unlocker"


def _obtener_url_release(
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
      log(f"Release encontrada: {nombre}")
      return url

  nombre, url = zips[0]
  log(f"Release encontrada: {nombre}")
  return url


def _instalar_ambas_carpetas(
    carpeta_larp: str, url_zip: str, accion: str, log=print
) -> int:
  if not url_zip.strip():
    raise ValueError("Falta la URL del .zip.")

  base = _validar_carpeta_larp(carpeta_larp, log=log)
  dir_mfg = _carpeta_mfg(base)
  dir_unlocker = _carpeta_mfg_unlocker(base)
  dir_mfg.mkdir(parents=True, exist_ok=True)
  dir_unlocker.mkdir(parents=True, exist_ok=True)

  objetivo = ARCHIVO_ORIGEN_DLL.lower()

  with tempfile.TemporaryDirectory() as tmp_dir:
    tmp = Path(tmp_dir)
    zip_file = tmp / "mfg_unlocker.zip"
    extraido = tmp / "extraido"

    urllib.request.urlretrieve(url_zip.strip(), zip_file)
    with zipfile.ZipFile(zip_file, "r") as zf:
      zf.extractall(extraido)

    todos = [p.name for p in extraido.rglob("*") if p.is_file()]
    origen = next(
        (
            p
            for p in extraido.rglob("*")
            if p.is_file() and p.name.lower() == objetivo
        ),
        None,
    )

    if not origen:
      log(
          f"No se encontró {ARCHIVO_ORIGEN_DLL} en el .zip."
          f" Archivos: {', '.join(todos) if todos else 'ninguno'}."
      )
      return 0

    shutil.copy2(origen, dir_mfg / "winmm.dll")
    shutil.copy2(origen, dir_unlocker / ARCHIVO_ORIGEN_DLL)

  log(
      f"MFG ({accion}): {ARCHIVO_ORIGEN_DLL} -> bin\\mfg\\winmm.dll y"
      f" bin\\mfg-unlocker\\{ARCHIVO_ORIGEN_DLL}."
  )
  return 2


def verificar_mfg(carpeta_larp: str, log=print) -> list[str]:
  base = _validar_carpeta_larp(carpeta_larp, log=log)
  encontrados = []

  for carpeta in (_carpeta_mfg(base), _carpeta_mfg_unlocker(base)):
    if carpeta.exists():
      for archivo in sorted(carpeta.rglob("*")):
        if archivo.is_file():
          encontrados.append(str(archivo.relative_to(base)))

  if not encontrados:
    log("MFG: no hay archivos en bin\\mfg ni en bin\\mfg-unlocker.")
    return []

  log(f"MFG ({len(encontrados)}): {', '.join(encontrados)}")
  return encontrados


def instalar_mfg(
    carpeta_larp: str, url_fija: str = URL_MFG_ZIP, log=print
) -> int:
  url = url_fija.strip() or _obtener_url_release(log=log)
  return _instalar_ambas_carpetas(carpeta_larp, url, "instalación", log=log)


def actualizar_mfg(
    carpeta_larp: str, url_fija: str = URL_MFG_ZIP, log=print
) -> int:
  url = url_fija.strip() or _obtener_url_release(log=log)
  return _instalar_ambas_carpetas(carpeta_larp, url, "actualización", log=log)