"""
Light_tool.py  -  Interactief Lichtontwerp Dashboard (B-too)
============================================================
Starten:   python -m streamlit run Light_tool.py

Benodigd in dezelfde map:
- architectuur_clean.pkl en interieur_clean.pkl
- een map 'static' met plattegronden, renders (SIM_01A ... SIM_54Z) en logo's
- optioneel: .streamlit/config.toml met  [client] toolbarMode = "minimal"
"""

import base64
import datetime
import html as html_lib
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image

MAP = Path(__file__).resolve().parent
STATIC = MAP / "static"
VERSIE = "1.3"

# =====================================================================
# 1. INSTELLINGEN, NORMEN & SPECIFICATIES
# =====================================================================
NORM_EH = (500, 300)                  # lx, hoger is beter
NORM_MEDI_OVERDAG = (250, 150)        # lx, hoger is beter (09:00 en 12:00)
NORM_MEDI_MIDDAG = (85, 50)           # lx, hoger is beter (15:00)
NORM_UGR = (19.0, 22.0)               # lager is beter (kunstlicht)
NORM_EV_MAX = (1250, 2000)            # lx, lager is beter (daglicht)

TIJDSTIPPEN = ["09:00", "12:00", "15:00"]
VOLGORDE_ORIENTATIE = ["Noord", "Oost", "Zuid", "West"]
VOLGORDE_DICHTHEID = {"Lage": 0, "Gemiddelde": 1, "Hoge": 2}

STANDAARD = {
    "orientatie": "Zuid",
    "raam": "Basisraam",
    "armatuur": "LED paneel",
    "symmetrie": "Symmetrisch",
    "cct": "4000 K",
    "tijd": "12:00",
}

LOKAAL_SPECIFICATIES = {
    "lengte": "7,5 m",
    "breedte": "8,0 m",
    "hoogte": "3,7 m",
    "vloeroppervlak": "60,0 m² (7,5 × 8,0 m)",
    "geveloppervlak": "29,6 m² (8,0 × 3,7 m)",
    "inhoud": "222,0 m³",
}

MATERIALEN_SPECIFICATIES = {
    "wand_digibord": ("#AAC089", "Groentint (#AAC089)"),
    "overige_wanden": ("#E7E6DD", "Lichte zand-/crèmetint (#E7E6DD)"),
    "vloer": "Tapijt",
    "plafond": "Systeemplafond",
}

CONTEXT_SPECIFICATIES = {
    "locatie": "Eindhoven",
    "datum": "21/09/2026",
    "weertype": "Zonnig (met direct zonlicht)",
}

RAAM_SPECIFICATIES = {
    "Basisraam": "Breedte 6,5 m · Hoogte 2,6 m · Borstwering 0,295 m",
    "Gevelbreed": "Breedte 7,5 m · Hoogte 2,6 m · Borstwering 0,295 m",
    "Plafondhoog": "Breedte 6,5 m · Hoogte 3,394 m · Borstwering 0,295 m",
    "Zonder borstwering": "Breedte 6,5 m · Hoogte 2,923 m · Borstwering 0,0 m",
    "Hoog raam": "Breedte 6,5 m · Hoogte 1,5 m · Borstwering 2,186 m",
    "Basisraam + vierkante dakramen": "Basisraam (6,5 × 2,6 m, borstwering 0,295 m) + 4× vierkant dakraam (1,2 × 1,2 m)",
    "Basisraam + vlak dakraam": "Basisraam (6,5 × 2,6 m, borstwering 0,295 m) + 3× vlak dakraam (1,5 × 6,0 m)",
    "Vlak dakraam": "3× vlak dakraam van 1,5 m × 6,0 m",
    "Zaagdakraam": "3× zaagdakraam van 1,5 m × 6,0 m",
    "Met overstek": "Basisraam (6,5 × 2,6 m, borstwering 0,295 m) + overstek 2,0 m × 7,9 m",
}

SYMMETRIE_SPECIFICATIES = {
    "Symmetrisch": "Symmetrisch (alle groepen op 100%)",
    "Asymmetrisch": "Asymmetrisch (3 groepen: raamkant 5%, midden 50%, gangwand 100%)",
}

ARMATUUR_SPECIFICATIES = {
    "LED paneel": {
        "url": "https://luminaires.dialux.com/en-US/article/fZD7mCp8Qva7MhjjTt-wkw",
        "rasters": {
            "Lage": "3×3 (9 armaturen)",
            "Gemiddelde": "4×3 (12 armaturen)",
            "Hoge": "4×4 (16 armaturen)",
        },
    },
    "Spotjes": {
        "url": "https://luminaires.dialux.com/en/article/0pogmKRUTbisQx4ZzGlS4Q",
        "rasters": {
            "Lage": "5×4 (20 armaturen)",
            "Gemiddelde": "5×5 (25 armaturen)",
            "Hoge": "6×5 (30 armaturen)",
        },
    },
    "Pendel": {
        "url": "https://luminaires.dialux.com/en-US/article/fsX1y-WWQEqu3EvfPDZuGA?_Y=100",
        "rasters": {
            "Lage": "3×3 (9 armaturen)",
            "Gemiddelde": "4×3 (12 armaturen)",
            "Hoge": "5×3 (15 armaturen)",
        },
    },
}

STATUS_KLEUREN = {
    "groen": "#6bc417",
    "donker_oranje": "#e97c00",
    "donker_rood": "#992E16",
    "licht_oranje": "#ffc787",
    "licht_rood": "#ef4444",
}
STATUS_TEKSTKLEUR = {
    "groen": "#0f172a",
    "donker_oranje": "#ffffff",
    "donker_rood": "#ffffff",
    "licht_oranje": "#0f172a",
    "licht_rood": "#ffffff",
}
STATUS_TEKST = {
    "groen": "Voldoet",
    "donker_oranje": "Te donker · kritisch",
    "donker_rood": "Te donker · onvoldoende",
    "licht_oranje": "Hoog daglicht / ongemak · kritisch",
    "licht_rood": "Hoog daglicht / ongemak · onvoldoende",
}

ZONE_VOLGORDE = ["Raamzone", "Middenzone", "Gangwand"]
ZONES = {
    "Raamzone": ["Leerkracht", "1", "2", "7", "8", "13", "14", "19", "20"],
    "Middenzone": ["3", "4", "9", "10", "15", "16", "21", "22"],
    "Gangwand": ["5", "6", "11", "12", "17", "18", "23", "24"],
}
ZONE_VAN_ZITPLEK = {zitplek: zone for zone, plekken in ZONES.items() for zitplek in plekken}

GEVEL_ACTIE = {
    "Zuid": "Buitenlamellen, overstek of lichtplank.",
    "Oost": "Verticale lamellen of gekantelde buitenjaloezieën tegen laagstaande ochtendzon.",
    "West": "Buitenzonwering met verticale vinnen of screens tegen laagstaande middagzon.",
    "Noord": "Geen zware zonwering nodig; lichte helderheidswering volstaat.",
}

HCL_DAGRITME = [
    {"dagdeel": "Ochtend", "titel": "Opstarten", "cct": "5500 – 6500 K", "cct_klasse": "koel",
     "kern": "Koel, helder licht ondersteunt de biologische klok en alertheid.", "richtlijn": "mEDI ≥ 250 lx · Eh ≥ 500 lx"},
    {"dagdeel": "Middag", "titel": "Reguliere lessen", "cct": "3500 – 4500 K", "cct_klasse": "neutraal",
     "kern": "Neutraal licht voor rustig, natuurlijk zicht en focus.", "richtlijn": "Eh ≥ 500 lx · mEDI ≥ 250 lx"},
    {"dagdeel": "Namiddag", "titel": "Rustig afronden", "cct": "3000 – 3500 K", "cct_klasse": "warm",
     "kern": "Warmer licht voor meer rust en een prettig einde van de dag.", "richtlijn": "mEDI ≥ 85 lx · Eh ≥ 500 lx"},
]

HCL_STANDEN = [
    {"naam": "Standaard · Reguliere les", "cct": "3500 – 4500 K", "cct_klasse": "neutraal",
     "wanneer": "Gewone lessen en uitleg.", "effect": "Natuurlijk werklicht."},
    {"naam": "Actief · Opstarten & na de pauze", "cct": "5500 – 6500 K", "cct_klasse": "koel",
     "wanneer": "Begin van de dag, donkere dagen, na de lunch.", "effect": "Fris licht voor alertheid en biologische timing."},
    {"naam": "Concentratie · Toets & zelfstandig werk", "cct": "4500 – 5500 K", "cct_klasse": "koel",
     "wanneer": "Toetsen, rekenen, lezen.", "effect": "Helder licht op tafel voor focus; let op UGR ≤ 19."},
    {"naam": "Rust · Samenwerken & afronden", "cct": "3000 – 3500 K", "cct_klasse": "warm",
     "wanneer": "Groepswerk, voorlezen, afsluiten.", "effect": "Zacht licht, rustige sfeer."},
]

PLATTEGROND_PER_RAAMTYPE = {
    "Basisraam": "plattegrond_basisraam",
    "Basisraam + vierkante dakramen": "plattegrond_basisraam+dakramen",
    "Gevelbreed": "plattegrond_gevelbreed",
    "Vlak dakraam": "plattegrond_vlak_dakraam",
    "Zaagdakraam": "plattegrond_zaagdakraam",
    "Met overstek": "plattegrond_met_overstek",
}
PLATTEGROND_STANDAARD = "plattegrond_basisraam"
LETTER_VAN_CCT = {"3000 K": "X", "4000 K": "Y", "6500 K": "Z"}
DICHTHEID_WOORD = {"Lage": "lage", "Gemiddelde": "gemiddeld", "Hoge": "hoge"}
AFBEELDING_EXTENSIES = {".png", ".jpg", ".jpeg", ".webp"}

ZITPLEK_POSITIES = {
    "Leerkracht": (155, 89),
    "1": (125, 253), "2": (190, 253), "3": (369, 253), "4": (434, 253), "5": (610, 253), "6": (675, 253),
    "7": (125, 385), "8": (190, 385), "9": (369, 385), "10": (434, 385), "11": (610, 385), "12": (675, 385),
    "13": (125, 516), "14": (190, 516), "15": (369, 516), "16": (434, 516), "17": (610, 516), "18": (675, 516),
    "19": (125, 648), "20": (190, 648), "21": (369, 648), "22": (434, 648), "23": (610, 648), "24": (675, 648),
}

ZITPLEK_POSITIES_OVERSTEK = {
    "Leerkracht": (28.1, 11.7),
    "1": (24.7, 33.3), "2": (32.0, 33.3), "3": (51.8, 33.3), "4": (59.1, 33.3), "5": (78.6, 33.3), "6": (85.8, 33.3),
    "7": (24.7, 50.7), "8": (32.0, 50.7), "9": (51.8, 50.7), "10": (59.1, 50.7), "11": (78.6, 50.7), "12": (85.8, 50.7),
    "13": (24.7, 67.9), "14": (32.0, 67.9), "15": (51.8, 67.9), "16": (59.1, 67.9), "17": (78.6, 67.9), "18": (85.8, 67.9),
    "19": (24.7, 85.3), "20": (32.0, 85.3), "21": (51.8, 85.3), "22": (59.1, 85.3), "23": (78.6, 85.3), "24": (85.8, 85.3),
}


@st.cache_data
def _referentie_afmetingen(bestandsnaam):
    pad = STATIC / bestandsnaam
    with Image.open(pad) as plaat:
        return plaat.size


@st.cache_data
def _data_uri(pad_str):
    pad = Path(pad_str)
    mime = "jpeg" if pad.suffix.lower() in (".jpg", ".jpeg") else pad.suffix.lower().lstrip(".")
    return f"data:image/{mime};base64," + base64.b64encode(pad.read_bytes()).decode("ascii")


def nl(waarde, decimalen=1):
    return f"{waarde:.{decimalen}f}".replace(".", ",")


def html_md(tekst, **_):
    st.markdown(re.sub(r"\s*\n\s*", " ", tekst), unsafe_allow_html=True)


def breed(functie, *args, **kwargs):
    try:
        return functie(*args, width="stretch", **kwargs)
    except (TypeError, st.errors.StreamlitAPIException):
        return functie(*args, use_container_width=True, **kwargs)


def filter_werkplekken(res, neem_leerkracht_mee=True):
    if neem_leerkracht_mee or res.empty or "Zitplek" not in res.columns:
        return res
    masker = res["Zitplek"].astype(str).str.strip().str.lower() != "leerkracht"
    return res[masker].reset_index(drop=True)


def filter_laag_data(df, neem_leerkracht_mee=True):
    if neem_leerkracht_mee or df.empty:
        return df
    masker = df.index.astype(str).str.strip().str.lower() != "leerkracht"
    return df[masker]


# ---------------------------------------------------------------------
# CSS
# ---------------------------------------------------------------------
_HB = '[data-testid="stHorizontalBlock"]'


def _gekoppeld_css(anker, regels):
    basis = f'div:has(> [data-testid="stMarkdown"] .{anker}) + div'
    uit = [f'div:has(> [data-testid="stMarkdown"] .{anker}) {{ display: none !important; }}']
    for suffix, decl in regels:
        uit.append(f"{basis} {_HB}{suffix},\n{basis}{_HB}{suffix} {{ {decl} }}")
    return "\n".join(uit)


_BTN = ' [data-testid="stButton"] button'
_TAB_CSS = _gekoppeld_css("browser-tabs-anker", [
    ("", "width:100% !important; gap:6px !important; border-bottom:2px solid #1e293b !important; "
         "padding-bottom:0 !important; margin-top:4px !important; margin-bottom:12px !important; "
         "align-items:flex-end !important;"),
    (' [data-testid="stButton"]', "margin-bottom:0 !important;"),
    (_BTN, "border-radius:10px 10px 0 0 !important; border-bottom:none !important; padding:9px 14px !important; "
           "font-size:14px !important; margin-bottom:0 !important; "
           "transition:background-color .15s ease, color .15s ease !important;"),
    (_BTN + '[kind="secondary"]', "background-color:#f1f5f9 !important; border:1px solid #cbd5e1 !important; "
                                  "border-bottom:none !important; color:#475569 !important; font-weight:600 !important;"),
    (_BTN + '[kind="secondary"]:hover', "background-color:#e2e8f0 !important; color:#0f172a !important;"),
    (_BTN + '[kind="primary"]', "background-color:#1e293b !important; border:1px solid #1e293b !important; "
                                "border-bottom:none !important; color:#ffffff !important; font-weight:700 !important;"),
])

_TIJD_CSS = _gekoppeld_css("tijd-lijn-anker", [
    ("", "width:100% !important; position:relative; display:flex !important; align-items:center;"),
    (" > div", "flex:1 1 0% !important; width:33.33% !important;"),
    ("::before", 'content:""; position:absolute; left:16%; right:16%; top:50%; height:2px; '
                 "background-color:#cbd5e1; transform:translateY(-50%); z-index:0;"),
    (' [data-testid="stButton"]', "position:relative; z-index:1; width:100% !important;"),
    (_BTN, "width:100% !important; border-radius:999px !important; font-size:13px !important; "
           "padding:5px 14px !important; transition:all .15s ease;"),
    (_BTN + '[kind="secondary"]', "background-color:#ffffff !important; border:1.5px solid #cbd5e1 !important; "
                                  "color:#475569 !important;"),
    (_BTN + '[kind="secondary"]:hover', "border-color:#64748b !important; color:#0f172a !important;"),
    (_BTN + '[kind="primary"]', "background-color:#1e293b !important; border:1.5px solid #1e293b !important; "
                                "color:#ffffff !important; font-weight:700 !important;"),
])

