import json
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

DEPORTES_EXCLUIDOS = [
    "cricket",
    "rugby",
    "darts",
    "snooker",
    "golf",
    "ice hockey",
    "american football",
    "baseball",
    "motorsport",
]

PALABRAS_EXCLUIDAS = [
    "u19",
    "u20",
    "u21",
    "sub-20",
    "friendly",
    "reserve",
    "women",
    "youth",
]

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

CANALES_POR_DEPORTE = {
    "Soccer": ["ESPN", "Disney+"],
    "Basketball": ["ESPN 2", "Disney+"],
    "Tennis": ["ESPN 2", "Disney+"],
}

TRADUCCION_DEPORTE = {
    "Soccer": "Fútbol",
    "Basketball": "Básquet",
    "Tennis": "Tenis",
    "Volleyball": "Vóley",
    "Handball": "Handball",
}

LIGAS_RESPALDO_IDS = [
    ("4422", "AR"),   # Liga Profesional Argentina
    ("4328", "GB"),   # Premier League
    ("4335", "ES"),   # La Liga
    ("4332", "IT"),   # Serie A
    ("4480", "INT"),  # Champions League
    ("4387", "US"),   # NBA
]


def obtener_pais(liga, pais_default="INT"):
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
    return pais_default


def esta_excluido(evento):
    deporte = (evento.get("strSport") or "").lower()
    liga = (evento.get("strLeague") or "").lower()
    titulo = (evento.get("strEvent") or "").lower()
    texto = f"{deporte} {liga} {titulo}"
    return any(d in deporte for d in DEPORTES_EXCLUIDOS) or any(
        p in texto for p in PALABRAS_EXCLUIDAS
    )


def obtener_hora_argentina(fecha_str, hora_str):
    if not fecha_str or not hora_str:
        return "00:00"
    try:
        hora_limpia = hora_str[:5]
        dt_utc = datetime.strptime(f"{fecha_str} {hora_limpia}", "%Y-%m-%d %H:%M").replace(
            tzinfo=timezone.utc
        )
        return dt_utc.astimezone(timezone(timedelta(hours=-3))).strftime("%H:%M")
    except Exception:
        return hora_str[:5]


def obtener_canales(liga, deporte):
    if liga in REGLAS_CANALES:
        return REGLAS_CANALES[liga]
    for clave, canales in REGLAS_CANALES.items():
        if clave.lower() in (liga or "").lower():
            return canales
    return CANALES_POR_DEPORTE.get(deporte, ["ESPN", "Disney+"])


def fetch_json(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def normalizar_evento(ev, pais_fallback="INT"):
    if esta_excluido(ev):
        return None
    deporte_en = ev.get("strSport") or ""
    liga = ev.get("strLeague") or ""
    titulo = (ev.get("strEvent") or "").strip()
    if not titulo:
        return None
    return {
        "hora": obtener_hora_argentina(ev.get("dateEvent"), ev.get("strTime")),
        "pais": obtener_pais(liga, pais_fallback),
        "deporte": TRADUCCION_DEPORTE.get(deporte_en, deporte_en),
        "evento": titulo,
        "canales": obtener_canales(liga, deporte_en),
    }


def main():
    tz_ar = timezone(timedelta(hours=-3))
    hoy = datetime.now(tz_ar).strftime("%Y-%m-%d")
    agenda = []

    try:
        data = fetch_json(f"https://www.thesportsdb.com/api/v1/json/3/eventsday.php?d={hoy}")
        eventos_raw = data.get("events") or []
        print(f"eventsday ({hoy}): {len(eventos_raw)} eventos crudos")
        for ev in eventos_raw:
            item = normalizar_evento(ev)
            if item:
                agenda.append(item)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        print(f"Aviso en eventsday: {e}")

    if not agenda:
        print("Probando respaldo por ligas para el día de hoy...")
        vistos = set()
        for league_id, pais_fb in LIGAS_RESPALDO_IDS:
            try:
                data = fetch_json(
                    f"https://www.thesportsdb.com/api/v1/json/3/eventsnextleague.php?id={league_id}"
                )
                for ev in data.get("events") or []:
                    if ev.get("dateEvent") != hoy:
                        continue
                    item = normalizar_evento(ev, pais_fb)
                    if item:
                        clave = (item["hora"], item["evento"])
                        if clave not in vistos:
                            vistos.add(clave)
                            agenda.append(item)
            except Exception as e:
                print(f"Liga {league_id} sin respuesta: {e}")

    agenda.sort(key=lambda x: x["hora"])

    with open("agenda.json", "w", encoding="utf-8") as f:
        json.dump(agenda, f, ensure_ascii=False, indent=2)

    print(f"Guardados {len(agenda)} eventos en agenda.json para {hoy}.")


if __name__ == "__main__":
    main()
