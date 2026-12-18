
import json
import urllib.request
from datetime import datetime, timedelta, timezone

# ==========================================
# 1. FILTROS: QUÉ NO QUERÉS QUE APAREZCA
# ==========================================
# Si el nombre del deporte, la liga o el partido contiene alguna de estas palabras, se oculta.
DEPORTES_EXCLUIDOS = [
    # "Basketball",
    # "Tennis",
    "Cricket",
    "Rugby",
    "Darts",
    "Snooker",
    "Golf",
    "Ice Hockey",
    "American Football",
    "Baseball",
    "Motorsport",
]

PALABRAS_EXCLUIDAS = [
    # Ejemplos: si querés sacar ligas juveniles, femenino, amistosos o alguna liga puntual:
    "U19",
    "U20",
    "U21",
    "Sub-20",
    "Friendly",
    "Reserve",
    "Women",
    "Youth",
    # "MLS",
    # "Saudi Pro League",
]

# ==========================================
# 2. REGLAS FIJAS DE CANALES (ARGENTINA)
# ==========================================
# Como las APIs gratuitas no traen el canal local, asignamos por liga o deporte.
REGLAS_CANALES = {
    "Argentinian Primera Division": ["TNT Sports", "ESPN Premium"],
    "Copa Argentina": ["TyC Sports"],
    "Primera Nacional": ["TyC Sports", "TyC Sports Play"],
    "UEFA Champions League": ["ESPN", "Fox Sports", "Disney+"],
    "UEFA Europa League": ["ESPN", "Disney+"],
    "Copa Libertadores": ["Fox Sports", "Telefe", "Disney+"],
    "Copa Sudamericana": ["ESPN", "DSports", "Disney+"],
    "English Premier League": ["ESPN", "Disney+"],
    "Spanish La Liga": ["DSports", "ESPN", "Disney+"],
    "Italian Serie A": ["ESPN", "Disney+"],
    "NBA": ["ESPN 2", "Disney+", "NBA League Pass"],
}

# Si la liga no está en la lista de arriba, pone un genérico según el deporte
CANALES_POR_DEPORTE = {
    "Soccer": ["ESPN", "Disney+"],
    "Basketball": ["ESPN 2", "Disney+"],
    "Tennis": ["ESPN 2", "Disney+"],
}

# Traducción de nombres de deportes al español
TRADUCCION_DEPORTE = {
    "Soccer": "Fútbol",
    "Basketball": "Básquet",
    "Tennis": "Tenis",
    "Volleyball": "Vóley",
    "Handball": "Handball",
}

# Mapeo simple de liga/país para la bandera
def obtener_pais(liga, deporte):
    liga_l = (liga or "").lower()
    if "argentin" in liga_l:
        return "AR"
    if "english" in liga_l or "premier league" in liga_l:
        return "GB"
    if "spanish" in liga_l or "la liga" in liga_l:
        return "ES"
    if "italian" in liga_l or "serie a" in liga_l:
        return "IT"
    if "german" in liga_l or "bundesliga" in liga_l:
        return "DE"
    if "french" in liga_l or "ligue 1" in liga_l:
        return "FR"
    if "brazil" in liga_l or "brasileir" in liga_l:
        return "BR"
    if "nba" in liga_l or "mlb" in liga_l or "nfl" in liga_l:
        return "US"
    if "champions" in liga_l or "europa" in liga_l or "libertadores" in liga_l:
        return "INT"
    return "INT"


def esta_excluido(evento):
    deporte = (evento.get("strSport") or "").lower()
    liga = (evento.get("strLeague") or "").lower()
    titulo = (evento.get("strEvent") or "").lower()
    texto_completo = f"{deporte} {liga} {titulo}"

    if any(d.lower() in deporte for d in DEPORTES_EXCLUIDOS):
        return True
    if any(p.lower() in texto_completo for p in PALABRAS_EXCLUIDAS):
        return True
    return False


def obtener_hora_argentina(fecha_str, hora_str):
    if not fecha_str or not hora_str:
        return "00:00"
    try:
        # TheSportsDB devuelve hora en UTC
        hora_limpia = hora_str[:5]
        dt_utc = datetime.strptime(f"{fecha_str} {hora_limpia}", "%Y-%m-%d %H:%M").replace(
            tzinfo=timezone.utc
        )
        tz_ar = timezone(timedelta(hours=-3))
        dt_ar = dt_utc.astimezone(tz_ar)
        return dt_ar.strftime("%H:%M")
    except Exception:
        return hora_str[:5]


def obtener_canales(liga, deporte):
    if liga in REGLAS_CANALES:
        return REGLAS_CANALES[liga]
    for clave, canales in REGLAS_CANALES.items():
        if clave.lower() in (liga or "").lower():
            return canales
    return CANALES_POR_DEPORTE.get(deporte, ["ESPN", "Disney+"])


def main():
    # Fecha de hoy en Argentina (UTC-3)
    tz_ar = timezone(timedelta(hours=-3))
    hoy = datetime.now(tz_ar).strftime("%Y-%m-%d")

    # Consultamos TheSportsDB (key pública gratuita "3")
    url = f"https://www.thesportsdb.com/api/v1/json/3/eventsday.php?d={hoy}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})

    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    eventos_raw = data.get("events") or []
    agenda = []

    for ev in eventos_raw:
        if esta_excluido(ev):
            continue

        deporte_en = ev.get("strSport") or ""
        liga = ev.get("strLeague") or ""
        titulo = (ev.get("strEvent") or "").strip()
        if not titulo:
            continue

        hora_ar = obtener_hora_argentina(ev.get("dateEvent"), ev.get("strTime"))
        agenda.append({
            "hora": hora_ar,
            "pais": obtener_pais(liga, deporte_en),
            "deporte": TRADUCCION_DEPORTE.get(deporte_en, deporte_en),
            "evento": titulo,
            "canales": obtener_canales(liga, deporte_en),
        })

    # Ordenar por hora de inicio
    agenda.sort(key=lambda x: x["hora"])

    with open("agenda.json", "w", encoding="utf-8") as f:
        json.dump(agenda, f, ensure_ascii=False, indent=2)

    print(f"Listo: se guardaron {len(agenda)} eventos en agenda.json para el {hoy}.")


if __name__ == "__main__":
    main()
