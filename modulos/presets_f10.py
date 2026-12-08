from pathlib import Path

PERFILES_INTELIGENTES = {
    "bajo": {
        "directional_shadow_quality": "low",
        "local_shadow_quality": "low",
        "shadow_soft_shadows": "low",
        "shadow_grass_shadows": "low",
        "shadow_alpha_shadow_quality": "low",
        "global_illumination_quality": "low",
        "lighting_quality": "medium",
        "volumetrics_quality": "low",
        "volumetrics_lighting_quality": "low",
        "mirror_quality": "low",
        "reflection_quality": "low",
        "water_quality": "medium",
        "water_lighting_quality": "low",
        "water_simulation_quality": "low",
        "water_surface_wave_sim_quality": "low",
        "water_tessellation_quality": "low",
        "particle_quality": "low",
        "decal_quality": "medium",
        "alpha_transmission": "low",
        "tessellation": "low",
        "fur_display_quality": "low",
        "hair_gpu_memory_budget": "low",
        "hair_simulation_quality": "low",
        "pom_quality": "low",
        "tree_quality": "medium",
        "imposter_quality": "medium",
        "timecycle_quality": "medium",
        "texture_quality": "medium",
        "texture_streaming_quality": "low",
        "people_texture_limit": "medium",
        "people_props_texture_limit": "low",
        "vehicle_texture_limit": "medium",
        "weapon_texture_limit": "high",
        "vehicle_hd_count": "2",
        "vehicle_lod_bias": "0",
        "object_detail_distance": "1",
        "ssro_sample_count": "1",
    },
    "medio": {
        "directional_shadow_quality": "medium",
        "local_shadow_quality": "low",
        "shadow_soft_shadows": "low",
        "shadow_grass_shadows": "low",
        "shadow_alpha_shadow_quality": "medium",
        "global_illumination_quality": "medium",
        "lighting_quality": "high",
        "volumetrics_quality": "low",
        "volumetrics_lighting_quality": "low",
        "mirror_quality": "medium",
        "reflection_quality": "medium",
        "water_quality": "medium",
        "water_lighting_quality": "medium",
        "water_simulation_quality": "low",
        "water_surface_wave_sim_quality": "low",
        "water_tessellation_quality": "low",
        "particle_quality": "medium",
        "decal_quality": "high",
        "alpha_transmission": "medium",
        "tessellation": "medium",
        "fur_display_quality": "medium",
        "hair_gpu_memory_budget": "medium",
        "hair_simulation_quality": "medium",
        "pom_quality": "medium",
        "tree_quality": "high",
        "imposter_quality": "high",
        "timecycle_quality": "high",
        "texture_quality": "high",
        "texture_streaming_quality": "medium",
        "people_texture_limit": "high",
        "people_props_texture_limit": "medium",
        "vehicle_texture_limit": "high",
        "weapon_texture_limit": "high",
        "vehicle_hd_count": "3",
        "vehicle_lod_bias": "0.5",
        "object_detail_distance": "1.5",
        "ssro_sample_count": "2",
    },
    "alto": {
        "directional_shadow_quality": "high",
        "local_shadow_quality": "medium",
        "shadow_soft_shadows": "high",
        "shadow_grass_shadows": "low",
        "shadow_alpha_shadow_quality": "high",
        "global_illumination_quality": "high",
        "lighting_quality": "high",
        "volumetrics_quality": "medium",
        "volumetrics_lighting_quality": "low",
        "mirror_quality": "medium",
        "reflection_quality": "medium",
        "water_quality": "high",
        "water_lighting_quality": "medium",
        "water_simulation_quality": "medium",
        "water_surface_wave_sim_quality": "low",
        "water_tessellation_quality": "medium",
        "particle_quality": "high",
        "decal_quality": "high",
        "alpha_transmission": "medium",
        "tessellation": "high",
        "fur_display_quality": "high",
        "hair_gpu_memory_budget": "medium",
        "hair_simulation_quality": "medium",
        "pom_quality": "high",
        "tree_quality": "high",
        "imposter_quality": "high",
        "timecycle_quality": "high",
        "texture_quality": "high",
        "texture_streaming_quality": "medium",
        "people_texture_limit": "high",
        "people_props_texture_limit": "medium",
        "vehicle_texture_limit": "high",
        "weapon_texture_limit": "high",
        "vehicle_hd_count": "4",
        "vehicle_lod_bias": "0.5",
        "object_detail_distance": "1.5",
        "ssro_sample_count": "2",
    },
    "ultra": {
        "directional_shadow_quality": "high",
        "local_shadow_quality": "high",
        "shadow_soft_shadows": "high",
        "shadow_grass_shadows": "low",
        "shadow_alpha_shadow_quality": "medium",
        "global_illumination_quality": "medium",
        "lighting_quality": "high",
        "volumetrics_quality": "low",
        "volumetrics_lighting_quality": "low",
        "mirror_quality": "medium",
        "reflection_quality": "medium",
        "water_quality": "medium",
        "water_lighting_quality": "medium",
        "water_simulation_quality": "low",
        "water_surface_wave_sim_quality": "low",
        "water_tessellation_quality": "low",
        "particle_quality": "medium",
        "decal_quality": "high",
        "alpha_transmission": "low",
        "tessellation": "medium",
        "fur_display_quality": "medium",
        "hair_gpu_memory_budget": "medium",
        "hair_simulation_quality": "low",
        "pom_quality": "medium",
        "tree_quality": "high",
        "imposter_quality": "medium",
        "timecycle_quality": "high",
        "texture_quality": "high",
        "texture_streaming_quality": "medium",
        "people_texture_limit": "high",
        "people_props_texture_limit": "medium",
        "vehicle_texture_limit": "high",
        "weapon_texture_limit": "high",
        "vehicle_hd_count": "6",
        "vehicle_lod_bias": "1",
        "object_detail_distance": "2",
        "ssro_sample_count": "4",
    },
}

