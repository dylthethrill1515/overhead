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
    "PC12": "PILATUS-12", "PA28": "PIPER-PA28", "P28A": "PIPER-PA28", "DA40": "DIAMOND-40",
    "C30J": "HERCULES-J", "A400": "AIRBUS-400", "CL60": "CHALLENGER", "GLEX": "GLOBAL-EXP",
    "EC35": "AIRBUS-135", "EC45": "AIRBUS-145", "AS50": "AIRBUS-125", "A139": "AGUSTA-139", "AW39": "AGUSTA-139",
    "S76": "SIKORSKY76", "R44": "ROBINSON44", "R22": "ROBINSON22",

    # --- Small planes ---
    "BE23": "BEECH-C-23", "BE19": "BEECH-B-19", "BE35": "BONANZA-35", "BE36": "BONANZA-36", "BE33": "BONANZA-33",
    "BE58": "BEECH-B-58", "BE76": "DUCHESS-76",
    "C150": "CESSNA-150", "C177": "CESSNA-177", "C180": "CESSNA-180", "C185": "CESSNA-185",
    "C206": "CESSNA-206", "C210": "CESSNA-210", "C310": "CESSNA-310",
    "PA18": "PIPER-PA18", "PA22": "PIPER-PA22", "PA24": "PIPER-PA24", "PA30": "PIPER-PA30", "PA31": "PIPER-PA31",
    "PA32": "PIPER-PA32", "PA34": "PIPER-PA34", "PA38": "PIPER-PA38", "PA44": "PIPER-PA44", "PA46": "PIPER-PA46",
    "P28R": "PIPER-PA28", "J3": "PIPERJ3CUB", "P46T": "PIPER-M500",
    "DA20": "DIAMOND-20", "DV20": "DIAMOND-20", "DA42": "DIAMOND-42", "DA62": "DIAMOND-62",
    "SR20": "CIRRUSSR20", "SR22": "CIRRUSSR22", "SF50": "CIRRUS-JET",
    "AA5": "GRUMMANAA5", "M20P": "MOONEY-M20", "HUSK": "HUSKY-A-1C", "CH7A": "CITABRIA-7", "BL8": "DECATHLON8",
    "DHC2": "DHC-BEAVER", "DHC3": "OTTER-DHC3", "DHC6": "TWIN-OTTER",
    "TBM7": "DAHER-TBM7", "TBM8": "DAHER-TBM8", "TBM9": "DAHER-TBM9", "KODI": "KODIAK-100", "MU2": "MITSU-MU-2",
    "PAY2": "CHEYENNE-2", "PAY3": "CHEYENNE-3", "P180": "PIAGGIO180",
    "RV7": "VANS-RV-07", "RV8": "VANS-RV-08", "RV10": "VANS-RV-10", "RV12": "VANS-RV-12", "RV14": "VANS-RV-14",
    "AC11": "COMMDR-112", "AC14": "COMMDR-114", "AC50": "AEROCMD500", "AC56": "AEROCMD560",
    "AC68": "AEROCMD680", "AC6L": "AEROCMD680", "AC90": "AEROCMD690", "AC95": "AEROCMD695",
    "CH60": "ZENITH-601", "CH70": "ZENITH-701", "CH75": "ZENITH-750", "BALL": "HOTAIR-BLN",

    # --- Business jets and turboprops ---
    "BE20": "KINGAIR200", "BE9L": "KINGAIR-90", "B350": "KINGAIR350", "B190": "BEECH-1900", "PC24": "PILATUS-24",
    "C510": "CESSNA-510", "C525": "CESSNA-CJ1", "C25B": "CESSNA-CJ3", "C25C": "CESSNA-CJ4", "C560": "CESSNA-560",
    "C56X": "CESSNA-XLS", "C680": "CESSNA-680", "C68A": "CESSNA-68A", "C700": "CESSNA-700", "C750": "CITATION-X",
    "E50P": "PHENOM-100", "E55P": "PHENOM-300", "E545": "PRAETOR500", "E550": "PRAETOR600",
    "LJ45": "LEARJET-45", "LJ60": "LEARJET-60", "LJ75": "LEARJET-75",
    "GL5T": "GLOBAL5000", "GL7T": "GLOBAL7500", "CL30": "CHALLGR300", "CL35": "CHALLGR350",
    "F2TH": "FALCON2000", "FA7X": "DASSAULT7X", "FA8X": "DASSAULT8X", "FA50": "DASSAULT50",
    "H25B": "HAWKER-800", "BE40": "HAWKER-400", "PRM1": "PREMIER-1A", "HDJT": "HA-420-JET",
    "GLF4": "GULFSTRM-4", "GLF5": "GULFSTREAM", "GLF6": "GULFSTREAM", "G280": "GULFSTR280",
    "GA6C": "GULFSTR600", "GA7C": "GULFSTR700",

    # --- Airliners and cargo ---
    "E135": "EMBRAER135", "E145": "EMBRAER145", "SF34": "SAAB-340-B", "A388": "AIRBUS-380", "A306": "AIRBUS-300",
    "B77L": "BOEING-777", "B762": "BOEING-767", "B753": "BOEING-757", "B712": "BOEING-717", "B736": "BOEING-737",
    "MD11": "MD11-FRGHT",
    "A342": "AIRBUS-340", "A343": "AIRBUS-340", "A345": "AIRBUS-340", "A346": "AIRBUS-340",
    "B733": "BOEING-737", "B734": "BOEING-737", "B735": "BOEING-737",
    "J328": "DORNIER328", "D328": "DORNIER328", "SW3": "SWEARINGEN", "SW4": "SWEARINGEN",
    "COL3": "CESSNA-350", "COL4": "CESSNA-400",
    "RV4": "VANS-RV-04", "RV6": "VANS-RV-06", "RV9": "VANS-RV-09", "A30B": "AIRBUS-300", "BE9T": "KINGAIRF90",
    "CVLT": "CONVAIR580", "DHC7": "DHC-DASH-7", "GA5C": "GULFSTR500", "GLST": "GLASAIRSH4", "LJ35": "LEARJET-35",
    "M20T": "MOONEY-M20", "M20J": "MOONEY-M20", "M20R": "MOONEY-M20", "S22T": "CIRRUSSR22",
    "C414": "CESSNA-414", "CL2T": "SUPERSCOOP", "BE10": "KINGAIR100", "BT36": "BONANZA-36", "E300": "EXTRA-E300",
    "GLAS": "GLASAIR-II", "LJ40": "LEARJET-40", "M600": "PIPER-M600", "SERV": "GROUND-VEH", "SS2P": "THRUSH-S2R",
    "ULAC": "ULTRALIGHT", "WW24": "WESTWIND24",
    "FA20": "FALCON-200", "AJET": "ALPHAJET-A", "B732": "BOEING-737", "BK17": "MBB-BK-117", "EA50": "ECLIPSE550",
    "HA4T": "HAWKER4000", "LA4": "LAKEAMPHIB", "LJ70": "LEARJET-70",
    "ASTR": "ASTRA-1125", "C550": "CESSNA-550", "B505": "BELL-505JX", "B764": "BOEING-767", "C650": "CESSNA-650",
    "C82R": "CESSNA182R", "DIMO": "DIMONA-H36", "FA10": "DASSAULT10", "FA6X": "DASSAULT6X", "GALX": "GULFSTR200",
    "GL6T": "GLOBAL6500", "GLID": "SAIL-PLANE", "R66": "ROBINSON66", "U2": "U-2-DRAGON",
    "BLCF": "DREAMLIFTR", "E35L": "LEGACY-600", "P32R": "PIPERPA32R", "PA14": "PIPER-PA14", "WAIX": "SONEXWAIEX",
    "A310": "AIRBUS-310", "B461": "BAE146-100", "C340": "CESSNA-340", "C55B": "CESSNA-55B", "DH3T": "TURBOOTTER",
    "F900": "FALCON-900", "RC3": "RC3-SEABEE", "TWEN": "TECNAM2010",
    "DC3": "DOUGLASDC3", "EVOT": "LANCAIR-EV", "M700": "PIPER-M700", "T206": "CESSNA206T", "TB20": "SOCATATB20",
    "AT3P": "AIRTRACTOR", "BE55": "BEECH-B-55", "G115": "GROB-G-115", "G150": "GULFSTR150",
    "P28T": "PIPERARROW", "PA27": "PIPERAZTEC", "YALE": "NA-64-YALE",

    # --- Military, government and warbirds ---
    "C130": "HERCULES-H", "C295": "AIRBUS-295", "C17": "C-17-GLOBE", "K35R": "KC-135-TKR", "P3": "P-3-AURORA",
    "CL41": "CT114TUTOR", "TEX2": "HARVARD-II", "T6": "HARVARD-T6", "P51": "P51MUSTANG",

    # --- Helicopters ---
    "H47": "CHINOOK-47", "B412": "BELL-412EP", "H60": "BLACK-HAWK", "EH10": "AGUSTA-101",
    "B06": "BELL-206-B", "B407": "BELL-407GX", "B429": "BELL-429WL",
    "EC30": "AIRBUS-130", "EC55": "AIRBUS-155", "AS55": "AIRBUS-355",
    "A109": "AGUSTA-109", "A119": "AGUSTA-119", "A169": "AGUSTA-169", "S92": "SIKORSKY92",
    "H46": "SEA-KNIGHT", "KA26": "KAMOV-KA26",
}

# Rotorcraft (helicopter icon on the route line). The feed's category "A7" also means helicopter.
HELICOPTERS = {"EC35", "EC45", "EC30", "EC20", "EC55", "AS50", "AS55", "AS65", "A109", "A119", "A139", "A169", "AW39",
               "S76", "S92", "H60", "H47", "EH10", "B06", "B206", "B407", "B412", "B429", "B212", "R22", "R44", "R66", "H500", "BK17", "B505", "H46", "KA26"}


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
