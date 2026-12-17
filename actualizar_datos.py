import csv, io, json, time
from datetime import date, timedelta
import requests, yfinance as yf

RUTA = "public/datos.json"
with open(RUTA, encoding="utf-8") as f:
    anterior = json.load(f).get("valores", {})
# China no tiene una fuente sencilla: se mantiene lo que escribas a mano
valores = {"pboc": anterior.get("pboc", [None, None])}

def leer_csv(url, columna):
    r = requests.get(url, timeout=30)
    r.raise_for_status()
    filas = list(csv.DictReader(io.StringIO(r.text)))
    return [(list(x.values())[0] if "TIME_PERIOD" not in x else x["TIME_PERIOD"], float(x[columna]))
            for x in filas if x[columna] not in ("", ".")]

def bce(serie):
    flujo, clave = serie.split(".", 1)
    url = f"https://data-api.ecb.europa.eu/service/data/{flujo}/{clave}?lastNObservations=2&format=csvdata"
    return leer_csv(url, "OBS_VALUE")

def guardar(k, datos, nota):
    (_, previo), (fecha, ultimo) = datos[-2], datos[-1]
    valores[k] = [round(ultimo, 3), round(ultimo - previo, 3), f"{nota} {fecha}"]

SERIES = {
    "e12": ("FM.M.U2.EUR.RT.MM.EURIBOR1YD_.HSTA", "Media mensual"),
    "e6": ("FM.M.U2.EUR.RT.MM.EURIBOR6MD_.HSTA", "Media mensual"),
    "bce": ("FM.D.U2.EUR.4F.KR.MRR_FR.LEV", "Dato de"),
    "bcedep": ("FM.D.U2.EUR.4F.KR.DFR.LEV", "Dato de"),
    "es10": ("IRS.M.ES.L.L40.CI.0000.EUR.N.Z", "Media mensual"),
    "de10": ("IRS.M.DE.L.L40.CI.0000.EUR.N.Z", "Media mensual"),
}
for k, (serie, nota) in SERIES.items():
    try:
        guardar(k, bce(serie), nota)
    except Exception as e:
        print("Fallo", k, e)

try:
    desde = date.today() - timedelta(days=15)
    base = f"https://fred.stlouisfed.org/graph/fredgraph.csv?cosd={desde}&id="
    bajo, alto = leer_csv(base + "DFEDTARL", "DFEDTARL"), leer_csv(base + "DFEDTARU", "DFEDTARU")
    banda = f"{bajo[-1][1]:.2f} - {alto[-1][1]:.2f} %".replace(".", ",")
    valores["fed"] = [banda, round(alto[-1][1] - alto[-2][1], 2), f"Dato de {alto[-1][0]}"]
except Exception as e:
    print("Fallo fed", e)

MERCADOS = {"us10": "^TNX", "ibex": "^IBEX", "stoxx": "^STOXX50E", "sp": "^GSPC",
            "nikkei": "^N225", "eurusd": "EURUSD=X", "brent": "BZ=F", "oro": "GC=F", "btc": "BTC-USD"}
for k, simbolo in MERCADOS.items():
    try:
        for intento in range(3):
            h = yf.Ticker(simbolo).history(period="10d")["Close"].dropna()
            if len(h) >= 2:
                break
            time.sleep(4)
        previo, ultimo = float(h.iloc[-2]), float(h.iloc[-1])
        cambio = ultimo - previo if k == "us10" else (ultimo / previo - 1) * 100
        valores[k] = [round(ultimo, 4), round(cambio, 3), f"Dato de {h.index[-1].date()}"]
    except Exception as e:
        print("Fallo", k, e)

# Si una fuente falla, se conserva el último dato guardado y se avisa
for k, v in anterior.items():
    if (k not in valores or valores[k][0] is None) and v and v[0] is not None:
        nota = ((v[2] if len(v) > 2 else "") or "").replace(" · sin actualizar hoy", "")
        valores[k] = [v[0], v[1], nota + " · sin actualizar hoy"]

with open(RUTA, "w", encoding="utf-8") as f:
    json.dump({"fecha": date.today().strftime("%d/%m/%Y"), "valores": valores}, f, ensure_ascii=False, indent=1)