PAGINA_CSS = """
<style>
    .block-container, [data-testid="stMainBlockContainer"] {
        padding-top: 3.75rem !important; padding-bottom: 1.5rem; max-width: 1600px;
    }
    h1 { font-size: 1.75rem !important; padding: 0 0 .1rem !important; margin-bottom: 0.4rem !important; }
    .stAppDeployButton, [data-testid="stDeployButton"], #MainMenu { display: none !important; }
    section[data-testid="stSidebar"] { background-color: #f8fafc; border-right: 1px solid #e2e8f0; }
    .sidebar-kop {
        font-size: 13px; font-weight: 700; color: #0f172a;
        margin: 10px 0 4px; padding-top: 8px; border-top: 1px solid #e2e8f0;
    }
    .sidebar-kop-eerste { font-size: 13px; font-weight: 700; color: #0f172a; margin: 4px 0 4px; }
    div[data-testid="stMetric"] {
        background-color: #f8fafc; border: 1px solid #e2e8f0; padding: 10px 14px; border-radius: 10px;
        min-height: 92px;
    }
    .score-kaart { background-color: #f8fafc; border: 1px solid #e2e8f0; padding: 14px; border-radius: 10px; color: #1e293b; }
    .score-label { font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: #0f172a; margin-bottom: 4px; }
    .score-waarde { font-size: 38px; font-weight: 800; color: #0f172a; line-height: 1.05; margin: 4px 0 10px; }
    .score-balk-bg { width: 100%; height: 8px; background-color: #e2e8f0; border-radius: 999px; overflow: hidden; margin-bottom: 10px; }
    .score-balk-fill { height: 100%; border-radius: 999px; transition: width .25s ease; }
    .score-uitleg { font-size: 12px; line-height: 1.45; color: #1e293b; }
    .score-sublijst { margin-top: 10px; padding-top: 10px; border-top: 1px solid #e2e8f0; font-size: 12px; color: #0f172a; }
    .score-subrij { display: flex; justify-content: space-between; padding: 2px 0; }
    .info-kaart {
        position: relative;
        background-color: #f8fafc; border: 1px solid #e2e8f0; padding: 14px 16px; border-radius: 10px;
        font-size: 13px; line-height: 1.5; color: #1e293b;
    }
    .info-help-btn {
        position: absolute; top: 14px; right: 16px;
        width: 20px; height: 20px; border-radius: 50%;
        background-color: rgba(15, 23, 42, 0.06); border: none; color: #475569;
        font-family: -apple-system, BlinkMacSystemFont, sans-serif;
        font-size: 12px; font-weight: 700; line-height: 20px; text-align: center;
        cursor: pointer; outline: none; user-select: none;
        transition: background-color .15s ease, color .15s ease;
    }
    .info-help-btn:hover, .info-help-btn:focus {
        background-color: rgba(15, 23, 42, 0.14); color: #0f172a;
    }
    .info-help-tooltip {
        visibility: hidden; opacity: 0;
        position: absolute; top: calc(100% + 6px); right: 0;
        width: 270px; padding: 8px 10px; border-radius: 8px;
        background-color: #0f172a; color: #f8fafc;
        font-size: 11.5px; font-weight: 400; line-height: 1.45; text-align: left;
        box-shadow: 0 8px 20px rgba(15, 23, 42, 0.28);
        pointer-events: none; z-index: 50;
        transition: opacity .15s ease;
    }
    .info-help-btn:hover .info-help-tooltip, .info-help-btn:focus .info-help-tooltip {
        visibility: visible; opacity: 1;
    }
    .legenda-tabel { width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 11px; background: #ffffff; }
    .legenda-tabel th, .legenda-tabel td {
        border: 1px solid #cbd5e1; padding: 5px 5px; vertical-align: middle; line-height: 1.3; color: #0f172a;
    }
    .legenda-tabel th.leg-kop-eis { background-color: #e2e8f0; color: #0f172a; font-weight: 700; text-align: left; }
    .legenda-tabel th.leg-kop-goed { background-color: #6bc417; color: #0f172a; font-weight: 700; text-align: center; }
    .legenda-tabel th.leg-kop-krit { background-color: #eab308; color: #0f172a; font-weight: 700; text-align: center; }
    .legenda-tabel th.leg-kop-slecht { background-color: #dc2626; color: #ffffff; font-weight: 700; text-align: center; }
    .legenda-tabel td.leg-cel-goed { background-color: #dcfce7; color: #0f172a; text-align: center; }
    .legenda-tabel td.leg-cel-krit { background-color: #fef9c3; color: #0f172a; text-align: center; }
    .legenda-tabel td.leg-cel-slecht { background-color: #fee2e2; color: #0f172a; text-align: center; }
    .legenda-tabel td.leg-cel-tijd { font-weight: 400; text-align: center; background-color: #ffffff; color: #0f172a; white-space: nowrap; }
    .legenda-tabel td.leg-medi-titel {
        background-color: #ffffff !important; color: #0f172a !important;
        font-weight: 400 !important; opacity: 1 !important;
    }
.legenda-tabel td.leg-medi-titel {
        background-color: #ffffff !important; color: #0f172a !important;
        font-weight: 400 !important; opacity: 1 !important; min-width: 96px;
    }
    .legenda-ondertekst {
        margin-top: 10px; padding-top: 9px; border-top: 1px solid #cbd5e1;
        font-size: 11px; line-height: 1.45; color: #334155;
    }
    .legenda-ondertekst > div + div {
        margin-top: 5px;
    }
    .legenda-ondertekst > div { margin-top: 3px; }
    .spec-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px; margin-top: 10px; margin-bottom: 14px; }
    .spec-blok { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 14px; }
    .spec-blok-titel { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; color: #0f172a; margin-bottom: 8px; }
    .spec-rij { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; padding: 4px 0; border-bottom: 1px solid #f1f5f9; }
    .spec-rij:last-child { border-bottom: none; }
    .spec-sleutel { color: #1e293b; font-size: 12px; }
    .spec-waarde { color: #0f172a; font-weight: 600; font-size: 12px; text-align: right; }
    .kleur-staal {
        display: inline-block; width: 11px; height: 11px; border-radius: 3px;
        border: 1px solid rgba(15, 23, 42, 0.25); vertical-align: -1px; margin-right: 5px;
    }
    .spec-link { color: #0369a1; text-decoration: none; font-weight: 600; }
    .spec-link:hover { text-decoration: underline; }
    .advies-kaart {
        position: relative;
        background-color: #ffffff; border: 1px solid #e2e8f0; border-top: 4px solid #1e293b;
        padding: 14px 16px; border-radius: 10px; font-size: 13px; line-height: 1.5; color: #1e293b; height: 100%;
    }
    .advies-kaart-zwart { border-top-color: #0f172a; }
    .advies-kaart-groen { border-top-color: #6bc417; }
    .advies-kaart-oranje { border-top-color: #e97c00; }
    .advies-kaart-rood { border-top-color: #992E16; }
    .advies-kaart-blauw { border-top-color: #0284c7; }
    .advies-kaart-geel { border-top-color: #eab308; }
    .kaart-titel { font-weight: 800; font-size: 16.5px; color: #0f172a; margin-bottom: 3px; padding-right: 26px; line-height: 1.25; }
    .kaart-ondertitel { font-size: 12.5px; font-weight: 600; color: #475569; margin-bottom: 10px; line-height: 1.35; }
    .actie-punt {
        margin-top: 10px; padding: 8px 10px; border-radius: 7px; background-color: #f8fafc;
        border: 1px solid #e2e8f0; font-size: 12.5px; line-height: 1.45; color: #0f172a;
    }
    .waarschuwing {
        margin-top: 10px; margin-bottom: 12px; padding: 9px 12px; border-radius: 7px; background-color: #fff7ed;
        border: 1px solid #fed7aa; font-size: 12.5px; line-height: 1.45; color: #7c2d12;
    }
    .disclaimer-lijst { margin: 4px 0 0 18px; padding: 0; font-size: 12.5px; line-height: 1.5; color: #0f172a; }
    .disclaimer-lijst li { margin-bottom: 3px; }
    .hcl-dag-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: #0f172a; margin-bottom: 3px; }
    .hcl-transitie-balk {
        margin: 12px 0 8px; padding: 10px 16px; border-radius: 999px;
        background: linear-gradient(90deg, #e0f2fe 0%, #fef9c3 52%, #ffedd5 100%); border: 1px solid #cbd5e1;
        display: flex; justify-content: space-between; align-items: center; gap: 12px;
        font-size: 12px; font-weight: 600; color: #0f172a;
    }
    .cct-koel { border-top-color: #0284c7 !important; background-color: #ffffff !important; }
    .cct-neutraal { border-top-color: #eab308 !important; background-color: #ffffff !important; }
    .cct-warm { border-top-color: #ea580c !important; background-color: #ffffff !important; }
    .cct-badge { display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 11.5px; font-weight: 700; margin-right: 6px; border: 1px solid transparent; }
    .cct-badge-koel { background-color: #e0f2fe; color: #0369a1; border-color: #bae6fd; }
    .cct-badge-neutraal { background-color: #fef9c3; color: #854d0e; border-color: #fde047; }
    .cct-badge-warm { background-color: #ffedd5; color: #9a3412; border-color: #fed7aa; }
    .kleur-bol {
        display: inline-block; width: 10px; height: 10px; border-radius: 50%;
        border: 1.5px solid #ffffff; box-shadow: 0 0 0 1px rgba(15,23,42,.25);
        transform: translateY(1px); flex-shrink: 0; margin-right: 3px;
    }
    .status-balk {
        display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px;
        padding: 10px 14px; margin-top: 14px; margin-bottom: 20px; background-color: #f8fafc; border: 1px solid #cbd5e1;
        border-radius: 8px; font-size: 12.5px; color: #0f172a;
    }
    .status-tip { color: #1e293b; font-size: 12px; }
    div[data-testid="stExpander"] { margin-top: 12px !important; margin-bottom: 14px !important; }
    .sectie-kop { font-weight: 700; font-size: 15px; color: #0f172a; margin: 22px 0 10px; }
    .mini-tabel { width: 100%; border-collapse: collapse; margin-top: 8px; margin-bottom: 10px; font-size: 11.5px; }
    .mini-tabel th { text-align: left; padding: 6px 8px; background: #f8fafc; border-bottom: 1px solid #94a3b8; color: #0f172a; font-weight: 700; }
    .mini-tabel td { padding: 6px 8px; border-bottom: 1px solid #cbd5e1; color: #0f172a; vertical-align: top; line-height: 1.4; }
    .voet { color: #1e293b; font-size: 11.5px; margin-top: 22px; padding-top: 10px; border-top: 1px solid #e2e8f0; }
    .tijd-label { font-size: 12.5px; font-weight: 600; color: #0f172a; margin: 6px 0 4px; }
</style>
""" + "<style>\n" + _TAB_CSS + "\n" + _TIJD_CSS + "\n</style>"

PLATTEGROND_CSS = """
<style>
    .seat-dot { position: absolute; transform: translate(-50%, -50%); width: 22px; height: 22px;
        box-sizing: border-box; border-radius: 50%; border: 2.5px solid white;
        box-shadow: 0px 2px 5px rgba(0,0,0,0.35); z-index: 10; cursor: pointer; outline: none;
        display: flex; align-items: center; justify-content: center;
        font-family: -apple-system, BlinkMacSystemFont, sans-serif; font-size: 8.5px; font-weight: 800;
        line-height: 1; transition: transform 0.15s ease, box-shadow 0.15s ease; }
    .seat-dot:hover, .seat-dot:focus { transform: translate(-50%, -50%) scale(1.25); z-index: 100;
        box-shadow: 0px 4px 10px rgba(0,0,0,0.5); }
    .tooltip-box { visibility: hidden; width: 295px; background-color: #0f172a; color: #f8fafc;
        text-align: left; border-radius: 8px; padding: 10px 12px; position: absolute;
        left: 50%; transform: translateX(-50%); opacity: 0; font-weight: 400;
        transition: opacity 0.15s ease; font-family: -apple-system, BlinkMacSystemFont, sans-serif;
        font-size: 12px; line-height: 1.45; box-shadow: 0px 8px 20px rgba(15,23,42,0.38);
        pointer-events: none; }
    .tooltip-links { left: 0; transform: none; }
    .tooltip-rechts { left: auto; right: 0; transform: none; }
    .tooltip-boven { bottom: 140%; }
    .tooltip-onder { top: 140%; }
    .seat-dot:hover .tooltip-box, .seat-dot:focus .tooltip-box { visibility: visible; opacity: 1; }
    .tooltip-header { display: flex; justify-content: space-between; align-items: center;
        font-weight: 700; font-size: 13px; border-bottom: 1px solid #334155;
        padding-bottom: 5px; margin-bottom: 6px; color: #ffffff; }
    .tooltip-zone { font-size: 11px; font-weight: 500; color: #cbd5e1; }
    .tooltip-row { display: flex; justify-content: space-between; align-items: baseline;
        gap: 8px; margin-bottom: 3px; }
    .tooltip-norm { color: #cbd5e1; font-size: 11px; }
    .tooltip-status { margin-top: 6px; padding-top: 5px; border-top: 1px solid #334155; font-weight: 700; }
</style>
"""


# =====================================================================
# 2. DATA INLEZEN
# =====================================================================
@st.cache_data
def laad_data():
    df_arch = pd.read_pickle(MAP / "architectuur_clean.pkl")
    df_int = pd.read_pickle(MAP / "interieur_clean.pkl")
    return df_arch, df_int


# =====================================================================
# 3. LICHTLAGEN (daglicht + kunstlicht)
# =====================================================================
LAAG_KOLOMMEN = ["Zitplek", "X_coord", "Y_coord", "Ev (lx)", "Eh (lx)", "mEDI (lx)"]


def _maak_laag(soort, df_rijen, render_stam, onderschrift):
    kolommen = LAAG_KOLOMMEN + (["UGR"] if "UGR" in df_rijen.columns else [])
    data = df_rijen[kolommen].drop_duplicates(subset="Zitplek").set_index("Zitplek")
    return {
        "soort": soort,
        "data": data,
        "render": render_stam,
        "onderschrift": onderschrift,
        "sim": df_rijen["SIM_ID"].iloc[0] if not df_rijen.empty else "onbekend",
    }


def laag_daglicht(df_arch, raam, orientatie, tijd):
    rijen = df_arch[
        (df_arch["Raam_type"] == raam)
        & (df_arch["Oriëntatie"] == orientatie)
        & (df_arch["Tijdstip"] == tijd)
    ]
    sim = rijen["SIM_ID"].iloc[0] if not rijen.empty else "onbekend"
    return _maak_laag("daglicht", rijen, sim, f"Daglicht: {raam}, {orientatie}, {tijd}")


def laag_kunstlicht(df_int, armatuur, aantal, symmetrie, cct, toon_symmetrie=True):
    rijen = df_int[
        (df_int["Armatuur_type"] == armatuur)
        & (df_int["Aantal"] == aantal)
        & (df_int["Symmetrie"] == symmetrie)
        & (df_int["CCT"] == cct)
    ]
    sim = rijen["SIM_ID"].iloc[0] if not rijen.empty else "onbekend"
    tekst = (
        f"Kunstlicht: {armatuur}, {aantal}, {symmetrie}, {cct}"
        if toon_symmetrie
        else f"Kunstlicht: {armatuur}, {aantal}, {cct}"
    )
    return _maak_laag(
        "kunstlicht",
        rijen,
        f"{sim}{LETTER_VAN_CCT.get(cct, '')}",
        tekst,
    )