# Mayor nitidez en "bajo" y decreciente hasta "ultra"
NITIDEZ_POR_MODO_Y_PRESET = {
    "ultra performance": {
        "bajo": "0.9",
        "medio": "0.75",
        "alto": "0.55",
        "ultra": "0.35",
    },
    "performance": {
        "bajo": "0.8",
        "medio": "0.65",
        "alto": "0.45",
        "ultra": "0.25",
    },
    "balanced": {
        "bajo": "0.7",
        "medio": "0.55",
        "alto": "0.35",
        "ultra": "0.2",
    },
    "quality": {
        "bajo": "0.6",
        "medio": "0.45",
        "alto": "0.25",
        "ultra": "0.15",
    },
    "ultra quality": {
        "bajo": "0.5",
        "medio": "0.35",
        "alto": "0.2",
        "ultra": "0.1",
    },
    "native": {
        "bajo": "0.4",
        "medio": "0.25",
        "alto": "0.15",
        "ultra": "0.1",
    },
}

MODOS_RT_MANUAL = {
    "off": ("off", "low"),
    "bajo": ("on", "low"),
    "medio": ("on", "medium"),
    "alto": ("on", "high"),
    "ultra": ("on", "ultra"),
}

CLAVES_RT_TOGGLE = ("rt_lod_light_shadows", "rt_dynamic_shadows")
CLAVES_RT_CALIDAD = (
    "rt_directional_shadows",
    "rt_local_shadows",
    "bvh_quality",
)


def localizar_settings_ini_usuario(ruta_larp: str) -> Path | None:
  if not ruta_larp:
    return None

  carpeta_data = Path(ruta_larp) / "data"
  if not carpeta_data.exists() or not carpeta_data.is_dir():
    return None

  candidatos_numericos: list[Path] = []
  otros_candidatos: list[Path] = []

  for sub in carpeta_data.iterdir():
    if not sub.is_dir():
      continue
    ini = sub / "settings.ini"
    if ini.exists() and ini.is_file():
      if sub.name.isdigit():
        candidatos_numericos.append(ini)
      else:
        otros_candidatos.append(ini)

  pool = candidatos_numericos or otros_candidatos
  if not pool:
    return None

  pool.sort(key=lambda p: p.stat().st_mtime, reverse=True)
  return pool[0]


