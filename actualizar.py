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
    "primera división": ["TNT Sports", "ESPN Premium"],
    "argentina": ["TNT Sports", "ESPN Premium"],
    "copa argentina": ["TyC Sports"],
    "champions league": ["ESPN", "Fox Sports", "Disney+"],
    "europa league": ["ESPN", "Disney+"],
    "libertadores": ["Fox Sports", "Telefe", "Disney+"],
    "sudamericana": ["ESPN", "DSports", "Disney+"],
    "premier league": ["ESPN", "Disney+"],
    "la liga": ["DSports", "ESPN", "Disney+"],
    "serie a": ["ESPN", "Disney+"],
    "bundesliga": ["ESPN", "Disney+"],
    "ligue 1": ["ESPN", "Disney+"],
    "nba": ["ESPN 2", "Disney+", "NBA League Pass"],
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

FUENTES_ESPN = [
    ("soccer", "arg.1", "Soccer", "AR"),
    ("soccer", "conmebol.libertadores", "Soccer", "INT"),
    ("soccer", "conmebol.sudamericana", "Soccer", "INT"),
    ("soccer", "uefa.champions", "Soccer", "INT"),
    ("soccer", "uefa.europa", "Soccer", "INT"),
    ("soccer", "eng.1", "Soccer", "GB"),
    ("soccer", "esp.1", "Soccer", "ES"),
    ("soccer", "ita.1", "Soccer", "IT"),
    ("soccer", "ger.1", "Soccer", "DE"),
    ("soccer", "fra.1", "Soccer", "FR"),
    ("basketball", "nba", "Basketball", "US"),
]


def obtener_pais(liga, pais_default="INT"):
    liga_l = (liga or "").lower()
    if "argentin" in liga_l or "liga profesional" in liga_l:
        return "AR"
    if "english" in liga_l or "premier" in liga_l:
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
    return pais_default


def esta_excluido(deporte, liga, titulo):
    texto = f"{deporte} {liga} {titulo}".lower()
    if any(d in deporte.lower() for d in DEPORTES_EXCLUIDOS):
        return True
    return any(p in texto for p in PALABRAS_EXCLUIDAS)


def obtener_canales(liga, deporte):
    liga_l = (liga or "").lower()
    for clave, canales in REGLAS_CANALES.items():
        if clave in liga_l:
            return canales
    return CANALES_POR_DEPORTE.get(deporte, ["ESPN", "Disney+"])


def fetch_json(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def cargar_agenda_previa():
    try:
        with open("agenda.json", "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def obtener_espn_scoreboard(deporte_path, liga_path, deporte_nombre, pais_fb, hoy_ar):
    url = f"https://site.api.espn.com/apis/site/v2/sports/{deporte_path}/{liga_path}/scoreboard"
    data = fetch_json(url)
    liga = ((data.get("leagues") or [{}])[0]).get("name") or liga_path
    tz_ar = timezone(timedelta(hours=-3))
    eventos = []

    for ev in data.get("events") or []:
        titulo = (ev.get("name") or ev.get("shortName") or "").strip()
        if not titulo or esta_excluido(deporte_nombre, liga, titulo):
            continue

        fecha_iso = ev.get("date") or ""
        hora_ar = "00:00"
        fecha_ar = hoy_ar
        if fecha_iso:
            try:
                dt_ar = datetime.fromisoformat(fecha_iso.replace("Z", "+00:00")).astimezone(tz_ar)
                fecha_ar = dt_ar.strftime("%Y-%m-%d")
                hora_ar = dt_ar.strftime("%H:%M")
            except Exception:
                pass

        if fecha_ar != hoy_ar:
            continue

        eventos.append({
            "hora": hora_ar,
            "pais": obtener_pais(liga, pais_fb),
            "deporte": TRADUCCION_DEPORTE.get(deporte_nombre, deporte_nombre),
            "evento": titulo,
            "canales": obtener_canales(liga, deporte_nombre),
        })
    return eventos


def main():
    tz_ar = timezone(timedelta(hours=-3))
    hoy = datetime.now(tz_ar).strftime("%Y-%m-%d")
    agenda = []
    vistos = set()
    fuentes_ok = 0

    for dep_p, lig_p, dep_n, pais_fb in FUENTES_ESPN:
        try:
            items = obtener_espn_scoreboard(dep_p, lig_p, dep_n, pais_fb, hoy)
            fuentes_ok += 1
            for it in items:
                clave = (it["hora"], it["evento"])
                if clave not in vistos:
                    vistos.add(clave)
                    agenda.append(it)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            print(f"Aviso ESPN {lig_p}: {e}")

    if fuentes_ok == 0:
        previa = cargar_agenda_previa()
        print(f"Ninguna fuente respondió. Conservando {len(previa)} eventos previos.")
        return

    agenda.sort(key=lambda x: x["hora"])
    with open("agenda.json", "w", encoding="utf-8") as f:
        json.dump(agenda, f, ensure_ascii=False, indent=2)

    print(f"Guardados {len(agenda)} eventos en agenda.json para {hoy}.")


if __name__ == "__main__":
    main()