def bouw_lagen(tijd, df_arch, df_int, daglicht=None, kunstlicht=None):
    lagen = []
    if daglicht:
        lagen.append(laag_daglicht(df_arch, *daglicht, tijd))
    if kunstlicht:
        lagen.append(laag_kunstlicht(df_int, *kunstlicht, toon_symmetrie=bool(daglicht)))
    return lagen


def controleer_lagen(lagen_per_tijd):
    for lagen in lagen_per_tijd.values():
        for laag in lagen:
            if laag["data"].empty:
                return "Geen simulatiedata gevonden voor deze combinatie. Kies andere opties."
            if laag["data"][["Ev (lx)", "Eh (lx)"]].sum().sum() == 0:
                return (
                    f"Simulatie {laag['sim']} bevat alleen nullen. "
                    "Waarschijnlijk is deze simulatie nog niet (goed) gedraaid."
                )
    return None


def tel_lagen_op(lagen):
    datas = [laag["data"] for laag in lagen]
    totaal = datas[0][["X_coord", "Y_coord"]].copy()
    for kolom in ("Ev (lx)", "Eh (lx)", "mEDI (lx)"):
        totaal[kolom] = sum(d[kolom] for d in datas)
    ugr = [d["UGR"] for d in datas if "UGR" in d.columns]
    totaal["UGR"] = pd.concat(ugr, axis=1).max(axis=1) if ugr else np.nan
    return totaal


# =====================================================================
# 4. STOPLICHT-LOGICA
# =====================================================================
def _score(waarde, goed, kritisch, hoger_is_beter):
    if hoger_is_beter:
        return np.where(waarde >= goed, 0, np.where(waarde >= kritisch, 1, 2))
    return np.where(waarde <= goed, 0, np.where(waarde <= kritisch, 1, 2))


def _tekst(score):
    return np.select([score == 0, score == 1], ["Voldoet", "Kritisch"], default="Onvoldoende")


def beoordeel(df, tijdstip, toets_ev, toets_ugr):
    eh = df["Eh (lx)"].to_numpy(dtype=float)
    medi = df["mEDI (lx)"].to_numpy(dtype=float)
    ev = df["Ev (lx)"].to_numpy(dtype=float)
    ugr = df["UGR"].to_numpy(dtype=float)

    medi_norm = NORM_MEDI_MIDDAG if "15:00" in str(tijdstip) else NORM_MEDI_OVERDAG

    s_eh = _score(eh, *NORM_EH, hoger_is_beter=True)
    s_medi = _score(medi, *medi_norm, hoger_is_beter=True)
    te_donker = np.maximum(s_eh, s_medi)

    s_ev = _score(ev, *NORM_EV_MAX, hoger_is_beter=False)
    s_ugr = _score(ugr, *NORM_UGR, hoger_is_beter=False)
    te_licht = np.zeros(len(df), dtype=int)
    if toets_ev:
        te_licht = np.maximum(te_licht, s_ev)
    if toets_ugr:
        te_licht = np.maximum(te_licht, s_ugr)

    status = np.select(
        [te_donker == 2, te_donker == 1, te_licht == 2, te_licht == 1],
        ["donker_rood", "donker_oranje", "licht_rood", "licht_oranje"],
        default="groen",
    )

    return pd.DataFrame(
        {
            "Status": status,
            "eh_val": eh, "eh_stat": _tekst(s_eh),
            "medi_val": medi, "medi_stat": _tekst(s_medi),
            "ev_val": ev, "ev_stat": _tekst(s_ev),
            "ugr_val": ugr, "ugr_stat": _tekst(s_ugr),
        },
        index=df.index,
    )


def beoordeel_alle_tijdstippen(lagen_per_tijd, toets_ev, toets_ugr, neem_leerkracht_mee=True):
    resultaten = {}
    for tijd, lagen in lagen_per_tijd.items():
        totaal = tel_lagen_op(lagen)
        res = pd.concat([totaal, beoordeel(totaal, tijd, toets_ev, toets_ugr)], axis=1).reset_index()
        resultaten[tijd] = filter_werkplekken(res, neem_leerkracht_mee=neem_leerkracht_mee)
    return resultaten


def percentage_groen(res):
    if res.empty:
        return 0.0
    return float((res["Status"] == "groen").mean() * 100)


def totaalscore(resultaten):
    return float(np.mean([percentage_groen(r) for r in resultaten.values()]))


def tel_statussen(res):
    groen = int((res["Status"] == "groen").sum())
    oranje = int(res["Status"].isin(["donker_oranje", "licht_oranje"]).sum())
    rood = int(res["Status"].isin(["donker_rood", "licht_rood"]).sum())
    return groen, oranje, rood


def status_balk_html(tijd, res, tip=""):
    g, o, r = tel_statussen(res)

    def bol(kleur):
        return f'<span class="kleur-bol" style="background:{kleur};"></span>'

    tip_html = f'<span class="status-tip">{tip}</span>' if tip else ""
    return (
        '<div class="status-balk">'
        f'<span><b>{tijd}</b> · {len(res)} werkplekken: '
        f'{bol(STATUS_KLEUREN["groen"])}{g} voldoen · '
        f'{bol(STATUS_KLEUREN["donker_oranje"])}{o} kritisch · '
        f'{bol(STATUS_KLEUREN["licht_rood"])}{r} onvoldoende</span>'
        f'{tip_html}</div>'
    )


# =====================================================================
# 5. HULPFUNCTIES VOOR KEUZELIJSTEN EN AFBEELDINGEN
# =====================================================================
def _schoon(tekst):
    return "_".join(str(tekst).strip().lower().split())


def _opties(serie, volgorde=None):
    waarden = list(dict.fromkeys(serie.dropna()))
    if volgorde:
        waarden.sort(key=lambda w: volgorde.index(w) if w in volgorde else 99)
    return waarden


def _dichtheid_volgorde(label):
    return VOLGORDE_DICHTHEID.get(str(label).split()[0], 99)


def _index_van(opties, voorkeur):
    return opties.index(voorkeur) if voorkeur in opties else 0


def _static_bestanden():
    if not STATIC.exists():
        return {}
    return {p.stem.lower(): p.name for p in STATIC.iterdir() if p.suffix.lower() in AFBEELDING_EXTENSIES}


def zoek_afbeelding(stam):
    return _static_bestanden().get(str(stam).lower())


def plattegrond_voor_raam(raam):
    return (
        zoek_afbeelding(PLATTEGROND_PER_RAAMTYPE.get(raam, PLATTEGROND_STANDAARD))
        or zoek_afbeelding(PLATTEGROND_STANDAARD)
    )


def plattegrond_voor_armatuur(armatuur, aantal):
    dichtheid = DICHTHEID_WOORD.get(str(aantal).split()[0], "")
    for stam, naam in sorted(_static_bestanden().items()):
        if stam.startswith(f"plattegrond_{_schoon(armatuur)}_") and dichtheid in stam:
            return naam
    return None


def toon_visualisaties(lagen):
    for laag in lagen:
        bestand = zoek_afbeelding(laag["render"])
        if bestand:
            breed(st.image, str(STATIC / bestand), caption=f"DIALux-visualisatie · {laag['onderschrift']}")
        else:
            st.caption(f"DIALux-visualisatie {laag['render']} niet gevonden in 'static' ({laag['onderschrift']}).")


# =====================================================================
# 6. PLATTEGROND TEKENEN
# =====================================================================
def _status_badge_kleur(stat):
    if stat == "Voldoet":
        return "#86efac"
    if stat == "Kritisch":
        return "#fdba74"
    return "#fca5a5"


def _tooltip_regel(label, waarde, norm_tekst, stat):
    kleur = _status_badge_kleur(stat)
    return (
        '<div class="tooltip-row">'
        f'<span>{label} <span class="tooltip-norm">({norm_tekst})</span></span>'
        f'<span><b>{waarde}</b> · <b style="color:{kleur};">{stat}</b></span>'
        '</div>'
    )


NOORDPIJL_HOEK = {
    "West": 0,
    "Noord": -90,
    "Oost": 180,
    "Zuid": 90,
}


def _noordpijl_html(orientatie):
    if not orientatie or orientatie not in NOORDPIJL_HOEK:
        return ""
    hoek = NOORDPIJL_HOEK[orientatie]
    return f"""
    <div title="Noordpijl" style="display: flex; flex-direction: column; align-items: center;
                padding: 9px; background: #f8fafc; border: 1px solid #e2e8f0;
                border-radius: 10px; flex-shrink: 0; margin-top: 4px;">
        <svg width="44" height="44" viewBox="0 0 64 64" style="transform: rotate({hoek}deg); transition: transform 0.25s ease;">
            <circle cx="32" cy="32" r="28" fill="none" stroke="#cbd5e1" stroke-width="1.5"/>
            <polygon points="32,8 40,36 32,30 24,36" fill="#1e293b"/>
            <polygon points="32,56 40,36 32,30 24,36" fill="#cbd5e1"/>
            <text x="32" y="21" text-anchor="middle" font-size="10" font-weight="700" fill="#ffffff"
                  transform="rotate({-hoek} 32 19)">N</text>
        </svg>
    </div>
    """


def teken_plattegrond(res, afbeelding_naam, toets_ev, toets_ugr, tijdstip="12:00", orientatie=None,
                     max_breedte=540, neem_leerkracht_mee=True):
    if not afbeelding_naam:
        st.info("Voor deze keuze is geen plattegrond gevonden in de map 'static'.")
        return
    res = filter_werkplekken(res, neem_leerkracht_mee=neem_leerkracht_mee)
    pad = STATIC / afbeelding_naam
    src = _data_uri(str(pad))
    with Image.open(pad) as plaat:
        breedte, hoogte = plaat.size

    hoogte_px = int(max_breedte * (hoogte / breedte)) + 24
    medi_eis = "≥ 85 lx" if "15:00" in str(tijdstip) else "≥ 250 lx"

    naam = str(afbeelding_naam).lower()
    if "met_overstek" in naam:
        coordinaten = ZITPLEK_POSITIES_OVERSTEK
        ref_breedte, ref_hoogte = 100, 100
    else:
        coordinaten = ZITPLEK_POSITIES
        ref_bestand = zoek_afbeelding(PLATTEGROND_STANDAARD) or afbeelding_naam
        ref_breedte, ref_hoogte = _referentie_afmetingen(ref_bestand)
        if abs(breedte / hoogte - ref_breedte / ref_hoogte) > 0.01:
            st.warning(
                f"Let op: {afbeelding_naam} heeft andere afmetingen ({breedte}×{hoogte} px) dan de "
                f"referentieplattegrond ({ref_breedte}×{ref_hoogte} px). De stippen kunnen verschoven staan."
            )

    html = PLATTEGROND_CSS + f"""
    <div style="display: flex; align-items: flex-start; justify-content: center; gap: 12px;">
        <div style="position: relative; width: 100%; max-width: {max_breedte}px; aspect-ratio: {breedte} / {hoogte};">
            <img src="{src}" alt="Plattegrond" style="position: absolute; inset: 0; display: block;
                 width: 100%; height: 100%; object-fit: contain;">
    """

    for _, rij in res.iterrows():
        zitplek = str(rij["Zitplek"]).strip()
        if not neem_leerkracht_mee and zitplek.lower() == "leerkracht":
            continue
        positie = coordinaten.get(zitplek)
        if positie is None:
            continue
        x_pixel, y_pixel = positie

        x = (x_pixel / ref_breedte) * 100
        y = (y_pixel / ref_hoogte) * 100
        if pd.isna(x) or pd.isna(y):
            continue

        kleur = STATUS_KLEUREN.get(rij["Status"], "#94a3b8")
        tekstkleur = STATUS_TEKSTKLEUR.get(rij["Status"], "#ffffff")
        zone = ZONE_VAN_ZITPLEK.get(zitplek, "")
        tooltip_richting = "tooltip-onder" if y < 28 else "tooltip-boven"
        uitlijning = "tooltip-rechts" if x > 65 else ("tooltip-links" if x < 35 else "")

        regels = (
            _tooltip_regel("Horizontaal (Eh)", f"{rij['eh_val']:.0f} lx", "≥ 500 lx", rij["eh_stat"])
            + _tooltip_regel("Melanopisch (mEDI)", f"{rij['medi_val']:.0f} lx", medi_eis, rij["medi_stat"])
        )
        if toets_ev:
            regels += _tooltip_regel("Daglicht ooghoogte (Ev,max)", f"{rij['ev_val']:.0f} lx", "≤ 1250 lx", rij["ev_stat"])
        if toets_ugr:
            regels += _tooltip_regel("Verblinding (UGR)", nl(rij["ugr_val"], 1), "≤ 19,0", rij["ugr_stat"])
        regels += f'<div class="tooltip-status" style="color:{kleur if rij["Status"] != "donker_rood" else "#fca5a5"};">{STATUS_TEKST.get(rij["Status"], "")}</div>'

        titel_plek = "Leerkracht" if zitplek == "Leerkracht" else f"Zitplek {zitplek}"
        html += f"""
        <div class="seat-dot" tabindex="0" style="left: {x}%; top: {y}%; background-color: {kleur}; color: {tekstkleur};">
            <div class="tooltip-box {tooltip_richting} {uitlijning}">
                <div class="tooltip-header">
                    <span>{titel_plek}</span>
                    <span class="tooltip-zone">{zone}</span>
                </div>
                {regels}
            </div>
        </div>
        """

    html += f"</div>{_noordpijl_html(orientatie)}</div>"
    st.components.v1.html(html, height=hoogte_px)


