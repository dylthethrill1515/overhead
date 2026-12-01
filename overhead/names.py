"""Friendly names: aircraft types, short city names, wind direction."""
from __future__ import annotations

# ICAO type code -> name shown on the board (max 10 characters fit the tiles).
AIRCRAFT = {
    "DH8A": "Dash 8-100", "DH8B": "Dash 8-200", "DH8C": "Dash 8-300", "DH8D": "Dash 8-400",
    "AT72": "ATR 72", "AT76": "ATR 72-600", "AT75": "ATR 72-500", "AT43": "ATR 42",
    "CRJ2": "CRJ200", "CRJ7": "CRJ700", "CRJ9": "CRJ900", "CRJX": "CRJ1000",
    "E170": "E170", "E175": "E175", "E190": "E190", "E195": "E195", "E290": "E190-E2", "E295": "E195-E2",
    "BCS1": "A220-100", "BCS3": "A220-300",
    "A319": "A319", "A320": "A320", "A321": "A321", "A20N": "A320neo", "A21N": "A321neo",
    "A332": "A330-200", "A333": "A330-300", "A339": "A330-900", "A359": "A350-900", "A35K": "A350-1000",
    "B737": "737-700", "B738": "737-800", "B739": "737-900", "B37M": "737 MAX 7", "B38M": "737 MAX 8",
    "B39M": "737 MAX 9", "B752": "757-200", "B763": "767-300", "B772": "777-200", "B77W": "777-300ER",
    "B788": "787-8", "B789": "787-9", "B78X": "787-10", "B744": "747-400", "B748": "747-8",
    "C172": "Cessna 172", "C152": "Cessna 152", "C182": "Cessna 182", "C208": "Caravan", "C25A": "CJ2",
    "PC12": "PC-12", "PA28": "Piper PA28", "P28A": "Piper PA28", "SR22": "Cirrus SR22", "DA40": "DA40",
    "C30J": "CC-130J", "C130": "C-130", "A400": "A400M", "CL60": "Challenger", "GLEX": "Global",
    "EC35": "EC135", "EC45": "H145", "AW39": "AW139", "S76": "S-76", "B06": "Bell 206", "R44": "Robinson R44",
}

SHORT_CITY = {
    "SMITHS FALLS": "SMITHS FLS", "CARLETON PLACE": "CARLETN PL",
    "FREDERICTON": "FREDERICTN", "CHARLOTTETOWN": "CH-TOWN", "WASHINGTON DC": "WASHINGTON",
    "WASHINGTON": "WASHINGTON", "SAULT STE MARIE": "SAULT STE", "THUNDER BAY": "THUNDER BY",
    "MISSISSAUGA": "TORONTO", "ST. JOHN'S": "ST JOHNS", "ST JOHN'S": "ST JOHNS", "PHILADELPHIA": "PHILLY",
    "MONTREAL": "MONTREAL", "MONTRÉAL": "MONTREAL", "QUÉBEC": "QUEBEC", "LOS ANGELES": "LOS ANGELS",
    "SAN FRANCISCO": "SAN FRAN", "FORT LAUDERDALE": "FT LAUDER", "FORT MYERS": "FT MYERS",
    "SASKATOON": "SASKATOON", "YELLOWKNIFE": "YELLOWKNIF", "KITCHENER": "KITCHENER",
}

COMPASS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
COMPASS8 = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


# 4-character codes for the table: real codes where they read well, familiar names where they don't.
SHORT_TYPE = {"BCS1": "A220", "BCS3": "A220", "B37M": "737M", "B38M": "737M", "B39M": "737M", "B737": "B737",
              "B738": "B738", "E295": "E195", "E290": "E190", "A20N": "A320", "A21N": "A321", "C30J": "C130"}


def short_type(code: str | None) -> str:
    c = (code or "").upper()
    return SHORT_TYPE.get(c, c)[:4]


def aircraft_name(type_code: str | None) -> str:
    if not type_code:
        return ""
    return AIRCRAFT.get(type_code.upper(), type_code.upper())[:10]


def short_city(name: str | None) -> str:
    if not name:
        return ""
    n = name.upper().replace("É", "E").replace("È", "E").replace("Ç", "C")
    if n in SHORT_CITY:
        return SHORT_CITY[n]
    return n if len(n) <= 10 else n[:10].rstrip()


def wind_text(direction: float | str | None, speed: float | None, gust: float | None = None) -> str:
    if speed is None:
        return "---"
    if speed < 1:
        return "CALM"
    if direction in (None, "VRB"):
        return f"VRB{int(speed)}"
    d = COMPASS8[int((float(direction) % 360) / 45 + 0.5) % 8]
    return f"{d}{int(round(speed))}"


def flight_label(callsign: str) -> str:
    """'POE361' -> 'PD 361' style: airline code, space, number (as boards print it)."""
    cs = callsign.strip().upper()
    i = 0
    while i < len(cs) and cs[i].isalpha():
        i += 1
    prefix, rest = cs[:i], cs[i:]
    icao_to_iata = {"POE": "PD", "ACA": "AC", "WJA": "WS", "JZA": "QK", "SWG": "WG", "TSC": "TS",
                    "UAL": "UA", "AAL": "AA", "DAL": "DL", "PTR": "PD", "FLE": "F8", "WEN": "WR",
                    "ROU": "RV", "TAP": "TP", "AFR": "AF", "BAW": "BA", "KLM": "KL", "DLH": "LH"}
    if prefix in icao_to_iata and rest:
        return f"{icao_to_iata[prefix]} {rest}"
    if prefix and rest and not cs.startswith("C-") and len(prefix) <= 3:
        return f"{prefix} {rest}"
    return cs
