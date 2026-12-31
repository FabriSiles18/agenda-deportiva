import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

APIFOOTBALL_KEY = os.environ.get("APIFOOTBALL_KEY", "").strip()
FOOTBALL_DATA_KEY = os.environ.get("FOOTBALL_DATA_KEY", "").strip()

LIGAS_RELEVANTES = [
    "liga profesional",
    "copa de la liga",
    "primera nacional",
    "copa argentina",
    "copa libertadores",
    "copa sudamericana",
    "recopa sudamericana",
    "uefa champions league",
    "uefa europa league",
    "uefa conference league",
    "premier league",
    "fa cup",
    "efl cup",
    "la liga",
    "copa del rey",
    "serie a",
    "coppa italia",
    "bundesliga",
    "dfb pokal",
    "ligue 1",
    "coupe de france",
    "brasileirao",
    "copa do brasil",
    "major league soccer",
    "world cup",
    "copa america",
]

PALABRAS_EXCLUIDAS_EXTRA = [
    "u17", "u18", "u19", "u20", "u21", "u23", "sub-20", "women", "femenino",
    "reserve", "youth", "amateur", "friendly", "amistoso",
    "primera c", "primera d", "promocional", "regional", "segunda",
]

PALABRAS_EXCLUIDAS = PALABRAS_EXCLUIDAS_EXTRA

def es_partido_relevante(pais: str, liga: str, local: str, visitante: str) -> bool:
    texto = f"{pais} {liga} {local} {visitante}".lower()
    if any(w in texto for w in PALABRAS_EXCLUIDAS_EXTRA):
        return False
    liga_l = (liga or "").lower()
    return any(l in liga_l for l in LIGAS_RELEVANTES)

REGLAS_CANALES = {
    "liga profesional": ["TNT Sports", "ESPN Premium"],
    "primera nacional": ["TyC Sports", "TyC Sports Play"],
    "copa argentina": ["TyC Sports"],
    "libertadores": ["Fox Sports", "Telefe", "Disney+"],
    "sudamericana": ["ESPN", "DSports", "Disney+"],
    "champions": ["ESPN", "Fox Sports", "Disney+"],
    "europa league": ["ESPN", "Disney+"],
    "premier league": ["ESPN", "Disney+"],
    "la liga": ["DSports", "ESPN", "Disney+"],
    "serie a": ["ESPN", "Disney+"],
    "bundesliga": ["ESPN", "Disney+"],
    "ligue 1": ["ESPN", "Disney+"],
}

MAPA_PAIS = {
    "Argentina": "AR",
    "Spain": "ES",
    "England": "GB",
    "Italy": "IT",
    "Germany": "DE",
    "France": "FR",
    "Brazil": "BR",
    "USA": "US",
    "United States": "US",
    "World": "INT",
}


def obtener_canales(liga: str) -> list[str]:
    liga_l = (liga or "").lower()
    for clave, canales in REGLAS_CANALES.items():
        if clave in liga_l:
            return canales
    return ["ESPN", "Disney+"]


def es_excluido(texto: str) -> bool:
    t = texto.lower()
    return any(w in t for w in PALABRAS_EXCLUIDAS)


def http_get_json(url: str, headers: dict[str, str]) -> dict:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_football_data(hoy: str, tz_ar: timezone) -> list[dict]:
    if not FOOTBALL_DATA_KEY:
        raise RuntimeError("Sin FOOTBALL_DATA_KEY")
    url = f"https://api.football-data.org/v4/matches?dateFrom={hoy}&dateTo={hoy}"
    data = http_get_json(url, {"X-Auth-Token": FOOTBALL_DATA_KEY, "Accept": "application/json"})
    matches = data.get("matches") or []
    eventos = []
    for m in matches:
        comp = (m.get("competition") or {}).get("name") or ""
        area = (m.get("area") or {}).get("name") or "World"
        home = (m.get("homeTeam") or {}).get("shortName") or (m.get("homeTeam") or {}).get("name") or ""
        away = (m.get("awayTeam") or {}).get("shortName") or (m.get("awayTeam") or {}).get("name") or ""
        if not home or not away or es_excluido(f"{area} {comp} {home} {away}"):
            continue
        utc_str = m.get("utcDate") or ""
        hora_ar = "00:00"
        if utc_str:
            dt_ar = datetime.fromisoformat(utc_str.replace("Z", "+00:00")).astimezone(tz_ar)
            hora_ar = dt_ar.strftime("%H:%M")
        eventos.append({
            "hora": hora_ar,
            "pais": MAPA_PAIS.get(area, "INT"),
            "deporte": "Fútbol",
            "evento": f"{comp}: {home} vs {away}",
            "canales": obtener_canales(comp),
        })
    return eventos