# =====================================================================
# 7. BEOORDELINGSCRITERIA, TOTAALSCORE-KAART & SPECIFICATIES
# =====================================================================
def maak_legenda(naam, tijd, toets_ev, toets_ugr):
    actief_tijd = str(tijd).strip()
    medi_fasen = [
        ("09:00", "≥ 250 lx", "150 – 249 lx", "< 150 lx"),
        ("12:00", "≥ 250 lx", "150 – 249 lx", "< 150 lx"),
        ("15:00", "≥ 85 lx", "50 – 84 lx", "< 50 lx"),
    ]
    medi_rijen = []
    for idx, (t_fase, goed_txt, krit_txt, slecht_txt) in enumerate(medi_fasen):
        is_actief_tijd = t_fase in actief_tijd
        rij_klasse = "" if is_actief_tijd else ' class="leg-vervaagd"'
        cel_vervaagd = "" if is_actief_tijd else " leg-cel-vervaagd"
        eerste_kol = (
            '<td rowspan="3" class="leg-medi-titel" style="vertical-align:middle; font-weight:400;">'
            'Melanopic<br>Daylight<br>Equivalent<br>Illuminance<br>(mEDI)</td>'
            if idx == 0 else ""
        )
        medi_rijen.append(
            f"<tr{rij_klasse}>{eerste_kol}"
            f'<td class="leg-cel-tijd{cel_vervaagd}">{t_fase}</td>'
            f'<td class="leg-cel-goed{cel_vervaagd}">{goed_txt}</td>'
            f'<td class="leg-cel-krit{cel_vervaagd}">{krit_txt}</td>'
            f'<td class="leg-cel-slecht{cel_vervaagd}">{slecht_txt}</td></tr>'
        )

    ev_cls = "" if toets_ev else ' class="leg-vervaagd"'
    ev_rij = (
        f"<tr{ev_cls}>"
        '<td colspan="2">Visueel ongemak / hoog daglicht (<i>E</i><sub>v,max</sub> - daglicht)</td>'
        '<td class="leg-cel-goed">≤ 1250 lx</td>'
        '<td class="leg-cel-krit">1251 – 2000 lx</td>'
        '<td class="leg-cel-slecht">&gt; 2000 lx</td></tr>'
    )

    ugr_cls = "" if toets_ugr else ' class="leg-vervaagd"'
    ugr_rij = (
        f"<tr{ugr_cls}>"
        '<td colspan="2">Verblinding (UGR - kunstlicht)</td>'
        '<td class="leg-cel-goed">≤ 19</td>'
        '<td class="leg-cel-krit">19 – 22</td>'
        '<td class="leg-cel-slecht">&gt; 22</td></tr>'
    )

    help_tekst = (
        "Criteria die relevant zijn voor het gekozen tijdstip en deze weergave staan donker/zwart weergegeven; "
        "niet-relevante criteria zijn grijsgekleurd. Donkere bolletjes duiden op te weinig licht (Eh / mEDI), "
        "lichte bolletjes op te veel licht / verblinding (Ev,max / UGR)."
    )

    ondertekst = (
        '<div class="legenda-ondertekst">'
        '<div><b>Bronnen:</b> <i>E</i><sub>h</sub> &amp; UGR: NEN-EN 12464-1, Frisse Scholen · '
        'mEDI 09:00–12:00: Brown et al. (2022), Ezpeleta et al. (2021) · '
        'mEDI 15:00: HCL-gids Groen Licht Vlaanderen, Lazar et al. (2025) · '
        '<i>E</i><sub>v,max</sub>: Suk (2019), tabel 2.</div>'
        '<div>Donkere bolletjes = te weinig licht (<i>E</i><sub>h</sub> / mEDI); '
        'lichte bolletjes = te veel licht of verblinding (<i>E</i><sub>v,max</sub> / UGR).</div>'
        '</div>'
    )
    return (
            '<div class="info-kaart">'
            '<div class="info-help-btn" tabindex="0" aria-label="Toelichting op weergave van criteria">?'
            f'<div class="info-help-tooltip">{help_tekst}</div>'
            "</div>"
            '<div class="kaart-titel">Beoordelingscriteria</div>'
            '<div class="kaart-sub">De slechtst scorende eis op het gekozen tijdstip bepaalt de kleur van de stip.</div>'
            '<table class="legenda-tabel">'
            "<thead><tr>"
            '<th class="leg-kop-eis" colspan="2">Eis (per individuele zitplek)</th>'
            '<th class="leg-kop-goed">Voldoende</th>'
            '<th class="leg-kop-krit">Kritisch</th>'
            '<th class="leg-kop-slecht">Onvoldoende</th>'
            "</tr></thead>"
            "<tbody>"
            "<tr>"
            '<td colspan="2" style="background:#ffffff;">Horizontale verlichtingssterkte (<i>E</i><sub>h</sub>)</td>'
            '<td class="leg-cel-goed">≥ 500 lx</td>'
            '<td class="leg-cel-krit">300 – 499 lx</td>'
            '<td class="leg-cel-slecht">&lt; 300 lx</td>'
            "</tr>"
            + "".join(medi_rijen)
            + ev_rij
            + ugr_rij
            + "</tbody></table>"
            + ondertekst
            + "</div>"
        )


def maak_totaalscore_kaart(score, resultaten, neem_leerkracht_mee=True):
    pct = min(100, max(0, int(round(score))))
    balk_kleur = "#6bc417" if pct >= 75 else ("#e97c00" if pct >= 40 else "#ef4444")
    sub_rijen = "".join(
        f'<div class="score-subrij"><span>{t}</span><b>{percentage_groen(resultaten[t]):.0f}%</b></div>'
        for t in TIJDSTIPPEN
    )
    doelgroep_tekst = "alle werkplekken" if neem_leerkracht_mee else "de 24 leerlingplekken"
    return (
        '<div class="score-kaart">'
        '<div class="score-label">Totaalscore</div>'
        f'<div class="score-waarde">{score:.0f}%</div>'
        '<div class="score-balk-bg">'
        f'<div class="score-balk-fill" style="width:{pct}%; background-color:{balk_kleur};"></div>'
        '</div>'
        '<div class="score-uitleg">'
        f'Gemiddeld aandeel {doelgroep_tekst} dat voldoet, over 09:00, 12:00 en 15:00.'
        '</div>'
        f'<div class="score-sublijst">{sub_rijen}</div>'
        '</div>'
    )


def _spec_rij(sleutel, waarde_html):
    return (
        '<div class="spec-rij">'
        f'<span class="spec-sleutel">{html_lib.escape(str(sleutel))}</span>'
        f'<span class="spec-waarde">{waarde_html}</span>'
        '</div>'
    )


def _kleur_waarde_html(hex_kleur, label):
    return (
        f'<span class="kleur-staal" style="background-color:{html_lib.escape(hex_kleur)};"></span>'
        f'{html_lib.escape(label)}'
    )


def maak_specificaties_kaart(context):
    raam = context.get("raam")
    orientatie = context.get("orientatie")
    kunstlicht = context.get("kunstlicht")
    neem_leerkracht_mee = context.get("neem_leerkracht_mee", True)

    digibord_hex, digibord_label = MATERIALEN_SPECIFICATIES["wand_digibord"]
    wand_hex, wand_label = MATERIALEN_SPECIFICATIES["overige_wanden"]

    lokaal_blok = (
        '<div class="spec-blok">'
        '<div class="spec-blok-titel">Standaardlokaal &amp; materialen</div>'
        + _spec_rij("Lengte × breedte × hoogte", html_lib.escape(f"{LOKAAL_SPECIFICATIES['lengte']} × {LOKAAL_SPECIFICATIES['breedte']} × {LOKAAL_SPECIFICATIES['hoogte']}"))
        + _spec_rij("Vloeroppervlak", html_lib.escape(LOKAAL_SPECIFICATIES["vloeroppervlak"]))
        + _spec_rij("Geveloppervlak", html_lib.escape(LOKAAL_SPECIFICATIES["geveloppervlak"]))
        + _spec_rij("Ruimte-inhoud", html_lib.escape(LOKAAL_SPECIFICATIES["inhoud"]))
        + _spec_rij("Wand achter digibord", _kleur_waarde_html(digibord_hex, digibord_label))
        + _spec_rij("Overige wanden", _kleur_waarde_html(wand_hex, wand_label))
        + _spec_rij("Vloer &amp; plafond", html_lib.escape(f"{MATERIALEN_SPECIFICATIES['vloer']} · {MATERIALEN_SPECIFICATIES['plafond']}"))
        + _spec_rij("Beoordeelde plekken", html_lib.escape("25 (incl. leerkracht)" if neem_leerkracht_mee else "24 (excl. leerkracht)"))
        + '</div>'
    )

    context_blok = (
        '<div class="spec-blok">'
        '<div class="spec-blok-titel">Simulatiecontext (DIALux)</div>'
        + _spec_rij("Locatie", html_lib.escape(CONTEXT_SPECIFICATIES["locatie"]))
        + _spec_rij("Datum", html_lib.escape(CONTEXT_SPECIFICATIES["datum"]))
        + _spec_rij("Weertype", html_lib.escape(CONTEXT_SPECIFICATIES["weertype"]))
        + _spec_rij("Tijdstippen", html_lib.escape("09:00, 12:00 en 15:00"))
        + '</div>'
    )

    extra_blokken = [context_blok]
    if raam:
        raam_maten = RAAM_SPECIFICATIES.get(raam, "Specificatie volgens DIALux-model")
        raam_inhoud = _spec_rij("Type raampartij", html_lib.escape(str(raam)))
        if orientatie:
            raam_inhoud += _spec_rij("Oriëntatie", html_lib.escape(str(orientatie)))
        raam_inhoud += _spec_rij("Maatvoering", html_lib.escape(raam_maten))
        extra_blokken.append(
            '<div class="spec-blok"><div class="spec-blok-titel">Gekozen raampartij</div>'
            + raam_inhoud + '</div>'
        )

    if kunstlicht:
        armatuur, aantal, symmetrie, cct = kunstlicht
        arm_info = ARMATUUR_SPECIFICATIES.get(armatuur, {})
        dichtheid_sleutel = str(aantal).split()[0]
        raster_omschrijving = arm_info.get("rasters", {}).get(dichtheid_sleutel, str(aantal))
        sym_omschrijving = SYMMETRIE_SPECIFICATIES.get(symmetrie, str(symmetrie))
        url = arm_info.get("url")
        link_html = (
            f'<a class="spec-link" href="{html_lib.escape(url)}" target="_blank" rel="noopener noreferrer">DIALux-armatuur</a>'
            if url else "—"
        )
        arm_inhoud = (
            _spec_rij("Armatuurtype", html_lib.escape(str(armatuur)))
            + _spec_rij("Dichtheid / opstelling", html_lib.escape(f"{aantal} · {raster_omschrijving}"))
            + _spec_rij("Lichtverdeling", html_lib.escape(sym_omschrijving))
            + _spec_rij("Kleurtemperatuur (CCT)", html_lib.escape(f"{cct} (white balance 4500 K)"))
            + _spec_rij("Productgegevens", link_html)
        )
        extra_blokken.append(
            '<div class="spec-blok"><div class="spec-blok-titel">Gekozen armatuur</div>'
            + arm_inhoud + '</div>'
        )

    return f'<div class="spec-grid" style="margin-top:4px; margin-bottom:8px;">{lokaal_blok}{"".join(extra_blokken)}</div>'


def maak_plek_tabel(resultaten, toets_ev, toets_ugr):
    delen = []
    for t, res in resultaten.items():
        d = pd.DataFrame({
            "Tijdstip": t,
            "Werkplek": res["Zitplek"].astype(str).values,
            "Zone": [ZONE_VAN_ZITPLEK.get(str(z).strip(), "") for z in res["Zitplek"]],
            "Eh (lx)": res["eh_val"].round(0).values,
            "mEDI (lx)": res["medi_val"].round(0).values,
        })
        if toets_ev:
            d["Ev,max (lx)"] = res["ev_val"].round(0).values
        if toets_ugr:
            d["UGR"] = res["ugr_val"].round(1).values
        d["Beoordeling"] = res["Status"].map(STATUS_TEKST).values
        delen.append(d)
    return pd.concat(delen, ignore_index=True)


def _render_tijdlijn(prefix, key_suffix="tijd"):
    tijd_key = f"{prefix}_{key_suffix}"
    if tijd_key not in st.session_state:
        st.session_state[tijd_key] = STANDAARD["tijd"]
    tijd = st.session_state[tijd_key]

    st.markdown('<div class="tijd-lijn-anker"></div>', unsafe_allow_html=True)
    tijd_kolommen = st.columns(3, gap="medium")
    for kolom, t_optie in zip(tijd_kolommen, TIJDSTIPPEN):
        is_actief = t_optie == tijd
        if breed(
            kolom.button,
            t_optie,
            key=f"{prefix}_{key_suffix}_btn_{t_optie}",
            type="primary" if is_actief else "secondary",
        ):
            st.session_state[tijd_key] = t_optie
            st.rerun()
    return tijd


# =====================================================================
# 8. ADVIESMOTOR & BIJSTUREN
# =====================================================================
def _medi_streefwaarde(tijdstip):
    return NORM_MEDI_MIDDAG[0] if "15:00" in str(tijdstip) else NORM_MEDI_OVERDAG[0]


def _splits_lagen(lagen, neem_leerkracht_mee=True):
    dag = next((filter_laag_data(l["data"], neem_leerkracht_mee) for l in lagen if l["soort"] == "daglicht"), None)
    kunst = next((filter_laag_data(l["data"], neem_leerkracht_mee) for l in lagen if l["soort"] == "kunstlicht"), None)
    return dag, kunst


def pas_bijsturen_toe(lagen, wering_pct=0, dim_per_zone=None):
    transmissie = max(0.0, 1.0 - float(wering_pct or 0) / 100.0)
    aangepast = []

    for laag in lagen:
        df = laag["data"].copy()
        if laag["soort"] == "daglicht":
            for kol in ("Ev (lx)", "Eh (lx)", "mEDI (lx)"):
                df[kol] = df[kol] * transmissie
        elif laag["soort"] == "kunstlicht" and dim_per_zone is not None:
            factoren = pd.Series(
                [float(dim_per_zone.get(ZONE_VAN_ZITPLEK.get(str(z).strip(), "Middenzone"), 100)) / 100.0 for z in df.index],
                index=df.index,
            )
            for kol in ("Ev (lx)", "Eh (lx)", "mEDI (lx)"):
                df[kol] = df[kol] * factoren
            if "UGR" in df.columns:
                df["UGR"] = np.where(factoren <= 0.001, 0.0, df["UGR"])

        nieuwe_laag = dict(laag)
        nieuwe_laag["data"] = df
        aangepast.append(nieuwe_laag)

    return aangepast


def _lagen_voor_analyse(lagen, neem_leerkracht_mee=True):
    if neem_leerkracht_mee:
        return lagen
    uit = []
    for laag in lagen:
        kopie = dict(laag)
        kopie["data"] = filter_laag_data(laag["data"], neem_leerkracht_mee=False)
        uit.append(kopie)
    return uit


def bereken_advies_voor_tijdstip(lagen, tijd, toets_ev, toets_ugr, neem_leerkracht_mee=True):
    lagen_eval = _lagen_voor_analyse(lagen, neem_leerkracht_mee=neem_leerkracht_mee)
    dag, kunst = _splits_lagen(lagen, neem_leerkracht_mee=neem_leerkracht_mee)
    medi_doel = _medi_streefwaarde(tijd)
    eh_doel = NORM_EH[0]

    piek_ev = 0.0
    wering_goed = 0
    wering_optimaal = 0
    score_bij_optimaal = percentage_groen(
        pd.concat([tel_lagen_op(lagen_eval), beoordeel(tel_lagen_op(lagen_eval), tijd, toets_ev, toets_ugr)], axis=1)
    )

    if dag is not None and toets_ev:
        ev_dag = dag["Ev (lx)"].astype(float)
        ev_kunst = kunst["Ev (lx)"].reindex(dag.index).fillna(0.0).astype(float) if kunst is not None else 0.0
        piek_ev = float((ev_dag + ev_kunst).max())

        mask = ev_dag > 0
        if mask.any():
            t_goed = float(
                np.clip((NORM_EV_MAX[0] - (ev_kunst[mask] if isinstance(ev_kunst, pd.Series) else 0.0)) / ev_dag[mask], 0.0, 1.0).min()
            )
            wering_goed = int(min(95, math.ceil((1.0 - t_goed) * 100))) if piek_ev > NORM_EV_MAX[0] else 0

        for w in range(0, 96, 5):
            tot_w = tel_lagen_op(pas_bijsturen_toe(lagen_eval, wering_pct=w))
            sc_w = percentage_groen(pd.concat([tot_w, beoordeel(tot_w, tijd, toets_ev, toets_ugr)], axis=1))
            if sc_w > score_bij_optimaal + 0.01:
                score_bij_optimaal = sc_w
                wering_optimaal = w

    w_basis = wering_optimaal if wering_optimaal > 0 else wering_goed
    t_eff = max(0.0, 1.0 - w_basis / 100.0)

    aanvulling_per_zone = {}
    dim_per_zone = {}
    tekort_zones = []

    basis_index = dag.index if dag is not None else kunst.index
    for zone in ZONE_VOLGORDE:
        plekken = [z for z in basis_index if ZONE_VAN_ZITPLEK.get(str(z).strip()) == zone]
        if not plekken:
            continue

        eh_dag = dag.loc[plekken, "Eh (lx)"].astype(float) * t_eff if dag is not None else pd.Series(0.0, index=plekken)
        medi_dag = dag.loc[plekken, "mEDI (lx)"].astype(float) * t_eff if dag is not None else pd.Series(0.0, index=plekken)

        eh_tekort = float(np.maximum(0.0, eh_doel - eh_dag).max())
        medi_tekort = float(np.maximum(0.0, medi_doel - medi_dag).max())
        aanvulling_per_zone[zone] = {"eh_tekort": eh_tekort, "medi_tekort": medi_tekort}

        if kunst is not None:
            eh_k = kunst.loc[plekken, "Eh (lx)"].astype(float)
            medi_k = kunst.loc[plekken, "mEDI (lx)"].astype(float)

            d_eh = np.where(eh_k > 0, np.maximum(0.0, eh_doel - eh_dag) / eh_k, 0.0)
            d_medi = np.where(medi_k > 0, np.maximum(0.0, medi_doel - medi_dag) / medi_k, 0.0)
            benodigd = float(np.maximum(d_eh, d_medi).max())

            if benodigd > 1.0:
                tekort_zones.append(zone)
            dim_per_zone[zone] = int(min(100, math.ceil(benodigd * 100)))

    energiebesparing_pct = None
    if dim_per_zone:
        gewichten = [
            len([z for z in ZONES[zone] if neem_leerkracht_mee or str(z).strip().lower() != "leerkracht"])
            for zone in dim_per_zone
        ]
        gem_dim = np.average(list(dim_per_zone.values()), weights=gewichten)
        energiebesparing_pct = round(100.0 - float(gem_dim), 1)

    return {
        "tijd": tijd,
        "piek_ev": piek_ev,
        "wering_goed": wering_goed,
        "wering_optimaal": wering_optimaal,
        "transmissie_goed": max(5, 100 - wering_goed),
        "transmissie_optimaal": max(5, 100 - wering_optimaal),
        "aanvulling_per_zone": aanvulling_per_zone,
        "dim_per_zone": dim_per_zone,
        "tekort_zones": tekort_zones,
        "energiebesparing_pct": energiebesparing_pct,
    }


