from pathlib import Path
import subprocess

from modulos.actualizador import detectar_carpeta_larp_automatica


def _resolver_base_larp(carpeta_larp: str, log=print) -> Path:
  resuelta = detectar_carpeta_larp_automatica(carpeta_larp, log=log)
  base = Path(resuelta or carpeta_larp).resolve()
  if base.name.lower() != "larp" and not (base / "bin").exists():
    base = base / "Larp"
  return base


def _buscar_script_perfil(base: Path, perfil: str) -> Path | None:
  limpio = perfil.strip().lower()
  candidatos = [
      base / f"{limpio}.cmd",
      base / f"{limpio}.bat",
      base / f"{limpio}.ps1",
      base / "bin" / f"{limpio}.cmd",
      base / "bin" / f"{limpio}.bat",
      base / "bin" / f"{limpio}.ps1",
  ]

  for ruta in candidatos:
    if ruta.exists() and ruta.is_file():
      return ruta

  normalizado = limpio.replace("-", "").replace("_", "")
  for carpeta in (base, base / "bin"):
    if not carpeta.exists():
      continue
    for archivo in carpeta.iterdir():
      if archivo.is_file() and archivo.suffix.lower() in {
          ".cmd",
          ".bat",
          ".ps1",
      }:
        nombre_limpio = archivo.stem.lower().replace("-", "").replace("_", "")
        if normalizado in nombre_limpio:
          return archivo

  return None


def tiene_game_dir_configurado(carpeta_larp: str) -> bool:
  if not carpeta_larp or not carpeta_larp.strip():
    return False
  base = _resolver_base_larp(carpeta_larp, log=lambda _: None)
  return (base / "game-dir.txt").exists() or (
      base / "bin" / "game-dir.txt"
  ).exists()


def guardar_ruta_juego_larp(
    carpeta_larp: str, carpeta_juego: str, log=print
) -> Path:
  if not carpeta_larp or not carpeta_larp.strip():
    raise FileNotFoundError("No se ha configurado la carpeta de Larp.")
  if not carpeta_juego or not carpeta_juego.strip():
    raise FileNotFoundError("No seleccionaste la carpeta del juego.")

  base = _resolver_base_larp(carpeta_larp, log=log)
  base.mkdir(parents=True, exist_ok=True)
  juego_resuelto = str(Path(carpeta_juego.strip()).resolve())

  archivo_raiz = base / "game-dir.txt"
  archivo_raiz.write_text(juego_resuelto + "\n", encoding="utf-8")

  bin_dir = base / "bin"
  if bin_dir.exists():
    (bin_dir / "game-dir.txt").write_text(
        juego_resuelto + "\n", encoding="utf-8"
    )

  log(f"Ruta del juego guardada en game-dir.txt: {juego_resuelto}")
  return archivo_raiz


def lanzar_perfil(carpeta_larp: str, perfil: str, log=print) -> None:
  """Inicia el perfil (series-s o series-x) sin mostrar ventana de consola."""
  if not carpeta_larp or not carpeta_larp.strip():
    raise FileNotFoundError("No se ha configurado la carpeta de Larp.")

  base = _resolver_base_larp(carpeta_larp, log=log)
  if not base.exists():
    raise FileNotFoundError(f"No existe la carpeta de Larp: {base}")

  script = _buscar_script_perfil(base, perfil)
  if not script:
    raise FileNotFoundError(
        f"No se encontró el archivo de lanzamiento para '{perfil}' en {base}."
    )

  log(f"Ejecutando {script.name} en {base}...")

  sin_ventana = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
  startupinfo = subprocess.STARTUPINFO()
  startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
  startupinfo.wShowWindow = subprocess.SW_HIDE

  if script.suffix.lower() == ".ps1":
    cmd = [
        "powershell",
        "-NoProfile",
        "-WindowStyle",
        "Hidden",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script),
    ]
    subprocess.Popen(
        cmd,
        cwd=str(base),
        creationflags=sin_ventana,
        startupinfo=startupinfo,
    )
  else:
    subprocess.Popen(
        ["cmd.exe", "/c", str(script)],
        cwd=str(base),
        creationflags=sin_ventana,
        startupinfo=startupinfo,
    )