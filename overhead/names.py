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

# How each type is written on the board: made to fill the 10 aircraft tiles where possible.
# Rule for anything not listed: capitals, spaces become dashes (unless the name already has a dash).
BOARD = {
    "DH8A": "DASH 8-100", "DH8B": "DASH 8-200", "DH8C": "DASH 8-300", "DH8D": "DASH 8-400",
    "AT72": "ATR-72-200", "AT75": "ATR-72-500", "AT76": "ATR-72-600", "AT43": "ATR-42-300", "AT45": "ATR-42-500",
    "CRJ2": "CRJ-200 LR", "CRJ7": "CRJ-700 NG", "CRJ9": "CRJ-900 LR", "CRJX": "CRJ-1000ER",
    "E170": "EMBRAER170", "E175": "EMBRAER175", "E75L": "EMBRAER175", "E75S": "EMBRAER175",
    "E190": "EMBRAER190", "E195": "EMBRAER195", "E290": "EMB-190-E2", "E295": "EMB-195-E2",
    "BCS1": "AIRBUS-220", "BCS3": "AIRBUS-220",
    "A319": "AIRBUS-319", "A320": "AIRBUS-320", "A321": "AIRBUS-321", "A20N": "AIRBUS-320", "A21N": "AIRBUS-321",
    "A332": "AIRBUS-330", "A333": "AIRBUS-330", "A339": "AIRBUS-330", "A359": "AIRBUS-350", "A35K": "AIRBUS-350",
    "B737": "BOEING-737", "B738": "BOEING-737", "B739": "BOEING-737",
    "B37M": "B737-MAX-7", "B38M": "B737-MAX-8", "B39M": "B737-MAX-9",
    "B752": "BOEING-757", "B763": "BOEING-767", "B772": "BOEING-777", "B77W": "BOEING-777",
    "B788": "BOEING-787", "B789": "BOEING-787", "B78X": "BOEING-787", "B744": "BOEING-747", "B748": "BOEING-747",
    "C152": "CESSNA-152", "C172": "CESSNA-172", "C182": "CESSNA-182", "C208": "CESSNA-208", "C25A": "CESSNA-CJ2",
    "PC12": "PILATUS-12", "PA28": "PIPER-PA28", "P28A": "PIPER-PA28", "SR22": "CIRRUS-22", "DA40": "DIAMOND-40",
    "C30J": "HERCULES-J", "C130": "HERCULES", "A400": "AIRBUS-400", "CL60": "CHALLENGER", "GLEX": "GLOBAL-EXP",
    "EC35": "AIRBUS-135", "EC45": "AIRBUS-145", "AS50": "AIRBUS-125", "A139": "AGUSTA-139", "AW39": "AGUSTA-139",
    "S76": "SIKORSKY76", "B06": "BELL-206", "B407": "BELL-407", "B429": "BELL-429", "R44": "ROBINSON44", "R22": "ROBINSON22",
}

# Rotorcraft (helicopter icon on the route line). The feed's category "A7" also means helicopter.
HELICOPTERS = {"EC35", "EC45", "EC30", "EC20", "EC55", "AS50", "AS55", "AS65", "A109", "A119", "A139", "A169", "AW39",
               "S76", "S92", "H60", "B06", "B206", "B407", "B412", "B429", "B212", "R22", "R44", "R66", "H500"}


def board_name(name: str) -> str:
    n = name.upper().strip()
    if "-" not in n:
        n = n.replace(" ", "-")
    return n[:10]


def is_helicopter(type_code: str | None, category: str | None = None) -> bool:
    return (category or "").upper() == "A7" or (type_code or "").upper() in HELICOPTERS


def aircraft_name(type_code: str | None) -> str:
    if not type_code:
        return ""
    code = type_code.upper()
    return BOARD.get(code) or board_name(AIRCRAFT.get(code, code))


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