def _sorteer_bench(df):
    df["Zwakste tijdstip"] = df[TIJDSTIPPEN].min(axis=1)
    return df.sort_values(["Totaalscore", "Zwakste tijdstip"], ascending=False).reset_index(drop=True)


@st.cache_data
def benchmark_architect(df_arch, orientatie, neem_leerkracht_mee=True):
    rijen = []
    for raam in _opties(df_arch["Raam_type"]):
        lagen_per_tijd = {t: bouw_lagen(t, df_arch, None, daglicht=(raam, orientatie)) for t in TIJDSTIPPEN}
        if controleer_lagen(lagen_per_tijd):
            continue
        res = beoordeel_alle_tijdstippen(
            lagen_per_tijd, toets_ev=True, toets_ugr=False, neem_leerkracht_mee=neem_leerkracht_mee
        )
        rijen.append({
            "Raampartij": raam,
            "Totaalscore": round(totaalscore(res), 1),
            "09:00": round(percentage_groen(res["09:00"]), 0),
            "12:00": round(percentage_groen(res["12:00"]), 0),
            "15:00": round(percentage_groen(res["15:00"]), 0),
        })
    return _sorteer_bench(pd.DataFrame(rijen))


@st.cache_data
def benchmark_interieur(df_arch, df_int, daglicht, neem_leerkracht_mee=True):
    if daglicht:
        combinaties = (
            df_int[["Armatuur_type", "Aantal", "Symmetrie", "CCT"]]
            .drop_duplicates()
            .itertuples(index=False, name=None)
        )
    else:
        df_sym = df_int[df_int["Symmetrie"] == STANDAARD["symmetrie"]] 
        if df_sym.empty:
            df_sym = df_int
        combinaties = (
            df_sym[["Armatuur_type", "Aantal", "Symmetrie", "CCT"]] 
            .drop_duplicates()
            .itertuples(index=False, name=None)
        )

    rijen = []
    for arm, aantal, sym, cct in combinaties:
        lagen_per_tijd = {
            t: bouw_lagen(t, df_arch, df_int, daglicht=daglicht, kunstlicht=(arm, aantal, sym, cct))
            for t in TIJDSTIPPEN
        }
        if controleer_lagen(lagen_per_tijd):
            continue
        res = beoordeel_alle_tijdstippen(
            lagen_per_tijd, toets_ev=bool(daglicht), toets_ugr=True, neem_leerkracht_mee=neem_leerkracht_mee
        )
        rij = {"Armatuur": arm, "Dichtheid": aantal}
        if daglicht:
            rij["Plaatsing"] = sym
        rij.update({
            "CCT": cct,
            "Totaalscore": round(totaalscore(res), 1),
            "09:00": round(percentage_groen(res["09:00"]), 0),
            "12:00": round(percentage_groen(res["12:00"]), 0),
            "15:00": round(percentage_groen(res["15:00"]), 0),
        })
        rijen.append(rij)
    return _sorteer_bench(pd.DataFrame(rijen))


def zoek_rang(bench, context):
    kunst = context.get("kunstlicht")
    if not kunst:
        mask = bench["Raampartij"] == context.get("raam")
    else:
        mask = (
            (bench["Armatuur"] == kunst[0]) & (bench["Dichtheid"] == kunst[1]) & (bench["CCT"] == kunst[3])
        )
        if "Plaatsing" in bench.columns:
            mask &= bench["Plaatsing"] == kunst[2]
    idx = bench.index[mask]
    return (int(idx[0]) + 1, len(bench)) if len(idx) else None


def _referentie_kunstlicht(df_int):
    df_led = df_int[df_int["Armatuur_type"] == "LED paneel"]
    if df_led.empty:
        df_led = df_int
    arm = df_led["Armatuur_type"].iloc[0]
    aantallen = sorted(_opties(df_led["Aantal"]), key=_dichtheid_volgorde)
    aantal = next((a for a in aantallen if a.startswith("Gemiddelde")), aantallen[0])
    sym = STANDAARD["symmetrie"] if STANDAARD["symmetrie"] in df_led["Symmetrie"].values else df_led["Symmetrie"].iloc[0]
    cct = "4000 K" if "4000 K" in df_led["CCT"].values else df_led["CCT"].iloc[0]
    return (arm, aantal, sym, cct)


def _kies_aanvullend_kunstlicht(df_int, prefix, scen_id):
    ref_arm, ref_aantal, ref_sym, ref_cct = _referentie_kunstlicht(df_int)

    arm_opties = _opties(df_int["Armatuur_type"])
    arm = st.selectbox(
        "Type armatuur (aanvullend)",
        arm_opties,
        index=_index_van(arm_opties, ref_arm),
        key=f"{prefix}_extra_arm_{scen_id}",
    )

    df_arm = df_int[df_int["Armatuur_type"] == arm]
    aantal_opties = sorted(_opties(df_arm["Aantal"]), key=_dichtheid_volgorde)
    aantal_voorkeur = ref_aantal if arm == ref_arm and ref_aantal in aantal_opties else aantal_opties[0]
    aantal = st.selectbox(
        "Aantal / dichtheid (aanvullend)",
        aantal_opties,
        index=_index_van(aantal_opties, aantal_voorkeur),
        key=f"{prefix}_extra_aantal_{scen_id}_{_schoon(arm)}",
    )

    cct_opties = sorted(df_arm["CCT"].dropna().unique(), key=lambda t: int(str(t).split()[0]))
    cct = st.selectbox(
        "Kleurtemperatuur CCT (aanvullend)",
        cct_opties,
        index=_index_van(cct_opties, ref_cct),
        key=f"{prefix}_extra_cct_{scen_id}_{_schoon(arm)}",
    )

    sym = ref_sym if ref_sym in _opties(df_arm["Symmetrie"]) else _opties(df_arm["Symmetrie"])[0]
    return (arm, aantal, sym, cct)


def _maak_export_tekst(context, huidige_score, advies_per_tijd, tijd_sim, wering_pct, dim_per_zone,
                       score_na, extra_kunst_cfg=None, totaalscore_na=None):
    daglicht = context.get("daglicht")
    kunstlicht = context.get("kunstlicht")
    neem_leerkracht_mee = context.get("neem_leerkracht_mee", True)
    regels = [
        "ONTWERPNOTITIE LICHTANALYSE · B-TOO",
        "=" * 42,
        f"Datum: {datetime.date.today().strftime('%d-%m-%Y')} · Dashboardversie {VERSIE}",
        f"Beoordeelde plekken: {'25 (incl. leerkracht)' if neem_leerkracht_mee else '24 (excl. leerkracht)'}",
        f"Huidige totaalscore (gemiddeld over 09:00, 12:00 en 15:00): {huidige_score:.0f}%",
    ]
    if daglicht:
        regels.append(f"Gevel en raampartij: {daglicht[1]}gevel · {daglicht[0]}")
    if kunstlicht:
        if daglicht:
            regels.append(f"Kunstlicht: {kunstlicht[0]} · {kunstlicht[1]} · {kunstlicht[2]} · {kunstlicht[3]}")
        else:
            regels.append(f"Kunstlicht: {kunstlicht[0]} · {kunstlicht[1]} · {kunstlicht[3]}")
    elif extra_kunst_cfg:
        regels.append(
            f"Aanvullend kunstlicht in simulator: {extra_kunst_cfg[0]} · {extra_kunst_cfg[1]} · {extra_kunst_cfg[3]}"
        )

    volgnr = 1
    if daglicht:
        regels.append(f"\n{volgnr}. ZONWERING EN DAGLICHT")
        volgnr += 1
        for t in TIJDSTIPPEN:
            a = advies_per_tijd[t]
            goed = "niet nodig" if a["wering_goed"] == 0 else f"{a['wering_goed']}% wering (τv ≤ {a['transmissie_goed']}%)"
            regels.append(
                f"  - {t}: hoogste totaalscore bij {a['wering_optimaal']}% wering (τv {a['transmissie_optimaal']}%) | "
                f"geen hoog daglichtongemak (Ev,max ≤ 1250 lx): {goed}"
            )

    regels.append(f"\n{volgnr}. ZONEREGELING (3 ZONES PARALLEL AAN HET RAAM)")
    volgnr += 1
    for t in TIJDSTIPPEN:
        a = advies_per_tijd[t]
        if a["dim_per_zone"]:
            d = a["dim_per_zone"]
            regels.append(
                f"  - {t}: Raamzone {d['Raamzone']}% · Middenzone {d['Middenzone']}% · Gangwand {d['Gangwand']}% "
                f"(indicatieve besparing {a['energiebesparing_pct']:.0f}%)"
            )
        else:
            ov = a["aanvulling_per_zone"]
            regels.append(
                f"  - {t} aan te vullen: Raam +{ov['Raamzone']['eh_tekort']:.0f} lx Eh | "
                f"Midden +{ov['Middenzone']['eh_tekort']:.0f} lx Eh | Gang +{ov['Gangwand']['eh_tekort']:.0f} lx Eh"
            )

    regels.append(f"\n{volgnr}. GETESTE BIJSTURING (OP {tijd_sim})")
    if daglicht:
        regels.append(f"  - Ingestelde zonwering: {wering_pct}% lichtwering (τv = {100 - wering_pct}%)")
    if dim_per_zone:
        regels.append(
            f"  - Ingestelde dimstanden: Raam {dim_per_zone['Raamzone']}% · "
            f"Midden {dim_per_zone['Middenzone']}% · Gang {dim_per_zone['Gangwand']}%"
        )
    regels.append(f"  - Resultaat op {tijd_sim}: {score_na:.0f}% van de werkplekken voldoet")
    if totaalscore_na is not None:
        regels.append(f"  - Totaalscore na bijsturen (over 09:00, 12:00 en 15:00): {totaalscore_na:.0f}%")
    regels.append(
        "\nIndicatief hulpmiddel op basis van DIALux-simulaties van één standaardlokaal; "
        "geen vervanging van een volledig lichtontwerp."
    )
    return "\n".join(regels)


def _kaart_help_html(tekst):
    return (
        '<div class="info-help-btn" tabindex="0" aria-label="Toelichting op deze adviesberekening">?'
        f'<div class="info-help-tooltip">{html_lib.escape(tekst)}</div>'
        "</div>"
    )