def fetch_api_football(hoy: str, tz_ar: timezone) -> list[dict]:
    if not APIFOOTBALL_KEY:
        raise RuntimeError("Sin APIFOOTBALL_KEY")
    url = f"https://v3.football.api-sports.io/fixtures?date={hoy}&timezone=America/Argentina/Buenos_Aires"
    data = http_get_json(url, {"x-apisports-key": APIFOOTBALL_KEY, "Accept": "application/json"})
    if data.get("errors"):
        raise RuntimeError(f"API errors: {data.get('errors')}")
    eventos = []
    for p in data.get("response") or []:
        liga_info = p.get("league") or {}
        liga_nombre = liga_info.get("name") or ""
        pais_nombre = liga_info.get("country") or "World"
        equipos = p.get("teams") or {}
        local = (equipos.get("home") or {}).get("name") or ""
        visitante = (equipos.get("away") or {}).get("name") or ""
        if not local or not visitante or es_excluido(f"{pais_nombre} {liga_nombre} {local} {visitante}"):
            continue
        fecha_iso = (p.get("fixture") or {}).get("date") or ""
        hora_ar = "00:00"
        if fecha_iso:
            hora_ar = datetime.fromisoformat(fecha_iso).astimezone(tz_ar).strftime("%H:%M")
        eventos.append({
            "hora": hora_ar,
            "pais": MAPA_PAIS.get(pais_nombre, "INT"),
            "deporte": "Fútbol",
            "evento": f"{liga_nombre}: {local} vs {visitante}",
            "canales": obtener_canales(liga_nombre),
        })
    return eventos


def fetch_thesportsdb(hoy: str, tz_ar: timezone) -> list[dict]:
    url = f"https://www.thesportsdb.com/api/v1/json/3/eventsday.php?d={hoy}&s=Soccer"
    data = http_get_json(url, {"Accept": "application/json"})
    eventos = []
    for ev in data.get("events") or []:
        liga = ev.get("strLeague") or ""
        local = ev.get("strHomeTeam") or ""
        visitante = ev.get("strAwayTeam") or ""
        pais = ev.get("strCountry") or "World"
        if not local or not visitante or es_excluido(f"{pais} {liga} {local} {visitante}"):
            continue
        hora_ar = (ev.get("strTime") or "00:00")[:5]
        eventos.append({
            "hora": hora_ar,
            "pais": MAPA_PAIS.get(pais, "INT"),
            "deporte": "Fútbol",
            "evento": f"{liga}: {local} vs {visitante}",
            "canales": obtener_canales(liga),
        })
    return eventos


def main() -> None:
    tz_ar = timezone(timedelta(hours=-3))
    hoy = datetime.now(tz_ar).strftime("%Y-%m-%d")

    proveedores = [
        ("football_data", fetch_football_data),
        ("api_football", fetch_api_football),
        ("thesportsdb", fetch_thesportsdb),
    ]

    agenda: list[dict] = []
    fuente_usada = None

    for nombre, fn in proveedores:
        try:
            eventos = fn(hoy, tz_ar)
            if eventos:
                agenda = eventos
                fuente_usada = nombre
                print(f"[{nombre}] {len(eventos)} eventos para {hoy}.")
                break
            print(f"[{nombre}] 0 eventos para {hoy}, probando siguiente fuente.")
        except Exception as e:
            print(f"[{nombre}] Aviso: {e}")

    if not agenda:
        print("Todas las fuentes fallaron o devolvieron 0; se conserva agenda.json anterior.")
        return

    agenda.sort(key=lambda x: x["hora"])
    payload = {
        "fecha": hoy,
        "fuente": fuente_usada,
        "eventos": agenda,
    }
    with open("agenda.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"Guardados {len(agenda)} eventos en agenda.json desde {fuente_usada}.")


if __name__ == "__main__":
    main()
