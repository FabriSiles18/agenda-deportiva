import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

API_KEY = os.environ.get("APIFOOTBALL_KEY", "").strip()

# Palabras para ocultar ligas o partidos que no quieras ver
PALABRAS_EXCLUIDAS = [
    "u19", "u20", "u21", "u23", "sub-20", "women", "femenino",
    "reserve", "youth", "amateur", "friendly",
    "league two", "national league", "serie c", "serie d",
    "tercera", "regional", "oberliga", "non league"
]

# Si querés priorizar/filtrar solo ciertos países o ligas, podés dejar esta lista vacía []
# para que entre todo, o agregar nombres en minúscula (ej: "argentina", "spain", "england", "italy", "brazil")
SOLO_PAISES = ["argentina", "spain", "england", "italy", "germany", "france", "brazil", "world", "usa"]
LIGAS_PERMITIDAS = [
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
    "serie a" if False else "brasileirao",
    "copa do brasil",
    "major league soccer",
    "world cup",
    "copa america",
    "euro championship",
]

REGLAS_CANALES = {
    "liga profesional": ["TNT Sports", "ESPN Premium"],
    "primera nacional": ["TyC Sports", "TyC Sports Play"],
    "copa argentina": ["TyC Sports"],
    "libertadores": ["Fox Sports", "Telefe", "Disney+"],
    "sudamericana": ["ESPN", "DSports", "Disney+"],
    "champions league": ["ESPN", "Fox Sports", "Disney+"],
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
    "World": "INT",
}


def obtener_canales(liga):
    liga_l = (liga or "").lower()
    for clave, canales in REGLAS_CANALES.items():
        if clave in liga_l:
            return canales
    return ["ESPN", "Disney+"]


def main():
    if not API_KEY:
        raise ValueError("Falta la variable de entorno APIFOOTBALL_KEY en GitHub Secrets.")

    tz_ar = timezone(timedelta(hours=-3))
    hoy = datetime.now(tz_ar).strftime("%Y-%m-%d")

    url = f"https://v3.football.api-sports.io/fixtures?date={hoy}&timezone=America/Argentina/Buenos_Aires"
    req = urllib.request.Request(
        url,
        headers={
            "x-apisports-key": API_KEY,
            "Accept": "application/json",
        },
    )

    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        print("API errors/results:", data.get("errors"), data.get("results"))

    agenda.sort(key=lambda x: x["hora"])
    if not agenda:
        print("Aviso: no se guardaron eventos; se conserva agenda.json anterior.")
        return

    payload = {
        "fecha": hoy,
        "eventos": agenda,
    }
    with open("agenda.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    
    partidos = data.get("response") or []
    print(f"API-Football devolvió {len(partidos)} partidos en total para {hoy}.")

    agenda = []
    for p in partidos:
        liga_info = p.get("league") or {}
        liga_nombre = liga_info.get("name") or ""
        pais_nombre = liga_info.get("country") or "World"
        liga_l = liga_nombre.lower()
        
        if LIGAS_PERMITIDAS and not any(l in liga_l for l in LIGAS_PERMITIDAS):
            continue

        if SOLO_PAISES and pais_nombre.lower() not in SOLO_PAISES:
            continue

        equipos = p.get("teams") or {}
        local = (equipos.get("home") or {}).get("name") or ""
        visitante = (equipos.get("away") or {}).get("name") or ""
        if not local or not visitante:
            continue

        texto = f"{pais_nombre} {liga_nombre} {local} {visitante}".lower()
        if any(w in texto for w in PALABRAS_EXCLUIDAS):
            continue

        fecha_iso = (p.get("fixture") or {}).get("date") or ""
        hora_ar = "00:00"
        if fecha_iso:
            try:
                dt_ar = datetime.fromisoformat(fecha_iso).astimezone(tz_ar)
                hora_ar = dt_ar.strftime("%H:%M")
            except Exception:
                pass

        agenda.append({
            "hora": hora_ar,
            "pais": MAPA_PAIS.get(pais_nombre, "INT"),
            "deporte": "Fútbol",
            "evento": f"{liga_nombre}: {local} vs {visitante}",
            "canales": obtener_canales(liga_nombre),
        })

    agenda.sort(key=lambda x: x["hora"])
    payload = {
        "fecha": hoy,
        "eventos": agenda,
    }
    with open("agenda.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"Guardados {len(agenda)} eventos filtrados en agenda.json.")


if __name__ == "__main__":
    main()