def toon_adviesscherm(prefix, lagen_per_tijd, resultaten, toets_ev, toets_ugr, plattegrond_bestand, context):
    df_arch = context["df_arch"]
    df_int = context["df_int"]
    orientatie = context.get("orientatie")
    raam = context.get("raam")
    daglicht = context.get("daglicht")
    kunstlicht = context.get("kunstlicht")
    neem_leerkracht_mee = context.get("neem_leerkracht_mee", True)
    huidige_score = totaalscore(resultaten)
    tijd_actief = st.session_state.get(f"{prefix}_tijd", STANDAARD["tijd"])

    advies_per_tijd = {
        t: bereken_advies_voor_tijdstip(
            lagen_per_tijd[t], t, toets_ev, toets_ugr, neem_leerkracht_mee=neem_leerkracht_mee
        )
        for t in TIJDSTIPPEN
    }

    st.markdown(
        f'<div class="sectie-kop" style="margin-top:0;">1. Ontwerpadvies '
        f'<span style="font-weight:500; font-size:13px; color:#0f172a;">(totaalscore: <b>{huidige_score:.0f}%</b>)</span></div>',
        unsafe_allow_html=True,
    )
    k1, k2 = st.columns(2, gap="medium")

    with k1:
        if daglicht:
            max_opt = max(a["wering_optimaal"] for a in advies_per_tijd.values())
            max_goed = max(a["wering_goed"] for a in advies_per_tijd.values())
            kleur_k1 = "advies-kaart-groen" if max_goed == 0 else ("advies-kaart-oranje" if max_opt <= 50 else "advies-kaart-rood")
            ondertitel_k1 = (
                "Geen wering nodig voor Ev,max ≤ 1250 lx"
                if max_goed == 0 else
                f"Tot {max_opt}% wering voor hoogste score (tot {max_goed}% voor Ev,max ≤ 1250 lx)"
            )

            rijen_zw = ""
            for t in TIJDSTIPPEN:
                a = advies_per_tijd[t]
                opt_txt = "Open (0%)" if a["wering_optimaal"] == 0 else f"<b>{a['wering_optimaal']}%</b> (τv {a['transmissie_optimaal']}%)"
                goed_txt = "Niet nodig" if a["wering_goed"] == 0 else f"{a['wering_goed']}% (τv ≤ {a['transmissie_goed']}%)"
                rijen_zw += f"<tr><td>{t}</td><td>{opt_txt}</td><td>{goed_txt}</td></tr>"

            maatregel = GEVEL_ACTIE.get(orientatie, GEVEL_ACTIE["Zuid"])
            if orientatie == "Noord" and max_goed > 0 and raam and "dakraam" not in str(raam).lower():
                maatregel = "Lichte helderheidswering volstaat; behoud zoveel mogelijk diffuus noorderlicht."

            waarschuwing = ""
            if max_goed >= 80:
                waarschuwing = (
                    f'<div class="waarschuwing">Beperken van hoog daglichtongemak (Ev,max ≤ 1250 lx) vraagt tot {max_goed}% wering (τv ≤ {100 - max_goed}%), '
                    'ten koste van daglicht en uitzicht. Overweeg een andere raampartij of overstek.</div>'
                )

            help_k1 = (
                "Berekent per tijdstip in stappen van 5% wering hoeveel lichtwering de hoogste score geeft "
                "en hoeveel wering nodig is om Ev,max ≤ 1250 lx te halen zonder dat lichtniveaus te ver zakken."
            )

            html_md(
                f"""
                <div class="advies-kaart {kleur_k1}">
                    {_kaart_help_html(help_k1)}
                    <div class="kaart-titel">Zonwering</div>
                    <div class="kaart-ondertitel">{html_lib.escape(ondertitel_k1)} · {html_lib.escape(str(orientatie))}gevel</div>
                    <table class="mini-tabel">
                        <thead><tr><th>Tijd</th><th>Wering voor hoogste score</th><th>Wering voor Ev,max ≤ 1250 lx</th></tr></thead>
                        <tbody>{rijen_zw}</tbody>
                    </table>
                    {waarschuwing}
                    <div class="actie-punt"><b>Maatregel:</b> {maatregel}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            max_ugr = float(max(r["ugr_val"].max() for r in resultaten.values()))
            min_medi = float(resultaten["09:00"]["medi_val"].min())
            kleur_k1 = "advies-kaart-groen" if max_ugr <= 19 else ("advies-kaart-oranje" if max_ugr <= 22 else "advies-kaart-rood")
            ondertitel_k1 = f"Max. UGR {nl(max_ugr)} (norm ≤ 19,0) · min. mEDI 09:00 {min_medi:.0f} lx"
            ugr_actie = (
                "UGR voldoet overal."
                if max_ugr <= 19 else
                f"UGR {nl(max_ugr)} te hoog: gebruik microprismatische panelen of indirecte pendels."
            )
            medi_actie = (
                f"Ochtend-mEDI zakt tot {min_medi:.0f} lx: kies lichte wanden of indirect licht."
                if min_medi < NORM_MEDI_OVERDAG[0] else
                f"Ochtend-mEDI voldoet overal (min. {min_medi:.0f} lx)."
            )
            help_k1 = (
                "Toetst de hoogste berekende UGR over alle tijdstippen tegen de grens ≤ 19,0 en kijkt "
                "of de laagste mEDI om 09:00 de ochtendnorm (≥ 250 lx) haalt."
            )
            html_md(
                f"""
                <div class="advies-kaart {kleur_k1}">
                    {_kaart_help_html(help_k1)}
                    <div class="kaart-titel">Zonwering</div>
                    <div class="kaart-ondertitel">{html_lib.escape(ondertitel_k1)}</div>
                    <div class="actie-punt"><b>Verblinding (UGR):</b> {ugr_actie}</div>
                    <div class="actie-punt"><b>Circadiaan (mEDI 09:00):</b> {medi_actie}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with k2:
        if kunstlicht:
            rijen_dim = ""
            besparingen = []
            alle_tekort = set()
            for t in TIJDSTIPPEN:
                a = advies_per_tijd[t]
                d = a["dim_per_zone"]
                besparingen.append(a["energiebesparing_pct"] or 0.0)
                alle_tekort.update(a["tekort_zones"])
                rijen_dim += (
                    f"<tr><td>{t}</td>"
                    f"<td>{d.get('Raamzone', 100)}%</td>"
                    f"<td>{d.get('Middenzone', 100)}%</td>"
                    f"<td>{d.get('Gangwand', 100)}%</td></tr>"
                )
            gem_besp = float(np.mean(besparingen))
            ondertitel_k2 = (
                f"3 zones ({kunstlicht[0]} · {kunstlicht[1].split()[0]}) · "
                f"ca. -{gem_besp:.0f}% indicatieve besparing"
            )

            if alle_tekort:
                bench_int = benchmark_interieur(df_arch, df_int, daglicht, neem_leerkracht_mee=neem_leerkracht_mee)
                beste = bench_int.iloc[0]
                plaatsing_txt = f", {beste['Plaatsing']}" if "Plaatsing" in beste else ""
                actie_k2 = (
                    f'<b>Jouw gekozen armatuur komt op 100% licht te kort in {", ".join(sorted(alle_tekort))}:</b> '
                    f"best scorende database-optie is <b>{beste['Armatuur']} ({beste['Dichtheid']}{plaatsing_txt})</b> "
                    f"met <b>{beste['Totaalscore']:.0f}%</b> totaalscore."
                )
            else:
                actie_k2 = (
                    f"Het uitgangspunt zijn 3 schakelbare/dimbare armatuurrijen evenwijdig aan het raam; "
                    f"met jouw gekozen <b>{kunstlicht[0]} ({kunstlicht[1]})</b> halen alle zones op deze dimstanden de norm."
                )

            help_k2 = (
                "Het bijsturen kiest geen ander armatuur: het berekent per zone welk deel van jouw gekozen "
                "kunstlichtinstallatie nodig is (na advieswering) om Eh ≥ 500 lx en de tijdstip-mEDI te halen. "
                "Alleen bij een tekort op 100% wordt een database-alternatief genoemd."
            )

            html_md(
                f"""
                <div class="advies-kaart advies-kaart-blauw">
                    {_kaart_help_html(help_k2)}
                    <div class="kaart-titel">Aanvullend kunstlicht</div>
                    <div class="kaart-ondertitel">{html_lib.escape(ondertitel_k2)}</div>
                    <table class="mini-tabel">
                        <thead><tr><th>Tijd</th><th>Raamzone</th><th>Middenzone</th><th>Gangwand</th></tr></thead>
                        <tbody>{rijen_dim}</tbody>
                    </table>
                    <div class="actie-punt">{actie_k2}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            a_foc = advies_per_tijd[tijd_actief]
            rijen_ov = ""
            heeft_tekort = False
            for zone in ZONE_VOLGORDE:
                tek = a_foc["aanvulling_per_zone"].get(zone, {"eh_tekort": 0, "medi_tekort": 0})
                if tek["eh_tekort"] > 0 or tek["medi_tekort"] > 0:
                    heeft_tekort = True
                    val_txt = f"<b>+{tek['eh_tekort']:.0f} lx</b> Eh · +{tek['medi_tekort']:.0f} lx mEDI"
                else:
                    val_txt = "Geen aanvulling nodig"
                rijen_ov += f"<tr><td><b>{zone}</b></td><td>{val_txt}</td></tr>"

            ondertitel_k2 = f"3 schakelbare armatuurrijen · richtwaarden om {tijd_actief}"
            if heeft_tekort:
                advies_tekst = (
                    "Het uitgangspunt zijn 3 schakelbare armatuurrijen parallel aan het raam, "
                    "zodat alleen de zones met een tekort worden bijgelicht."
                )
            else:
                advies_tekst = (
                    "Het uitgangspunt zijn 3 schakelbare armatuurrijen parallel aan het raam; "
                    "op dit tijdstip volstaat het daglicht in alle zones en komen rode plekken door hoog daglichtongemak."
                )

            help_k2 = (
                "Het uitgangspunt zijn 3 zones (rijen parallel aan het raam). Voor het gekozen tijdstip wordt "
                "berekend hoeveel Eh en mEDI er per zone minimaal bij moet ten opzichte van de norm."
            )

            html_md(
                f"""
                <div class="advies-kaart advies-kaart-blauw">
                    {_kaart_help_html(help_k2)}
                    <div class="kaart-titel">Aanvullend kunstlicht</div>
                    <div class="kaart-ondertitel">{html_lib.escape(ondertitel_k2)}</div>
                    <table class="mini-tabel">
                        <thead><tr><th>Zone</th><th>Minimaal aan te vullen</th></tr></thead>
                        <tbody>{rijen_ov}</tbody>
                    </table>
                    <div class="actie-punt">{advies_tekst}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown('<div class="sectie-kop">2. Test je ingrepen</div>', unsafe_allow_html=True)

    sim_links, sim_rechts = st.columns([1.05, 1.45], gap="large", vertical_alignment="top")

    with sim_links:
        st.markdown('<div class="tijd-label">Kies tijdstip om door te rekenen</div>', unsafe_allow_html=True)
        tijd_sim = _render_tijdlijn(prefix, key_suffix="tijd")

        basis_scen_id = f"{prefix}_{orientatie}_{raam}_{kunstlicht}_{neem_leerkracht_mee}"

        extra_kunst_cfg = None
        if not kunstlicht:
            st.markdown('<div class="tijd-label">Aanvullend kunstlicht</div>', unsafe_allow_html=True)
            extra_kunst_cfg = _kies_aanvullend_kunstlicht(df_int, prefix, basis_scen_id)

        actieve_lagen = list(lagen_per_tijd[tijd_sim])
        sim_toets_ugr = toets_ugr
        laag_extra = None
        if extra_kunst_cfg:
            laag_extra = laag_kunstlicht(df_int, *extra_kunst_cfg, toon_symmetrie=False)
            if laag_extra["data"].empty:
                st.warning("Geen simulatiedata gevonden voor deze aanvullende kunstlichtkeuze.")
                laag_extra = None
                extra_kunst_cfg = None
            else:
                actieve_lagen.append(laag_extra)
                sim_toets_ugr = True

        adv_sim = bereken_advies_voor_tijdstip(
            actieve_lagen, tijd_sim, toets_ev, sim_toets_ugr, neem_leerkracht_mee=neem_leerkracht_mee
        )
        heeft_kunst_in_sim = any(l["soort"] == "kunstlicht" for l in actieve_lagen)
        kunst_key_suffix = str(extra_kunst_cfg)

        wering_pct = 0
        if daglicht:
            standaard_zw = adv_sim["wering_optimaal"] if adv_sim["wering_optimaal"] > 0 else adv_sim["wering_goed"]
            wering_pct = st.slider(
                "Zonwering (% lichtwering)",
                min_value=0,
                max_value=95,
                value=int(standaard_zw),
                step=5,
                key=f"zw_{basis_scen_id}_{kunst_key_suffix}",
            )
            st.caption(f"Lichttransmissie gevel: **τv = {100 - wering_pct}%**")

        dim_per_zone = None
        if heeft_kunst_in_sim:
            actief_arm_label = (
                f"{kunstlicht[0]} ({kunstlicht[1].split()[0]})"
                if kunstlicht else
                f"{extra_kunst_cfg[0]} ({extra_kunst_cfg[1].split()[0]})"
            )
            st.caption(f"Zone-dimmen op gekozen installatie: **{actief_arm_label}**")
            d_adv = adv_sim["dim_per_zone"]
            dim_raam = st.slider(
                "Dimmen · Raamzone (%)", 0, 100, int(d_adv.get("Raamzone", 100)), 5,
                key=f"dr_{basis_scen_id}_{kunst_key_suffix}",
            )
            dim_mid = st.slider(
                "Dimmen · Middenzone (%)", 0, 100, int(d_adv.get("Middenzone", 100)), 5,
                key=f"dm_{basis_scen_id}_{kunst_key_suffix}",
            )
            dim_gang = st.slider(
                "Dimmen · Gangwand (%)", 0, 100, int(d_adv.get("Gangwand", 100)), 5,
                key=f"dg_{basis_scen_id}_{kunst_key_suffix}",
            )
            dim_per_zone = {"Raamzone": dim_raam, "Middenzone": dim_mid, "Gangwand": dim_gang}

        res_voor = resultaten[tijd_sim]
        score_voor = percentage_groen(res_voor)

        lagen_na = pas_bijsturen_toe(actieve_lagen, wering_pct=wering_pct, dim_per_zone=dim_per_zone)
        lagen_na_eval = _lagen_voor_analyse(lagen_na, neem_leerkracht_mee=neem_leerkracht_mee)
        totaal_na_eval = tel_lagen_op(lagen_na_eval)
        res_na_eval = pd.concat([totaal_na_eval, beoordeel(totaal_na_eval, tijd_sim, toets_ev, sim_toets_ugr)], axis=1).reset_index()
        score_na = percentage_groen(res_na_eval)

        totaal_na_volledig = tel_lagen_op(lagen_na)
        res_na_volledig = pd.concat([totaal_na_volledig, beoordeel(totaal_na_volledig, tijd_sim, toets_ev, sim_toets_ugr)], axis=1).reset_index()

        lagen_bijgestuurd_dag = {}
        for t in TIJDSTIPPEN:
            lagen_t = list(lagen_per_tijd[t]) + ([laag_extra] if laag_extra else [])
            lagen_bijgestuurd_dag[t] = pas_bijsturen_toe(lagen_t, wering_pct=wering_pct, dim_per_zone=dim_per_zone)
        res_bijgestuurd_dag = beoordeel_alle_tijdstippen(
            lagen_bijgestuurd_dag, toets_ev, sim_toets_ugr, neem_leerkracht_mee=neem_leerkracht_mee
        )
        totaalscore_na = totaalscore(res_bijgestuurd_dag)

        m1, m2, m3 = st.columns(3)
        m1.metric(f"Huidig {tijd_sim}", f"{score_voor:.0f}%")
        m2.metric(f"Na bijsturen {tijd_sim}", f"{score_na:.0f}%", delta=f"{score_na - score_voor:+.0f}%")
        m3.metric("Totaalscore na bijsturen", f"{totaalscore_na:.0f}%", delta=f"{totaalscore_na - huidige_score:+.0f}%")

        if breed(st.button, "Bewaar bijgestuurde variant", key=f"{prefix}_var_bewaar_bijsturing"):
            bestaand = [v["naam"] for v in st.session_state.get("varianten", [])]
            basisnaam = _auto_naam(daglicht, kunstlicht) + " · bijgestuurd"
            naam_uniek = basisnaam if basisnaam not in bestaand else f"{basisnaam} ({len(bestaand) + 1})"
            bewaar_variant(
                naam_uniek, context, toets_ev, sim_toets_ugr,
                bijsturing={
                    "wering_pct": int(wering_pct),
                    "dim_per_zone": {k: int(v) for k, v in dim_per_zone.items()} if dim_per_zone else None,
                    "extra_kunst": list(extra_kunst_cfg) if extra_kunst_cfg else None,
                },
            )
            st.toast(f"Opgeslagen: {naam_uniek}")

    with sim_rechts:
        teken_plattegrond(
            res_na_volledig,
            plattegrond_bestand,
            toets_ev,
            sim_toets_ugr,
            tijdstip=tijd_sim,
            orientatie=orientatie,
            max_breedte=480,
            neem_leerkracht_mee=neem_leerkracht_mee,
        )
        st.markdown(status_balk_html(f"Na bijsturen {tijd_sim}", res_na_eval), unsafe_allow_html=True)

    st.markdown('<div class="sectie-kop">3. Top 3 best scorende varianten in de database</div>', unsafe_allow_html=True)
    if not kunstlicht:
        bench = benchmark_architect(df_arch, orientatie, neem_leerkracht_mee=neem_leerkracht_mee)
    else:
        bench = benchmark_interieur(df_arch, df_int, daglicht, neem_leerkracht_mee=neem_leerkracht_mee)

    rang = zoek_rang(bench, context)
    if rang:
        st.caption(f"Jouw keuze: plaats {rang[0]} van {rang[1]}.")

    top3 = bench.head(3)
    breed(
        st.dataframe,
        top3,
        hide_index=True,
        column_config={
            "Totaalscore": st.column_config.NumberColumn("Totaalscore", format="%.0f%%"),
            "09:00": st.column_config.NumberColumn("09:00", format="%.0f%%"),
            "12:00": st.column_config.NumberColumn("12:00", format="%.0f%%"),
            "15:00": st.column_config.NumberColumn("15:00", format="%.0f%%"),
            "Zwakste tijdstip": st.column_config.NumberColumn("Zwakste tijdstip", format="%.0f%%"),
        },
    )
    if (top3["Zwakste tijdstip"] < 20).any():
        st.caption(
            "Let op: een hoge totaalscore kan een tijdstip met bijna 0% verbergen (zie Zwakste tijdstip)."
        )

    notitie = _maak_export_tekst(
        context, huidige_score, advies_per_tijd, tijd_sim, wering_pct, dim_per_zone, score_na,
        extra_kunst_cfg, totaalscore_na,
    )
    st.download_button(
        label="Download ontwerpsamenvatting (.txt)",
        data=notitie,
        file_name="B-too_lichtadvies_samenvatting.txt",
        mime="text/plain",
        key=f"{prefix}_download_notitie",
    )


# =====================================================================
# 8b. HUMAN CENTRIC LIGHTING
# =====================================================================
def toon_hcl_overzicht(context):
    kunstlicht = context.get("kunstlicht")
    daglicht = context.get("daglicht")

    st.markdown('<div class="sectie-kop" style="margin-top:0;">1. Dagritme over de schooldag</div>', unsafe_allow_html=True)
    st.caption(
        "Elektrisch licht vult daglicht aan en beweegt mee met kleur en intensiteit van het dagritme, "
        "zodat de biologische klok beter loopt en leerlingen prettiger en alerter kunnen focussen. "
        "Indicatieve richtwaarden; gesimuleerd zijn 3000, 4000 en 6500 K."
    )

    dag_kols = st.columns(3, gap="medium")
    for kol, fase in zip(dag_kols, HCL_DAGRITME):
        cct_k = fase["cct_klasse"]
        with kol:
            html_md(
                f"""
                <div class="advies-kaart cct-{cct_k}">
                    <div class="hcl-dag-label">{fase['dagdeel']}</div>
                    <div class="kaart-titel">{fase['titel']}</div>
                    <div style="margin:6px 0 8px;">
                        <span class="cct-badge cct-badge-{cct_k}">{fase['cct']}</span>
                    </div>
                    <div class="actie-punt"><b>Wat het doet:</b> {fase['kern']}</div>
                    <div class="actie-punt"><b>Richtlijn:</b> {fase['richtlijn']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    html_md(
        """
        <div class="hcl-transitie-balk">
            <span>Koeler &amp; actiever (ochtend)</span>
            <span>Beweegt mee met daglicht, kleur en intensiteit</span>
            <span>Warmer &amp; rustiger (namiddag)</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="sectie-kop">2. Bedieningspaneel leerkracht · lichtstanden per activiteit</div>', unsafe_allow_html=True)
    st.caption("De leerkracht kiest op een wandpaneel een lichtstand per activiteit.")

    stand_kols = st.columns(2, gap="medium")
    for idx, stand in enumerate(HCL_STANDEN):
        cct_k = stand["cct_klasse"]
        with stand_kols[idx % 2]:
            html_md(
                f"""
                <div class="advies-kaart cct-{cct_k}" style="margin-bottom:12px;">
                    <div class="kaart-titel">{stand['naam']}</div>
                    <div style="margin:6px 0 8px;">
                        <span class="cct-badge cct-badge-{cct_k}">{stand['cct']}</span>
                    </div>
                    <div class="actie-punt"><b>Wanneer gebruiken:</b> {stand['wanneer']}</div>
                    <div class="actie-punt"><b>Effect in de klas:</b> {stand['effect']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


# =====================================================================
# 8c. VARIANTEN OPSLAAN & VERGELIJKEN
# =====================================================================
def _auto_naam(daglicht, kunstlicht):
    delen = []
    if daglicht:
        delen.append(f"{daglicht[1]} · {daglicht[0]}")
    if kunstlicht:
        if daglicht:
            delen.append(f"{kunstlicht[0]} · {kunstlicht[1].split()[0]} · {kunstlicht[2]} · {kunstlicht[3]}")
        else:
            delen.append(f"{kunstlicht[0]} · {kunstlicht[1].split()[0]} · {kunstlicht[3]}")
    return " + ".join(delen) or "Variant"


def _uniek_naam(naam):
    bestaand = [v["naam"] for v in st.session_state.get("varianten", [])]
    return naam if naam not in bestaand else f"{naam} ({len(bestaand) + 1})"


def bewaar_variant(naam, context, toets_ev, toets_ugr, bijsturing=None):
    if "varianten" not in st.session_state:
        st.session_state["varianten"] = []
    bijsturing = bijsturing or {}
    st.session_state["varianten"].append({
        "naam": naam,
        "daglicht": context.get("daglicht"),
        "kunstlicht": context.get("kunstlicht"),
        "orientatie": context.get("orientatie"),
        "toets_ev": toets_ev,
        "toets_ugr": toets_ugr,
        "wering_pct": bijsturing.get("wering_pct"),
        "dim_per_zone": bijsturing.get("dim_per_zone"),
        "extra_kunst": bijsturing.get("extra_kunst"),
    })


def _herstel_variant(v):
    for sleutel in ("daglicht", "kunstlicht", "extra_kunst"):
        if v.get(sleutel):
            v[sleutel] = tuple(v[sleutel])
    return v


def _bijsturing_tekst(v):
    delen = []
    if v.get("wering_pct"):
        delen.append(f"wering {v['wering_pct']}%")
    if v.get("dim_per_zone"):
        d = v["dim_per_zone"]
        delen.append(f"dim {d.get('Raamzone', 100)}/{d.get('Middenzone', 100)}/{d.get('Gangwand', 100)}%")
    if v.get("extra_kunst"):
        delen.append(f"extra {v['extra_kunst'][0]}")
    return " · ".join(delen) if delen else "geen"


def evalueer_variant(v, df_arch, df_int, neem_leerkracht_mee=True):
    lagen = {}
    for t in TIJDSTIPPEN:
        lagen_t = bouw_lagen(t, df_arch, df_int, daglicht=v["daglicht"], kunstlicht=v["kunstlicht"])
        if v.get("extra_kunst"):
            lagen_t.append(laag_kunstlicht(df_int, *v["extra_kunst"], toon_symmetrie=False))
        lagen[t] = lagen_t
    if controleer_lagen(lagen):
        return None
    if v.get("wering_pct") or v.get("dim_per_zone"):
        lagen = {
            t: pas_bijsturen_toe(l, wering_pct=v.get("wering_pct") or 0, dim_per_zone=v.get("dim_per_zone"))
            for t, l in lagen.items()
        }
    return lagen, beoordeel_alle_tijdstippen(
        lagen, v["toets_ev"], v["toets_ugr"], neem_leerkracht_mee=neem_leerkracht_mee
    )


def plattegrond_voor_variant(v):
    if v["kunstlicht"]:
        return plattegrond_voor_armatuur(v["kunstlicht"][0], v["kunstlicht"][1])
    return plattegrond_voor_raam(v["daglicht"][0])


def toon_varianten_beheer():
    varianten = st.session_state.get("varianten", [])
    with st.expander(f"Varianten beheren ({len(varianten)} opgeslagen): verwijderen, exporteren, importeren"): 
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            if varianten:
                te_verwijderen = st.selectbox("Verwijder variant", [v["naam"] for v in varianten], key="vgl_verwijder_keuze")
                k1, k2 = st.columns(2)
                if breed(k1.button, "Verwijder", key="vgl_verwijder_knop"):
                    st.session_state["varianten"] = [v for v in varianten if v["naam"] != te_verwijderen]
                    st.session_state.pop("vgl_selectie", None)
                    st.rerun()
                if breed(k2.button, "Alles wissen", key="vgl_wis_alles"):
                    st.session_state["varianten"] = []
                    st.session_state.pop("vgl_selectie", None)
                    st.rerun()
            else:
                st.caption("Nog geen varianten opgeslagen.")
        with c2:
            if varianten:
                st.download_button(
                    "Exporteer varianten (.json)",
                    json.dumps(varianten, ensure_ascii=False, indent=2),
                    "B-too_varianten.json",
                    "application/json",
                    key="vgl_export_json",
                )
            upload = st.file_uploader("Importeer varianten (.json)", type="json", key="vgl_import")
            if upload is not None:
                sleutel = f"{upload.name}_{upload.size}"
                if st.session_state.get("vgl_import_gedaan") != sleutel:
                    try:
                        data = json.loads(upload.getvalue().decode("utf-8"))
                        nieuw = [
                            _herstel_variant(v) for v in data
                            if isinstance(v, dict) and "naam" in v and "toets_ev" in v and "toets_ugr" in v
                            and (v.get("daglicht") or v.get("kunstlicht"))
                        ]
                    except (ValueError, TypeError):
                        nieuw = []
                    st.session_state["vgl_import_gedaan"] = sleutel
                    if nieuw:
                        st.session_state.setdefault("varianten", [])
                        for v in nieuw:
                            v["naam"] = _uniek_naam(v["naam"])
                            st.session_state["varianten"].append(v)
                        st.session_state.pop("vgl_selectie", None)
                        st.rerun()
                    else:
                        st.error("Geen geldige varianten gevonden in dit bestand.")


def toon_vergelijking(df_arch, df_int, neem_leerkracht_mee=True):
    toon_varianten_beheer()
    varianten = st.session_state.get("varianten", [])
    if len(varianten) < 2:
        st.info(f"{len(varianten)} variant(en) opgeslagen. Bewaar er minstens 2 om te vergelijken.")
        for v in varianten:
            st.caption(f"• {v['naam']}")
        return

    namen = [v["naam"] for v in varianten]
    gekozen = st.multiselect(
        "Varianten om te vergelijken (max. 3)",
        namen,
        default=namen[:3],
        max_selections=3,
        key="vgl_selectie",
    )
    sel = [v for v in varianten if v["naam"] in gekozen]
    if len(sel) < 2:
        st.warning("Kies minstens 2 varianten.")
        return

    evals = {
        v["naam"]: evalueer_variant(v, df_arch, df_int, neem_leerkracht_mee=neem_leerkracht_mee)
        for v in sel
    }
    ongeldig = [n for n, e in evals.items() if e is None]
    if ongeldig:
        st.warning("Geen (geldige) simulatiedata voor: " + ", ".join(ongeldig))
    sel = [v for v in sel if evals[v["naam"]] is not None]
    if len(sel) < 2:
        return

    rijen = []
    for v in sel:
        _, res = evals[v["naam"]]
        rijen.append({
            "Variant": v["naam"],
            "Totaalscore": totaalscore(res),
            **{t: percentage_groen(res[t]) for t in TIJDSTIPPEN},
            "Max. onvoldoende werkplekken": max(tel_statussen(res[t])[2] for t in TIJDSTIPPEN),
            "Bijsturing": _bijsturing_tekst(v),
        })
    df_vgl = pd.DataFrame(rijen)
    beste = int(df_vgl["Totaalscore"].idxmax())
    ref = rijen[0]["Totaalscore"]

    kols = st.columns(len(sel), gap="medium")
    for i, (kol, rij) in enumerate(zip(kols, rijen)):
        kol.metric(
            rij["Variant"] + (" (hoogste score)" if i == beste else ""),
            f"{rij['Totaalscore']:.0f}%",
            delta="Referentie" if i == 0 else f"{rij['Totaalscore'] - ref:+.0f}% t.o.v. {sel[0]['naam'][:18]}",
            delta_color="off" if i == 0 else "normal",
        )

    breed(
        st.dataframe,
        df_vgl,
        hide_index=True,
        column_config={
            "Totaalscore": st.column_config.NumberColumn("Totaalscore", format="%.0f%%"),
            "09:00": st.column_config.NumberColumn("09:00", format="%.0f%%"),
            "12:00": st.column_config.NumberColumn("12:00", format="%.0f%%"),
            "15:00": st.column_config.NumberColumn("15:00", format="%.0f%%"),
        },
    )

    st.markdown('<div class="sectie-kop">Plattegronden &amp; DIALux-visualisaties naast elkaar</div>', unsafe_allow_html=True)
    tijd = _render_tijdlijn("vgl", key_suffix="tijd")
    kols = st.columns(len(sel), gap="medium")
    for kol, v in zip(kols, sel):
        lagen_v, res_v = evals[v["naam"]]
        with kol:
            st.markdown(f'<div class="kaart-titel">{v["naam"]}</div>', unsafe_allow_html=True)
            teken_plattegrond(
                res_v[tijd],
                plattegrond_voor_variant(v),
                v["toets_ev"],
                v["toets_ugr"],
                tijdstip=tijd,
                orientatie=v["orientatie"],
                max_breedte=360,
                neem_leerkracht_mee=neem_leerkracht_mee,
            )
            g = tel_statussen(res_v[tijd])[0]
            st.caption(f"{g} van {len(res_v[tijd])} werkplekken voldoen om {tijd}")

            st.markdown('<div class="sectie-kop" style="margin-top:8px;">DIALux-visualisatie</div>', unsafe_allow_html=True)
            toon_visualisaties(lagen_v[tijd])

    st.divider()
    st.download_button(
        "Download vergelijking (.csv)",
        df_vgl.round(1).to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
        "B-too_variantenvergelijking.csv",
        "text/csv",
        key="vgl_download_csv",
    )


# =====================================================================
# 9. HET DASHBOARD
# =====================================================================
def toon_dashboard(prefix, naam, lagen_per_tijd, toets_ev, toets_ugr, plattegrond_bestand, context, uitleg=None):
    fout = controleer_lagen(lagen_per_tijd)
    if fout:
        st.warning(fout)
        return

    neem_leerkracht_mee = context.get("neem_leerkracht_mee", True)
    heeft_beide_lagen = bool(context.get("daglicht")) and bool(context.get("kunstlicht"))

    with st.sidebar:
        st.divider()
        st.markdown('<div class="sidebar-kop-eerste">Varianten</div>', unsafe_allow_html=True)
        standaard_naam = _auto_naam(context.get("daglicht"), context.get("kunstlicht"))
        var_naam = st.text_input(
            "Naam variant",
            value=standaard_naam,
            key=f"{prefix}_var_naam_{_schoon(standaard_naam)}",
        )
        if breed(st.button, "Bewaar als variant", key=f"{prefix}_var_bewaar"):
            naam_uniek = _uniek_naam(var_naam)
            bewaar_variant(naam_uniek, context, toets_ev, toets_ugr)
            st.toast(f"Opgeslagen: {naam_uniek}")
        st.caption(f"{len(st.session_state.get('varianten', []))} variant(en) opgeslagen")

    resultaten = beoordeel_alle_tijdstippen(
        lagen_per_tijd, toets_ev, toets_ugr, neem_leerkracht_mee=neem_leerkracht_mee
    )
    score = totaalscore(resultaten)
    orientatie = context.get("orientatie")

    tab_key = f"{prefix}_actieve_tab"
    if tab_key not in st.session_state:
        st.session_state[tab_key] = "resultaat"
    actieve_tab = st.session_state[tab_key]

    n_var = len(st.session_state.get("varianten", []))
    tabs = [
        ("resultaat", "Resultaat & Plattegrond"),
        ("advies", "Ontwerpadvies & Bijsturen"),
        ("vergelijk", f"Vergelijk varianten ({n_var})"),
        ("hcl", "Human Centric Lighting"),
    ]
    st.markdown('<div class="browser-tabs-anker"></div>', unsafe_allow_html=True)
    for kolom, (sleutel, label) in zip(st.columns(4, gap="small"), tabs):
        with kolom:
            if breed(
                st.button,
                label,
                key=f"{prefix}_tab_btn_{sleutel}",
                type="primary" if actieve_tab == sleutel else "secondary",
            ):
                st.session_state[tab_key] = sleutel
                st.rerun()

    if heeft_beide_lagen:
        html_md(
            '<div class="waarschuwing" style="margin-top:2px; margin-bottom:14px;">'
            '<b>Let op bij gecombineerde simulatie (daglicht + kunstlicht):</b> er is een verhoogde kans op '
            'verblinding en visueel ongemak door het samenspel van dag- en kunstlicht. <b>Ev,max</b> (daglicht) en '
            '<b>UGR</b> (kunstlicht) zijn afzonderlijke grootheden die niet zomaar als één gecombineerde norm '
            'gebruikt kunnen worden; beide worden apart getoetst en beïnvloeden de kleur van de stippen '
            '(<b>licht_oranje</b> / <b>licht_rood</b> zodra één van beide overschreden wordt).'
            '</div>'
        )

    if actieve_tab == "resultaat":
        hoofd_links, rechts = st.columns([2.75, 1.25], gap="large", vertical_alignment="top")

        with hoofd_links:
            kol_score, kol_kaart = st.columns([0.82, 2.18], gap="medium", vertical_alignment="top")
            plattegrond_vak = kol_kaart.container()

            st.markdown('<div class="tijd-label">Tijdstip van de dag</div>', unsafe_allow_html=True)
            tijd = _render_tijdlijn(prefix, key_suffix="tijd")

            res = resultaten[tijd]
            with kol_score:
                st.markdown(
                    maak_totaalscore_kaart(score, resultaten, neem_leerkracht_mee=neem_leerkracht_mee),
                    unsafe_allow_html=True,
                )
            with plattegrond_vak:
                teken_plattegrond(
                    res,
                    plattegrond_bestand,
                    toets_ev,
                    toets_ugr,
                    tijdstip=tijd,
                    orientatie=orientatie,
                    neem_leerkracht_mee=neem_leerkracht_mee,
                )

            st.markdown(
                status_balk_html(
                    tijd, res,
                    tip="Beweeg over een stip voor details",
                ),
                unsafe_allow_html=True,
            )
            if uitleg:
                st.caption(uitleg)

            with st.expander("Waarden per werkplek (tabel en export)"): 
                plek_df = maak_plek_tabel(resultaten, toets_ev, toets_ugr)
                breed(st.dataframe, plek_df[plek_df["Tijdstip"] == tijd].drop(columns="Tijdstip"), hide_index=True)
                st.download_button(
                    "Download alle tijdstippen (.csv)",
                    plek_df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                    "B-too_waarden_per_werkplek.csv",
                    "text/csv",
                    key=f"{prefix}_download_plekken",
                )

            with st.expander("Specificaties lokaal & gekozen systemen"): 
                st.markdown(maak_specificaties_kaart(context), unsafe_allow_html=True)

        with rechts:
            st.markdown(maak_legenda(naam, tijd, toets_ev, toets_ugr), unsafe_allow_html=True)
            st.markdown('<div class="sectie-kop">DIALux-visualisatie</div>', unsafe_allow_html=True)
            toon_visualisaties(lagen_per_tijd[tijd])

    elif actieve_tab == "advies":
        toon_adviesscherm(
            prefix=prefix,
            lagen_per_tijd=lagen_per_tijd,
            resultaten=resultaten,
            toets_ev=toets_ev,
            toets_ugr=toets_ugr,
            plattegrond_bestand=plattegrond_bestand,
            context=context,
        )

    elif actieve_tab == "vergelijk":
        toon_vergelijking(context["df_arch"], context["df_int"], neem_leerkracht_mee=neem_leerkracht_mee)

    else:
        toon_hcl_overzicht(context)


# =====================================================================
# 10. ZIJBALK: INVOER SITUATIE
# =====================================================================
def kies_orientatie(df_arch, prefix):
    ori_opties = _opties(df_arch["Oriëntatie"], VOLGORDE_ORIENTATIE)
    return st.sidebar.selectbox(
        "Geveloriëntatie",
        ori_opties,
        index=_index_van(ori_opties, STANDAARD["orientatie"]),
        key=f"{prefix}_orientatie",
        help="Windrichting waarop de raamgevel georiënteerd is.",
    )


def kies_raam(df_arch, prefix):
    raam_opties = _opties(df_arch["Raam_type"])
    return st.sidebar.selectbox(
        "Raampartij",
        raam_opties,
        index=_index_van(raam_opties, STANDAARD["raam"]),
        key=f"{prefix}_raam",
        help="Geometrie van de daglichtopening in gevel en/of dak.",
    )


def pagina_architect(df_arch, df_int, neem_leerkracht_mee=True):
    st.sidebar.markdown('<div class="sidebar-kop">Gebouwontwerp (daglicht)</div>', unsafe_allow_html=True)
    orientatie = kies_orientatie(df_arch, "arch")
    raam = kies_raam(df_arch, "arch")

    daglicht = (raam, orientatie)
    lagen_per_tijd = {t: bouw_lagen(t, df_arch, None, daglicht=daglicht) for t in TIJDSTIPPEN}
    context = {
        "df_arch": df_arch,
        "df_int": df_int,
        "orientatie": orientatie,
        "raam": raam,
        "daglicht": daglicht,
        "kunstlicht": None,
        "neem_leerkracht_mee": neem_leerkracht_mee,
    }
    toon_dashboard(
        "arch",
        "Architectuur",
        lagen_per_tijd,
        toets_ev=True,
        toets_ugr=False,
        plattegrond_bestand=plattegrond_voor_raam(raam),
        context=context,
    )


def pagina_interieur(df_arch, df_int, neem_leerkracht_mee=True):
    st.sidebar.markdown('<div class="sidebar-kop">Daglicht uit architectuur (optioneel)</div>', unsafe_allow_html=True)
    met_daglicht = st.sidebar.checkbox(
        "Daglicht uit architectuur meenemen",
        value=False,
        key="int_daglicht",
        help=(
            "Tel het daglicht van de gekozen gevel en raampartij op bij jouw kunstlichtplan. "
            "Let op: bij een combinatie stijgt de kans op verblinding/ongemak en zijn Ev,max en UGR "
            "niet zomaar als samengestelde norm te gebruiken."
        ),
    )
    daglicht = None
    orientatie = None
    raam = None
    if met_daglicht:
        st.sidebar.caption(
            "Let op: bij daglicht + kunstlicht is er meer kans op verblinding; Ev,max en UGR worden apart getoetst."
        )
        orientatie = kies_orientatie(df_arch, "int_dag")
        raam = kies_raam(df_arch, "int_dag")
        daglicht = (raam, orientatie)

    st.sidebar.markdown('<div class="sidebar-kop">Kunstlichtplan (armaturen)</div>', unsafe_allow_html=True)
    arm_opties = _opties(df_int["Armatuur_type"])
    armatuur = st.sidebar.selectbox(
        "Type armatuur",
        arm_opties,
        index=_index_van(arm_opties, STANDAARD["armatuur"]),
        key="int_armatuur",
    )
    df_arm = df_int[df_int["Armatuur_type"] == armatuur]
    aantal_opties = sorted(_opties(df_arm["Aantal"]), key=_dichtheid_volgorde)
    aantal = st.sidebar.selectbox("Aantal armaturen", aantal_opties, key=f"int_aantal_{_schoon(armatuur)}")

    sym_opties = _opties(df_arm["Symmetrie"])
    if met_daglicht:
        symmetrie = st.sidebar.selectbox(
            "Lichtverdeling (symmetrisch / asymmetrisch)",
            sym_opties,
            index=_index_van(sym_opties, STANDAARD["symmetrie"]),
            key="int_symmetrie",
            help="Asymmetrische verdeling vult daglicht aan waar het te kort schiet.",
        )
    else:
        symmetrie = STANDAARD["symmetrie"] if STANDAARD["symmetrie"] in sym_opties else sym_opties[0]

    st.sidebar.markdown('<div class="sidebar-kop">Lichtkleur</div>', unsafe_allow_html=True)
    cct_opties = sorted(df_int["CCT"].unique(), key=lambda t: int(t.split()[0]))
    cct = st.sidebar.selectbox(
        "Kleurtemperatuur (CCT)",
        cct_opties,
        index=_index_van(cct_opties, STANDAARD["cct"]),
        key="int_cct",
        help="Hoger (6500 K) geeft meer biologisch effect (mEDI); lager (3000 K) geeft warmer licht.",
    )

    kunstlicht = (armatuur, aantal, symmetrie, cct)
    lagen_per_tijd = {
        t: bouw_lagen(t, df_arch, df_int, daglicht=daglicht, kunstlicht=kunstlicht)
        for t in TIJDSTIPPEN
    }

    if daglicht:
        naam, uitleg = "Interieur + daglicht", None
    else:
        naam = "Interieur"
        uitleg = (
            "Zonder meegenomen daglicht is het kunstlicht de hele dag gelijk; het tijdstip bepaalt alleen de mEDI-norm."
        )

    context = {
        "df_arch": df_arch,
        "df_int": df_int,
        "orientatie": orientatie,
        "raam": raam,
        "daglicht": daglicht,
        "kunstlicht": kunstlicht,
        "neem_leerkracht_mee": neem_leerkracht_mee,
    }
    toon_dashboard(
        "int",
        naam,
        lagen_per_tijd,
        toets_ev=bool(daglicht),
        toets_ugr=True,
        plattegrond_bestand=plattegrond_voor_armatuur(armatuur, aantal),
        context=context,
        uitleg=uitleg,
    )


# =====================================================================
# 10b. WELKOMSTSCHERM
# =====================================================================
def toon_welkomstscherm():
    html_md(
        """
        <div class="advies-kaart advies-kaart-zwart" style="padding: 16px 22px; margin-top: 12px; margin-bottom: 18px;">
            <div class="kaart-titel" style="font-size: 17px; margin-bottom: 6px;">Licht als onderdeel van een gezonde leeromgeving</div>
            <div style="font-size: 13px; line-height: 1.5; color: #0f172a;">
                Goed licht is essentieel voor een prettige en effectieve leeromgeving. Het ondersteunt leerlingen bij hun concentratie, alertheid en welzijn. Daarbij speelt daglicht een belangrijke rol: het natuurlijke verloop van daglicht helpt het bioritme te ondersteunen en draagt bij aan een gezond dag-nachtritme.<br><br>
                In dit dashboard onderzoek je hoe daglicht en kunstverlichting samen een optimaal lichtklimaat in het klaslokaal kunnen creëren. Je bekijkt hoe lichtsterkte, kleurtemperatuur en zonwering gedurende de dag veranderen en hoe je deze kunt afstemmen op verschillende onderwijsactiviteiten. Zo ontdek je hoe een doordacht lichtontwerp bijdraagt aan visueel comfort, een prettige leeromgeving en betere omstandigheden om te leren.
            </div>
        </div>
        """
    )

    c1, c2, c3 = st.columns(3, gap="large")
    stappen = [
        (
            c1, "advies-kaart-groen",
            "1. Instellingen in de zijbalk",
            "Kies <b>Architect</b> of <b>Interieurontwerper</b>, stel oriëntatie, raam of armatuur in en bepaal of de leerkracht meedoet.",
        ),
        (
            c2, "advies-kaart-oranje",
            "2. Resultaat per werkplek",
            "Bekijk op 09:00, 12:00 en 15:00 de plattegrond en scores op <b>Eh</b>, <b>mEDI</b>, <b>Ev,max</b> en <b>UGR</b>.",
        ),
        (
            c3, "advies-kaart-blauw",
            "3. Bijsturen & vergelijken",
            "Test zonwering en zone-dimmen onder <b>Ontwerpadvies &amp; Bijsturen</b> en vergelijk opgeslagen varianten.",
        ),
    ]
    for kol, klasse, titel, tekst in stappen:
        with kol:
            html_md(
                f'<div class="advies-kaart {klasse}"><div class="kaart-titel">{titel}</div>'
                f'<div class="actie-punt">{tekst}</div></div>'
            )

    st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

    html_md(
        """
        <div class="advies-kaart advies-kaart-geel" style="padding: 14px 20px; margin-bottom: 18px;">
            <div class="kaart-titel" style="margin-bottom: 4px;">Waarom een apart tabblad Human Centric Lighting?</div>
            <div style="font-size: 13px; line-height: 1.5; color: #0f172a;">
                De hoofdsimulaties toetsen vaste tijdstippen en kleurtemperaturen. In de praktijk vraagt het dagritme
                en de afwisseling van lesactiviteiten (opstarten, focus, rust) ook om dynamische sturing op kleur en
                intensiteit. Dat kader staat overzichtelijk bij elkaar op het tabblad <b>Human Centric Lighting</b>.
            </div>
        </div>
        """
    )

    html_md(
        """
        <div class="advies-kaart advies-kaart-zwart" style="padding: 14px 20px; margin-bottom: 18px;">
            <div class="kaart-titel" style="margin-bottom: 4px;">Disclaimers</div>
            <ul class="disclaimer-lijst">
                <li><b>Standaardlokaal &amp; één dag:</b> gebaseerd op DIALux-simulaties voor <b>één dag in het jaar</b> (21/09/2026) in Eindhoven, zonder rekening te houden met <b>het weer</b>.</li>
                <li><b>Vaste aannames:</b> afwijkende ruimtes, armaturen, meubilair, gevelvormgevingen of omgevingsbebouwing zijn niet apart doorgerekend.</li>
                <li><b>Indicatief bijsturen:</b> zonwering, zone-dimmen en besparingen zijn vereenvoudigde wat-als-inschattingen en geen vervanging van een volledig lichtontwerp.</li>
            </ul>
        </div>
        """
    )

    if st.button("Start met analyseren", type="primary"):
        st.session_state["toon_intro"] = False
        st.rerun()


# =====================================================================
# 11. HOOFDPROGRAMMA
# =====================================================================
def main():
    st.set_page_config(page_title="Interactief Lichtontwerp Dashboard — B-too", layout="wide")
    st.markdown(PAGINA_CSS, unsafe_allow_html=True)

    kol1, kol2 = st.sidebar.columns(2)
    for kolom, stam in ((kol1, "logo_tue"), (kol2, "logo_btoo")):
        with kolom:
            bestand = zoek_afbeelding(stam)
            if bestand:
                breed(st.image, str(STATIC / bestand))
            else:
                st.caption(f"Plaats {stam}.png in /static")
    st.sidebar.divider()

    st.title("Interactief Lichtontwerp Dashboard — B-too")

    try:
        df_arch, df_int = laad_data()
    except FileNotFoundError:
        st.error(
            "De data is niet gevonden. Draai eerst `clean_data.py` en zet de .pkl-bestanden "
            "in dezelfde map als deze tool."
        )
        st.stop()

    if "toon_intro" not in st.session_state:
        st.session_state["toon_intro"] = True

    if breed(st.sidebar.button, "Uitleg & startscherm", key="btn_toon_intro"):
        st.session_state["toon_intro"] = True
        st.rerun()

    if st.session_state["toon_intro"]:
        toon_welkomstscherm()
        return

    st.sidebar.markdown('<div class="sidebar-kop-eerste">Discipline</div>', unsafe_allow_html=True)
    rol = st.sidebar.radio(
        "Discipline",
        ["Architect (daglicht)", "Interieurontwerper (kunstlicht)"],
        label_visibility="collapsed",
        key="rol",
    )

    neem_leerkracht_mee = st.sidebar.checkbox(
        "Leerkracht meenemen in analyse",
        value=True,
        key="neem_leerkracht_mee",
        help="Vink uit om alleen de 24 leerlingplekken te beoordelen.",
    )

    if rol.startswith("Architect"):
        pagina_architect(df_arch, df_int, neem_leerkracht_mee=neem_leerkracht_mee)
    else:
        pagina_interieur(df_arch, df_int, neem_leerkracht_mee=neem_leerkracht_mee)

    st.markdown(
        f'<div class="voet">B-too · TU/e · versie {VERSIE} · Indicatief hulpmiddel (DIALux, standaardlokaal).</div>',
        unsafe_allow_html=True,
    )


main()