def _calcular_nitidez(modo_escalador: str, preset: str) -> str | None:
  modo = modo_escalador.strip().lower()
  tabla = NITIDEZ_POR_MODO_Y_PRESET.get(modo)
  if not tabla:
    return None
  return tabla.get(preset)


def aplicar_preset_calidad_larp(ruta_larp: str, preset_es: str) -> tuple[Path, int]:
  """Aplica preset sin tocar resolution ni upscaler_mode ni RT; nitidez decreciente de bajo a ultra."""
  clave_preset = preset_es.strip().lower()
  if clave_preset not in PERFILES_INTELIGENTES:
    raise ValueError(f"Preset no válido: {preset_es}")

  mapa_valores = PERFILES_INTELIGENTES[clave_preset]
  archivo_ini = localizar_settings_ini_usuario(ruta_larp)
  if archivo_ini is None:
    raise FileNotFoundError(
        "No se encontró settings.ini dentro de \\Larp\\data\\<NUMEROS>\\."
    )

  lineas = archivo_ini.read_text(encoding="utf-8", errors="ignore").splitlines()

  modo_actual = "default"
  for linea in lineas:
    limpia = linea.strip()
    if (
        not limpia
        or limpia.startswith(";")
        or limpia.startswith("#")
        or limpia.startswith("[")
        or "=" not in linea
    ):
      continue
    clave, valor = linea.split("=", 1)
    if clave.strip() == "upscaler_mode":
      modo_actual = valor.strip().lower()
      break

  nitidez_objetivo = _calcular_nitidez(modo_actual, clave_preset)
  modificadas = 0
  salida: list[str] = []

  for linea in lineas:
    limpia = linea.strip()
    if (
        not limpia
        or limpia.startswith(";")
        or limpia.startswith("#")
        or limpia.startswith("[")
        or "=" not in linea
    ):
      salida.append(linea)
      continue

    clave, _ = linea.split("=", 1)
    nombre_clave = clave.strip()

    if nombre_clave in ("resolution", "upscaler_mode"):
      salida.append(linea)
    elif nombre_clave in mapa_valores:
      salida.append(f"{nombre_clave} = {mapa_valores[nombre_clave]}")
      modificadas += 1
    elif nombre_clave == "upscaler_sharpening" and nitidez_objetivo is not None:
      salida.append(f"upscaler_sharpening = {nitidez_objetivo}")
      modificadas += 1
    else:
      salida.append(linea)

  archivo_ini.write_text("\n".join(salida) + "\n", encoding="utf-8")
  return archivo_ini, modificadas


def aplicar_ray_tracing_manual(ruta_larp: str, modo: str) -> tuple[Path, int]:
  """Activa o ajusta Ray Tracing manualmente en <Larp>/data/<NUMEROS>/settings.ini."""
  clave_modo = modo.strip().lower()
  if clave_modo not in MODOS_RT_MANUAL:
    raise ValueError(f"Modo de Ray Tracing no válido: {modo}")

  valor_toggle, valor_calidad = MODOS_RT_MANUAL[clave_modo]
  archivo_ini = localizar_settings_ini_usuario(ruta_larp)
  if archivo_ini is None:
    raise FileNotFoundError(
        "No se encontró settings.ini dentro de \\Larp\\data\\<NUMEROS>\\."
    )

  lineas = archivo_ini.read_text(encoding="utf-8", errors="ignore").splitlines()
  modificadas = 0
  salida: list[str] = []

  for linea in lineas:
    limpia = linea.strip()
    if (
        not limpia
        or limpia.startswith(";")
        or limpia.startswith("#")
        or limpia.startswith("[")
        or "=" not in linea
    ):
      salida.append(linea)
      continue

    clave, _ = linea.split("=", 1)
    nombre_clave = clave.strip()

    if nombre_clave in CLAVES_RT_TOGGLE:
      salida.append(f"{nombre_clave} = {valor_toggle}")
      modificadas += 1
    elif nombre_clave in CLAVES_RT_CALIDAD:
      salida.append(f"{nombre_clave} = {valor_calidad}")
      modificadas += 1
    else:
      salida.append(linea)

  archivo_ini.write_text("\n".join(salida) + "\n", encoding="utf-8")
  return archivo_ini, modificadas