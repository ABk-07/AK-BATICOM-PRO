import streamlit as st
import sqlite3
import hashlib
import hmac
import time
import json
from pathlib import Path
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from xml.sax.saxutils import escape

import pandas as pd
from num2words import num2words

from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer,
    Table, TableStyle, Image, KeepTogether
)
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# ==================================================
# CONFIGURATION
# ==================================================

BASE = Path(__file__).resolve().parent
DB = BASE / "ak_baticom.db"
LOGO = BASE / "assets" / "logo.jpg"
COMPANY_FILE = BASE / "company_settings.json"

st.set_page_config(
    page_title="AK BATICOM ERP PRO",
    page_icon="🏗️",
    layout="wide"
)

COMPANY_DEFAULT = {
    "name": "EURL AK BATICOM",
    "activity": "ETB - TCE",
    "address": (
        "Cité 1108 Logts, Résidence Chréa, "
        "Bt B4 N°32, Local A - BLIDA"
    ),
    "rc": "09/00-0812541B24",
    "nif": "002409081254142",
    "nis": "0024 0901 00368 53",
    "bp": "2000251719"
}


# ==================================================
# DESIGN
# ==================================================

st.markdown("""
<style>

.stApp,
[data-testid="stAppViewContainer"] {
    background: #F3F6FA !important;
    color: #172B4D !important;
}

[data-testid="stHeader"] {
    background: #F3F6FA !important;
}

h1, h2, h3, h4 {
    color: #142D4E !important;
}

[data-testid="stSidebar"] {
    background: #142D4E !important;
}

[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2 {
    color: white !important;
}

/* SIDEBAR ROUNDED MENU */

[data-testid="stSidebar"]
div[role="radiogroup"] label {
    background: #24466B !important;
    border: 1px solid #42617F !important;
    border-radius: 14px !important;
    padding: 11px 14px !important;
    margin: 5px 0 !important;
    transition: 0.2s ease;
}

[data-testid="stSidebar"]
div[role="radiogroup"] label:hover {
    background: #35618C !important;
}

[data-testid="stSidebar"]
div[role="radiogroup"]
label:has(input:checked) {
    background: #8C681D !important;
    border-color: #E3B94D !important;
}

/* INPUTS */

[data-baseweb="input"],
[data-baseweb="textarea"],
[data-baseweb="select"] > div {
    background: white !important;
    color: #111827 !important;
}

[data-baseweb="input"] input,
[data-baseweb="textarea"] textarea,
[data-baseweb="select"] input {
    background: white !important;
    color: #111827 !important;
    -webkit-text-fill-color: #111827 !important;
    caret-color: #111827 !important;
}

[data-baseweb="select"] span {
    color: #111827 !important;
}

[data-baseweb="popover"],
[role="listbox"] {
    background: white !important;
    color: #111827 !important;
}

[role="option"] {
    color: #111827 !important;
}

/* BUTTONS */

.stButton button,
.stFormSubmitButton button {
    background: #173B68 !important;
    color: white !important;
    border-radius: 10px !important;
}

.stButton button:hover,
.stFormSubmitButton button:hover {
    background: #24558A !important;
    color: white !important;
}

[data-testid="stMetric"] {
    background: white;
    padding: 18px;
    border-radius: 14px;
    border: 1px solid #CBD5E1;
}

[data-testid="stDataFrame"] {
    background: white;
}

.ak-footer {
    margin-top: 55px;
    padding: 22px 10px;
    text-align: center;
    border-top: 1px solid #CBD5E1;
    color: #475569;
    font-size: 13px;
}

</style>
""", unsafe_allow_html=True)


# ==================================================
# DATABASE
# ==================================================

def connect():
    conn = sqlite3.connect(DB, timeout=20)
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def query(sql, params=()):
    with connect() as conn:
        return pd.read_sql_query(sql, conn, params=params)


def execute(sql, params=()):
    with connect() as conn:
        conn.execute(sql, params)


def initialize_database():

    with connect() as conn:

        conn.executescript("""
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY,
            nom TEXT UNIQUE,
            telephone TEXT,
            adresse TEXT,
            rc TEXT,
            nif TEXT,
            nis TEXT
        );

        CREATE TABLE IF NOT EXISTS fournisseurs (
            id INTEGER PRIMARY KEY,
            nom TEXT UNIQUE,
            telephone TEXT,
            adresse TEXT,
            rc TEXT,
            nif TEXT,
            nis TEXT
        );

        CREATE TABLE IF NOT EXISTS employes (
            id INTEGER PRIMARY KEY,
            nom TEXT UNIQUE,
            fonction TEXT,
            type_salaire TEXT,
            taux REAL,
            telephone TEXT
        );

        CREATE TABLE IF NOT EXISTS materiaux (
            id INTEGER PRIMARY KEY,
            nom TEXT UNIQUE,
            unite TEXT,
            prix REAL
        );

        CREATE TABLE IF NOT EXISTS materiel (
            id INTEGER PRIMARY KEY,
            nom TEXT UNIQUE,
            reference TEXT,
            etat TEXT,
            prix REAL
        );

        CREATE TABLE IF NOT EXISTS projets (
            id INTEGER PRIMARY KEY,
            nom TEXT UNIQUE,
            client_id INTEGER,
            budget REAL,
            statut TEXT
        );

        CREATE TABLE IF NOT EXISTS salaires (
            id INTEGER PRIMARY KEY,
            employe_id INTEGER,
            periode TEXT,
            jours REAL,
            avances REAL,
            primes REAL,
            montant REAL
        );

        CREATE TABLE IF NOT EXISTS achats (
            id INTEGER PRIMARY KEY,
            date TEXT,
            materiau_id INTEGER,
            fournisseur_id INTEGER,
            projet_id INTEGER,
            quantite REAL,
            prix REAL,
            montant REAL
        );

        CREATE TABLE IF NOT EXISTS depenses (
            id INTEGER PRIMARY KEY,
            date TEXT,
            libelle TEXT,
            projet_id INTEGER,
            montant REAL
        );

        CREATE TABLE IF NOT EXISTS factures (
            id INTEGER PRIMARY KEY,
            numero TEXT UNIQUE,
            date TEXT,
            client_id INTEGER,
            projet_id INTEGER,
            tva REAL,
            ht REAL,
            ttc REAL
        );

        CREATE TABLE IF NOT EXISTS lignes_facture (
            id INTEGER PRIMARY KEY,
            facture_id INTEGER,
            designation TEXT,
            unite TEXT,
            quantite REAL,
            prix REAL,
            montant REAL
        );

        CREATE TABLE IF NOT EXISTS devis (
            id INTEGER PRIMARY KEY,
            numero TEXT UNIQUE,
            date TEXT,
            client_id INTEGER,
            projet_id INTEGER,
            tva REAL,
            ht REAL,
            ttc REAL
        );

        CREATE TABLE IF NOT EXISTS lignes_devis (
            id INTEGER PRIMARY KEY,
            devis_id INTEGER,
            designation TEXT,
            unite TEXT,
            quantite REAL,
            prix REAL,
            montant REAL
        );

        CREATE TABLE IF NOT EXISTS paiements (
            id INTEGER PRIMARY KEY,
            facture_id INTEGER,
            date TEXT,
            montant REAL,
            note TEXT
        );

        CREATE TABLE IF NOT EXISTS mouvements_stock (
            id INTEGER PRIMARY KEY,
            materiau_id INTEGER,
            date TEXT,
            type TEXT,
            quantite REAL,
            projet_id INTEGER,
            note TEXT
        );

        CREATE TABLE IF NOT EXISTS entretiens (
            id INTEGER PRIMARY KEY,
            materiel_id INTEGER,
            date TEXT,
            description TEXT,
            cout REAL
        );

        CREATE TABLE IF NOT EXISTS historique_salaires (
            id INTEGER PRIMARY KEY,
            employe_id INTEGER,
            date TEXT,
            ancien_taux REAL,
            nouveau_taux REAL
        );

        CREATE TABLE IF NOT EXISTS marches (
            id INTEGER PRIMARY KEY,
            projet_id INTEGER NOT NULL,
            numero TEXT NOT NULL,
            objet TEXT,
            maitre_ouvrage TEXT,
            tva REAL DEFAULT 9,
            UNIQUE(projet_id, numero)
        );

        CREATE TABLE IF NOT EXISTS postes_marche (
            id INTEGER PRIMARY KEY,
            marche_id INTEGER NOT NULL,
            lot TEXT,
            designation TEXT NOT NULL,
            unite TEXT,
            qte_prevue REAL DEFAULT 0,
            pu_ht REAL DEFAULT 0,
            FOREIGN KEY(marche_id)
                REFERENCES marches(id)
        );

        CREATE TABLE IF NOT EXISTS situations_travaux (
            id INTEGER PRIMARY KEY,
            marche_id INTEGER NOT NULL,
            numero INTEGER NOT NULL,
            date_arrete TEXT NOT NULL,
            avance REAL DEFAULT 0,
            retenue REAL DEFAULT 0,
            penalites REAL DEFAULT 0,
            autres REAL DEFAULT 0,
            UNIQUE(marche_id, numero)
        );

        CREATE TABLE IF NOT EXISTS quantites_situation (
            id INTEGER PRIMARY KEY,
            situation_id INTEGER NOT NULL,
            poste_id INTEGER NOT NULL,
            qte_mois REAL DEFAULT 0,
            UNIQUE(situation_id, poste_id)
        );
        """)


def migrate_database():

    changes = {
        "clients": {
            "rc": "TEXT",
            "nif": "TEXT",
            "nis": "TEXT"
        },
        "fournisseurs": {
            "rc": "TEXT",
            "nif": "TEXT",
            "nis": "TEXT"
        },
        "employes": {
            "telephone": "TEXT"
        }
    }

    with connect() as conn:

        for table, fields in changes.items():

            existing = {
                row[1]
                for row in conn.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            }

            for field, field_type in fields.items():

                if field not in existing:

                    conn.execute(
                        f"ALTER TABLE {table} "
                        f"ADD COLUMN {field} {field_type}"
                    )


initialize_database()
migrate_database()


# ==================================================
# COMPANY SETTINGS
# ==================================================

def load_company():

    company = COMPANY_DEFAULT.copy()

    if COMPANY_FILE.exists():

        try:

            saved = json.loads(
                COMPANY_FILE.read_text(
                    encoding="utf-8"
                )
            )

            if isinstance(saved, dict):

                for key in company:

                    if key in saved:
                        company[key] = str(saved[key])

        except (OSError, ValueError):
            pass

    return company


COMPANY = load_company()


def save_company():

    COMPANY_FILE.write_text(
        json.dumps(
            COMPANY,
            ensure_ascii=False,
            indent=4
        ),
        encoding="utf-8"
    )


# ==================================================
# UTILITIES
# ==================================================

def money(value):
    return f"{float(value or 0):,.2f} DA".replace(",", " ")


def options(table):

    allowed = {
        "clients", "fournisseurs", "employes",
        "materiaux", "materiel", "projets"
    }

    if table not in allowed:
        raise ValueError("Table non autorisée")

    data = query(
        f"SELECT id, nom FROM {table} ORDER BY nom"
    )

    return {
        row.nom: int(row.id)
        for row in data.itertuples()
    }


def choose(label, table, key):

    values = options(table)

    selected = st.selectbox(
        label,
        ["Aucun"] + list(values),
        key=key
    )

    return values.get(selected)


def export_excel(data, filename):

    if data.empty:
        return

    buffer = BytesIO()

    with pd.ExcelWriter(
        buffer,
        engine="openpyxl"
    ) as writer:

        data.to_excel(
            writer,
            index=False,
            sheet_name="Données"
        )

    st.download_button(
        "Exporter Excel",
        buffer.getvalue(),
        file_name=f"{filename}.xlsx",
        mime=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        )
    )


UNITES = [
    "U", "M", "ML", "M²", "M³",
    "KG", "T", "L", "H", "J",
    "ENS", "FORFAIT"
]


# ==================================================
# TOTAL TTC EN LETTRES
# ==================================================

def montant_en_lettres(total_ttc):

    montant = Decimal(str(total_ttc)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    dinars = int(montant)
    centimes = int((montant - dinars) * 100)

    texte = num2words(dinars, lang="fr")

    devise = (
        "dinar algérien"
        if dinars == 1
        else "dinars algériens"
    )

    resultat = f"{texte} {devise}"

    if centimes:

        centimes_texte = num2words(
            centimes,
            lang="fr"
        )

        unite = (
            "centime"
            if centimes == 1
            else "centimes"
        )

        resultat += (
            f" et {centimes_texte} {unite}"
        )

    return resultat[0].upper() + resultat[1:]


# ==================================================
# PDF FONTS
# ==================================================

def setup_pdf_fonts():

    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    ]

    bold_candidates = [
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    ]

    regular = next(
        (p for p in candidates if p.exists()),
        None
    )

    bold = next(
        (p for p in bold_candidates if p.exists()),
        None
    )

    if regular:
        pdfmetrics.registerFont(
            TTFont("AKRegular", str(regular))
        )

    if bold:
        pdfmetrics.registerFont(
            TTFont("AKBold", str(bold))
        )

    return (
        "AKRegular" if regular else "Helvetica",
        "AKBold" if bold else "Helvetica-Bold"
    )


# ==================================================
# PROFESSIONAL PDF
# ==================================================

def generate_pdf(
    number,
    client,
    rows,
    total_ht,
    tva,
    total_ttc,
    document_type="FACTURE",
    document_date=None
):

    font, bold_font = setup_pdf_fonts()

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=8 * mm,
        leftMargin=8 * mm,
        topMargin=8 * mm,
        bottomMargin=18 * mm
    )

    navy = colors.HexColor("#142D4E")
    gold = colors.HexColor("#B38B29")
    light = colors.HexColor("#F3F6FA")

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="AKTitle",
        fontName=bold_font,
        fontSize=15,
        leading=19,
        textColor=navy
    ))

    styles.add(ParagraphStyle(
        name="AKText",
        fontName=font,
        fontSize=8.5,
        leading=13,
        textColor=navy
    ))

    styles.add(ParagraphStyle(
        name="AKSmall",
        fontName=font,
        fontSize=7.2,
        leading=11
    ))

    styles.add(ParagraphStyle(
        name="AKAmount",
        fontName=bold_font,
        fontSize=9,
        leading=15,
        textColor=navy
    ))

    elements = []

    # LOGO LEFT / COMPANY RIGHT

    company_details = [
        Paragraph(
            escape(COMPANY["name"]),
            styles["AKTitle"]
        ),
        Paragraph(
            escape(COMPANY["activity"]),
            styles["AKText"]
        ),
        Spacer(1, 5)
    ]

    for label, value in [
        ("Adresse", COMPANY["address"]),
        ("RC", COMPANY["rc"]),
        ("NIF", COMPANY["nif"]),
        ("NIS", COMPANY["nis"]),
        ("BP", COMPANY["bp"])
    ]:

        company_details.append(
            Paragraph(
                f"<b>{label} :</b> "
                f"{escape(str(value))}",
                styles["AKText"]
            )
        )

    if LOGO.exists():

        logo_content = Image(
            str(LOGO),
            width=54 * mm,
            height=54 * mm
        )

    else:

        logo_content = Paragraph(
            "AK BATICOM",
            styles["AKTitle"]
        )

    header = Table(
        [[logo_content, company_details]],
        colWidths=[62 * mm, 132 * mm]
    )

    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, -1), 1.5, gold)
    ]))

    elements.append(header)
    elements.append(Spacer(1, 15))

    # DOCUMENT TITLE

    heading = Table(
        [[document_type, str(number)]],
        colWidths=[105 * mm, 85 * mm]
    )

    heading.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), navy),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
        ("FONTNAME", (0, 0), (-1, -1), bold_font),
        ("FONTSIZE", (0, 0), (-1, -1), 12),
        ("PADDING", (0, 0), (-1, -1), 11)
    ]))

    elements.append(heading)
    elements.append(Spacer(1, 12))

    date_style = ParagraphStyle(
    name="AKDateRight",
    parent=styles["AKText"],
    alignment=2
)

    elements.append(
    Paragraph(
        f"<b>Date :</b> "
        f"{escape(str(document_date or date.today()))}",
        date_style
    )
)


    elements.append(Spacer(1, 7))

    elements.append(
        Paragraph(
            "<b>INFORMATIONS DU CLIENT</b>",
            styles["AKText"]
        )
    )

    elements.append(Spacer(1, 5))

    elements.append(
        Paragraph(
            f"<b>Client :</b> "
            f"{escape(str(client.get('nom', '')))}",
            styles["AKText"]
        )
    )

    for label, key in [
        ("Adresse", "adresse"),
        ("Téléphone", "telephone"),
        ("RC", "rc"),
        ("NIF", "nif"),
        ("NIS", "nis")
    ]:

        value = client.get(key, "")

        if value is not None and str(value).strip():

            elements.append(
                Paragraph(
                    f"<b>{label} :</b> "
                    f"{escape(str(value))}",
                    styles["AKText"]
                )
            )

    elements.append(Spacer(1, 14))

    # ITEMS

    table_data = [[
        "Désignation",
        "Unité",
        "Qté",
        "P.U. HT",
        "Montant HT"
    ]]

    for row in rows:

        table_data.append([
            Paragraph(
                escape(str(row["Désignation"])),
                styles["AKSmall"]
            ),
            str(row["Unité"]),
            str(row["Quantité"]),
            money(row["Prix HT"]),
            money(row["Montant"])
        ])

    items_table = Table(
        table_data,
        colWidths=[
            85 * mm,
            20 * mm,
            20 * mm,
            32 * mm,
            33 * mm
        ],
        repeatRows=1
    )

    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), bold_font),
        ("FONTSIZE", (0, 0), (-1, -1), 7.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, light]),
        ("GRID", (0, 0), (-1, -1), 0.3,
         colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9)
    ]))

    elements.append(items_table)
    elements.append(Spacer(1, 16))

    # TOTALS

    tva_amount = total_ttc - total_ht

    totals = Table([
        ["Total HT", money(total_ht)],
        [f"TVA ({tva:g} %)", money(tva_amount)],
        ["TOTAL TTC", money(total_ttc)]
    ], colWidths=[85 * mm, 55 * mm])

    totals.setStyle(TableStyle([
        ("BACKGROUND", (0, 2), (-1, 2), navy),
        ("TEXTCOLOR", (0, 2), (-1, 2), colors.white),
        ("FONTNAME", (0, 2), (-1, 2), bold_font),
        ("LINEBELOW", (0, 0), (-1, 1), 0.4, gold),
        ("PADDING", (0, 0), (-1, -1), 9)
    ]))

    elements.append(totals)
    elements.append(Spacer(1, 16))

    # TOTAL TTC IN WORDS

    phrase = (
        "Arrêtée la présente facture à la somme de :"
        if document_type == "FACTURE"
        else "Arrêté le présent devis à la somme de :"
    )

    elements.append(
        KeepTogether([
            Paragraph(phrase, styles["AKText"]),
            Spacer(1, 5),
            Paragraph(
                escape(montant_en_lettres(total_ttc)),
                styles["AKAmount"]
            )
        ])
    )

    elements.append(Spacer(1, 28))

    elements.append(
        Paragraph(
            "Cachet et signature",
            styles["AKText"]
        )
    )

    # FOOTER ON EVERY PDF PAGE

    def footer(canvas, doc):

        canvas.saveState()

        canvas.setStrokeColor(gold)
        canvas.setLineWidth(0.8)

        canvas.line(
            16 * mm,
            14 * mm,
            194 * mm,
            14 * mm
        )

        canvas.setFont(font, 7)
        canvas.setFillColor(navy)

        canvas.drawCentredString(
            105 * mm,
            10 * mm,
            "EURL AK BATICOM | ETB - TCE | BLIDA"
        )

        canvas.drawRightString(
            194 * mm,
            10 * mm,
            f"Page {doc.page}"
        )

        canvas.restoreState()

    document.build(
        elements,
        onFirstPage=footer,
        onLaterPages=footer
    )

    return buffer.getvalue()


# ==================================================
# LOGIN
# ==================================================

if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if "failed_attempts" not in st.session_state:
    st.session_state.failed_attempts = 0

if "locked_until" not in st.session_state:
    st.session_state.locked_until = 0


def verify_secret(password):

    try:

        salt = bytes.fromhex(
            st.secrets["password_salt"]
        )

        expected = bytes.fromhex(
            st.secrets["password_hash"]
        )

        calculated = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            600000
        )

        return hmac.compare_digest(
            calculated,
            expected
        )

    except (KeyError, ValueError, TypeError):
        return False


def login_page():

    col1, col2, col3 = st.columns([1, 1.5, 1])

    with col2:

        if LOGO.exists():
            st.image(str(LOGO), width=220)

        st.title("AK BATICOM ERP PRO")
        st.caption("Espace privé du Directeur")

        with st.form("login_form"):

            password = st.text_input(
                "Code secret",
                type="password"
            )

            submitted = st.form_submit_button(
                "Se connecter",
                use_container_width=True
            )

        if submitted:

            if time.time() < st.session_state.locked_until:

                st.error(
                    "Accès temporairement bloqué."
                )

            elif verify_secret(password):

                st.session_state.authenticated = True
                st.session_state.failed_attempts = 0

                st.rerun()

            else:

                st.session_state.failed_attempts += 1
                st.error("Code secret incorrect.")

                if st.session_state.failed_attempts >= 5:

                    st.session_state.locked_until = (
                        time.time() + 300
                    )

                    st.session_state.failed_attempts = 0

    st.stop()


if not st.session_state.authenticated:
    login_page()


# ==================================================
# SIDEBAR
# ==================================================

with st.sidebar:

    if LOGO.exists():
        st.image(str(LOGO), width=160)

    st.title("AK BATICOM")
    st.caption("ERP PRO | Gestion intégrée")

    menu = st.radio(
        "Navigation",
        [
            "Tableau de bord",
            "Clients",
            "Fournisseurs",
            "Employés",
            "Salaires",
            "Projets",
            "Matériaux",
            "Matériel",
            "Achats",
            "Dépenses",
            "Stock",
            "Entretien",
            "Factures",
            "Devis",
            "Paiements",
            "Situations de Travaux",
            "Rapports",
            "Paramètres"
        ]
    )

    if st.button("Déconnexion"):

        st.session_state.authenticated = False
        st.rerun()


st.title(menu)
st.caption("EURL AK BATICOM | Gestion intégrée | DA")
st.divider()


# ==================================================
# SAFE DELETE
# ==================================================

RELATIONS = {
    "clients": [
        ("projets", "client_id"),
        ("factures", "client_id"),
        ("devis", "client_id")
    ],
    "fournisseurs": [
        ("achats", "fournisseur_id")
    ],
    "employes": [
        ("salaires", "employe_id"),
        ("historique_salaires", "employe_id")
    ],
    "materiaux": [
        ("achats", "materiau_id"),
        ("mouvements_stock", "materiau_id")
    ],
    "materiel": [
        ("entretiens", "materiel_id")
    ],
    "projets": [
        ("achats", "projet_id"),
        ("depenses", "projet_id"),
        ("factures", "projet_id"),
        ("devis", "projet_id"),
        ("mouvements_stock", "projet_id"),
        ("marches", "projet_id")
    ]
}


def delete_record(table, record_id):

    if table not in RELATIONS:
        return False

    try:

        with connect() as conn:

            for child_table, field in RELATIONS[table]:

                count = conn.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM {child_table}
                    WHERE {field}=?
                    """,
                    (record_id,)
                ).fetchone()[0]

                if count > 0:
                    return False

            conn.execute(
                f"DELETE FROM {table} WHERE id=?",
                (record_id,)
            )

        return True

    except sqlite3.IntegrityError:
        return False


def delete_interface(table, key):

    record_id = choose(
        "Sélectionner",
        table,
        f"{key}_delete"
    )

    if not record_id:
        return

    password = st.text_input(
        "Code secret du Directeur",
        type="password",
        key=f"{key}_password"
    )

    confirm = st.checkbox(
        "Je confirme la suppression",
        key=f"{key}_confirm"
    )

    if st.button(
        "Supprimer définitivement",
        key=f"{key}_delete_button"
    ):

        if not verify_secret(password):

            st.error("Code secret incorrect.")

        elif not confirm:

            st.warning("Veuillez confirmer.")

        elif delete_record(table, record_id):

            st.success("Enregistrement supprimé.")
            st.rerun()

        else:

            st.error(
                "Suppression impossible : "
                "des opérations sont liées. "
                "Conservez cet élément pour "
                "préserver les historiques."
            )


# ==================================================
# DASHBOARD
# ==================================================

if menu == "Tableau de bord":

    cols = st.columns(4)

    for col, table, label in zip(
        cols,
        ["clients", "employes", "projets", "factures"],
        ["Clients", "Employés", "Projets", "Factures"]
    ):

        count = query(
            f"SELECT COUNT(*) FROM {table}"
        ).iloc[0, 0]

        col.metric(label, int(count))

    st.subheader("Dernières factures")

    st.dataframe(
        query(
            "SELECT numero, date, ttc "
            "FROM factures ORDER BY id DESC LIMIT 10"
        ),
        hide_index=True,
        use_container_width=True
    )


# ==================================================
# CLIENTS / FOURNISSEURS
# ==================================================

elif menu in ["Clients", "Fournisseurs"]:

    table = (
        "clients" if menu == "Clients"
        else "fournisseurs"
    )

    with st.form(f"add_{table}", clear_on_submit=True):

        nom = st.text_input("Nom / Raison sociale")
        telephone = st.text_input("Téléphone")
        adresse = st.text_input("Adresse")
        rc = st.text_input("RC")
        nif = st.text_input("NIF")
        nis = st.text_input("NIS")

        if st.form_submit_button("Enregistrer"):

            if not nom.strip():
                st.error("Nom obligatoire.")

            else:

                try:

                    execute(
                        f"""
                        INSERT INTO {table}
                        (nom, telephone, adresse, rc, nif, nis)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            nom.strip(),
                            telephone,
                            adresse,
                            rc,
                            nif,
                            nis
                        )
                    )

                    st.rerun()

                except sqlite3.IntegrityError:
                    st.error("Nom déjà enregistré.")

    data = query(
        f"SELECT * FROM {table} ORDER BY nom"
    )

    search = st.text_input("Recherche")

    if search:

        data = data[
            data.nom.str.contains(
                search,
                case=False,
                regex=False,
                na=False
            )
        ]

    st.dataframe(
        data,
        hide_index=True,
        use_container_width=True
    )

    export_excel(data, table)

    with st.expander("Modifier"):

        record_id = choose(
            "Sélectionner",
            table,
            f"{table}_edit"
        )

        if record_id:

            record = query(
                f"SELECT * FROM {table} WHERE id=?",
                (record_id,)
            ).iloc[0]

            with st.form(f"update_{table}"):

                new_name = st.text_input(
                    "Nom", value=record.nom
                )

                new_phone = st.text_input(
                    "Téléphone",
                    value=record.telephone or ""
                )

                new_address = st.text_input(
                    "Adresse",
                    value=record.adresse or ""
                )

                new_rc = st.text_input(
                    "RC", value=record.rc or ""
                )

                new_nif = st.text_input(
                    "NIF", value=record.nif or ""
                )

                new_nis = st.text_input(
                    "NIS", value=record.nis or ""
                )

                if st.form_submit_button("Modifier"):

                    try:

                        execute(
                            f"""
                            UPDATE {table}
                            SET nom=?, telephone=?, adresse=?,
                                rc=?, nif=?, nis=?
                            WHERE id=?
                            """,
                            (
                                new_name,
                                new_phone,
                                new_address,
                                new_rc,
                                new_nif,
                                new_nis,
                                record_id
                            )
                        )

                        st.rerun()

                    except sqlite3.IntegrityError:
                        st.error("Nom déjà utilisé.")

    with st.expander("Supprimer"):
        delete_interface(table, table)


# ==================================================
# EMPLOYES
# ==================================================

elif menu == "Employés":

    with st.form("employee_form"):

        nom = st.text_input("Nom et prénom")
        fonction = st.text_input("Fonction")
        telephone = st.text_input("Téléphone")

        salary_type = st.selectbox(
            "Type de rémunération",
            ["Journalier", "Mensuel"]
        )

        taux = st.number_input(
            "Taux / Salaire (DA)",
            min_value=0.0
        )

        if st.form_submit_button("Ajouter"):

            if nom.strip():

                try:

                    execute(
                        """
                        INSERT INTO employes
                        (nom, fonction, telephone,
                         type_salaire, taux)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            nom.strip(),
                            fonction,
                            telephone,
                            salary_type,
                            taux
                        )
                    )

                    st.rerun()

                except sqlite3.IntegrityError:
                    st.error("Employé déjà existant.")

    data = query(
        "SELECT * FROM employes ORDER BY nom"
    )

    st.dataframe(
        data,
        hide_index=True,
        use_container_width=True
    )

    export_excel(data, "employes")

    with st.expander("Modifier un employé"):

        employee_id = choose(
            "Employé",
            "employes",
            "employee_edit"
        )

        if employee_id:

            record = query(
                "SELECT * FROM employes WHERE id=?",
                (employee_id,)
            ).iloc[0]

            with st.form("edit_employee"):

                new_name = st.text_input(
                    "Nom", value=record.nom
                )

                new_job = st.text_input(
                    "Fonction",
                    value=record.fonction or ""
                )

                new_phone = st.text_input(
                    "Téléphone",
                    value=record.telephone or ""
                )

                new_rate = st.number_input(
                    "Salaire / Taux",
                    value=float(record.taux or 0),
                    min_value=0.0
                )

                if st.form_submit_button("Enregistrer"):

                    try:

                        with connect() as conn:

                            if new_rate != float(record.taux or 0):

                                conn.execute(
                                    """
                                    INSERT INTO historique_salaires
                                    (employe_id, date,
                                     ancien_taux, nouveau_taux)
                                    VALUES (?, ?, ?, ?)
                                    """,
                                    (
                                        employee_id,
                                        date.today().isoformat(),
                                        float(record.taux or 0),
                                        new_rate
                                    )
                                )

                            conn.execute(
                                """
                                UPDATE employes
                                SET nom=?, fonction=?,
                                    telephone=?, taux=?
                                WHERE id=?
                                """,
                                (
                                    new_name,
                                    new_job,
                                    new_phone,
                                    new_rate,
                                    employee_id
                                )
                            )

                        st.rerun()

                    except sqlite3.IntegrityError:
                        st.error("Nom déjà utilisé.")

    with st.expander("Supprimer"):
        delete_interface("employes", "employees")


# ==================================================
# MATERIAUX / MATERIEL
# ==================================================

elif menu in ["Matériaux", "Matériel"]:

    table = (
        "materiaux" if menu == "Matériaux"
        else "materiel"
    )

    with st.form(f"add_{table}"):

        nom = st.text_input("Nom")

        detail = st.text_input(
            "Unité" if table == "materiaux"
            else "Référence"
        )

        prix = st.number_input(
            "Prix (DA)", min_value=0.0
        )

        etat = None

        if table == "materiel":

            etat = st.selectbox(
                "État",
                ["Disponible", "En service", "En réparation"]
            )

        if st.form_submit_button("Ajouter"):

            if nom.strip():

                try:

                    if table == "materiaux":

                        execute(
                            """
                            INSERT INTO materiaux
                            (nom, unite, prix)
                            VALUES (?, ?, ?)
                            """,
                            (nom.strip(), detail, prix)
                        )

                    else:

                        execute(
                            """
                            INSERT INTO materiel
                            (nom, reference, etat, prix)
                            VALUES (?, ?, ?, ?)
                            """,
                            (nom.strip(), detail, etat, prix)
                        )

                    st.rerun()

                except sqlite3.IntegrityError:
                    st.error("Nom déjà existant.")

    data = query(
        f"SELECT * FROM {table} ORDER BY nom"
    )

    search = st.text_input("Recherche / Suggestions")

    if search:

        data = data[
            data.nom.str.contains(
                search,
                case=False,
                regex=False,
                na=False
            )
        ]

    st.dataframe(
        data,
        hide_index=True,
        use_container_width=True
    )

    export_excel(data, table)

    with st.expander("Modifier"):

        record_id = choose(
            "Sélectionner",
            table,
            f"{table}_edit"
        )

        if record_id:

            record = query(
                f"SELECT * FROM {table} WHERE id=?",
                (record_id,)
            ).iloc[0]

            with st.form(f"update_{table}"):

                new_name = st.text_input(
                    "Nom", value=record.nom
                )

                new_price = st.number_input(
                    "Prix",
                    value=float(record.prix or 0),
                    min_value=0.0
                )

                if st.form_submit_button("Modifier"):

                    try:

                        execute(
                            f"""
                            UPDATE {table}
                            SET nom=?, prix=?
                            WHERE id=?
                            """,
                            (new_name, new_price, record_id)
                        )

                        st.rerun()

                    except sqlite3.IntegrityError:
                        st.error("Nom déjà utilisé.")

    with st.expander("Supprimer"):
        delete_interface(table, table)


# ==================================================
# SALAIRES
# ==================================================

elif menu == "Salaires":

    st.warning(
        "Calcul indicatif. Ce module ne remplace "
        "pas un bulletin de paie légal."
    )

    employee_id = choose(
        "Employé", "employes", "salary_employee"
    )

    with st.form("salary_form"):

        periode = st.text_input(
            "Période",
            value=date.today().strftime("%Y-%m")
        )

        jours = st.number_input(
            "Jours travaillés", min_value=0.0
        )

        avances = st.number_input(
            "Avances", min_value=0.0
        )

        primes = st.number_input(
            "Primes", min_value=0.0
        )

        if st.form_submit_button("Enregistrer"):

            if employee_id:

                employee = query(
                    "SELECT * FROM employes WHERE id=?",
                    (employee_id,)
                ).iloc[0]

                base = float(employee.taux or 0)

                if employee.type_salaire == "Journalier":
                    base *= jours

                montant = base + primes - avances

                execute(
                    """
                    INSERT INTO salaires
                    (employe_id, periode, jours,
                     avances, primes, montant)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        employee_id, periode, jours,
                        avances, primes, montant
                    )
                )

                st.rerun()

    data = query("""
        SELECT s.id, e.nom, s.periode, s.jours,
               s.avances, s.primes, s.montant
        FROM salaires s
        JOIN employes e ON e.id=s.employe_id
        ORDER BY s.id DESC
    """)

    st.dataframe(
        data, hide_index=True,
        use_container_width=True
    )

    export_excel(data, "salaires")


# ==================================================
# PROJETS
# ==================================================

elif menu == "Projets":

    with st.form("project_form"):

        nom = st.text_input("Nom du projet")

        client_id = choose(
            "Client", "clients", "project_client"
        )

        budget = st.number_input(
            "Budget (DA)", min_value=0.0
        )

        statut = st.selectbox(
            "Statut",
            ["En cours", "Planifié", "Terminé", "Suspendu"]
        )

        if st.form_submit_button("Ajouter"):

            if nom.strip():

                try:

                    execute(
                        """
                        INSERT INTO projets
                        (nom, client_id, budget, statut)
                        VALUES (?, ?, ?, ?)
                        """,
                        (nom.strip(), client_id, budget, statut)
                    )

                    st.rerun()

                except sqlite3.IntegrityError:
                    st.error("Projet déjà existant.")

    data = query("""
        SELECT p.id, p.nom, c.nom AS client,
               p.budget, p.statut
        FROM projets p
        LEFT JOIN clients c ON c.id=p.client_id
        ORDER BY p.id DESC
    """)

    st.dataframe(
        data, hide_index=True,
        use_container_width=True
    )

    export_excel(data, "projets")

    with st.expander("Modifier"):

        project_id = choose(
            "Projet", "projets", "project_edit"
        )

        if project_id:

            record = query(
                "SELECT * FROM projets WHERE id=?",
                (project_id,)
            ).iloc[0]

            with st.form("edit_project"):

                new_name = st.text_input(
                    "Nom", value=record.nom
                )

                new_budget = st.number_input(
                    "Budget",
                    value=float(record.budget or 0),
                    min_value=0.0
                )

                statuses = [
                    "En cours", "Planifié",
                    "Terminé", "Suspendu"
                ]

                new_status = st.selectbox(
                    "Statut",
                    statuses,
                    index=(
                        statuses.index(record.statut)
                        if record.statut in statuses else 0
                    )
                )

                if st.form_submit_button("Enregistrer"):

                    try:

                        execute(
                            """
                            UPDATE projets
                            SET nom=?, budget=?, statut=?
                            WHERE id=?
                            """,
                            (
                                new_name, new_budget,
                                new_status, project_id
                            )
                        )

                        st.rerun()

                    except sqlite3.IntegrityError:
                        st.error("Nom déjà utilisé.")

    with st.expander("Supprimer"):
        delete_interface("projets", "projects")


# ==================================================
# ACHATS
# ==================================================

elif menu == "Achats":

    material_id = choose(
        "Matériau", "materiaux", "purchase_material"
    )

    supplier_id = choose(
        "Fournisseur", "fournisseurs", "purchase_supplier"
    )

    project_id = choose(
        "Projet", "projets", "purchase_project"
    )

    with st.form("purchase_form"):

        purchase_date = st.date_input("Date")

        quantity = st.number_input(
            "Quantité", min_value=0.01, value=1.0
        )

        price = st.number_input(
            "Prix unitaire", min_value=0.0
        )

        st.metric(
            "Montant", money(quantity * price)
        )

        if st.form_submit_button("Enregistrer"):

            if material_id:

                with connect() as conn:

                    conn.execute(
                        """
                        INSERT INTO achats
                        (date, materiau_id, fournisseur_id,
                         projet_id, quantite, prix, montant)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            purchase_date.isoformat(),
                            material_id, supplier_id, project_id,
                            quantity, price, quantity * price
                        )
                    )

                    conn.execute(
                        """
                        UPDATE materiaux SET prix=?
                        WHERE id=?
                        """,
                        (price, material_id)
                    )

                st.rerun()

    data = query("""
        SELECT a.id, a.date, m.nom AS materiau,
               f.nom AS fournisseur, p.nom AS projet,
               a.quantite, a.prix, a.montant
        FROM achats a
        LEFT JOIN materiaux m ON m.id=a.materiau_id
        LEFT JOIN fournisseurs f ON f.id=a.fournisseur_id
        LEFT JOIN projets p ON p.id=a.projet_id
        ORDER BY a.id DESC
    """)

    st.dataframe(
        data, hide_index=True,
        use_container_width=True
    )

    export_excel(data, "achats")


# ==================================================
# DEPENSES
# ==================================================

elif menu == "Dépenses":

    project_id = choose(
        "Projet", "projets", "expense_project"
    )

    with st.form("expense_form"):

        expense_date = st.date_input("Date")
        label = st.text_input("Libellé")

        amount = st.number_input(
            "Montant", min_value=0.0
        )

        if st.form_submit_button("Enregistrer"):

            if label.strip():

                execute(
                    """
                    INSERT INTO depenses
                    (date, libelle, projet_id, montant)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        expense_date.isoformat(),
                        label, project_id, amount
                    )
                )

                st.rerun()

    data = query(
        "SELECT * FROM depenses ORDER BY id DESC"
    )

    st.dataframe(
        data, hide_index=True,
        use_container_width=True
    )

    export_excel(data, "depenses")


# ==================================================
# STOCK
# ==================================================

elif menu == "Stock":

    material_id = choose(
        "Matériau", "materiaux", "stock_material"
    )

    project_id = choose(
        "Projet", "projets", "stock_project"
    )

    with st.form("stock_form"):

        movement_date = st.date_input("Date")

        movement_type = st.selectbox(
            "Type", ["Entrée", "Sortie"]
        )

        quantity = st.number_input(
            "Quantité", min_value=0.01, value=1.0
        )

        note = st.text_input("Note")

        if st.form_submit_button("Enregistrer"):

            if material_id:

                balance = float(
                    query(
                        """
                        SELECT COALESCE(
                            SUM(
                                CASE WHEN type='Entrée'
                                THEN quantite ELSE -quantite END
                            ), 0
                        ) AS solde
                        FROM mouvements_stock
                        WHERE materiau_id=?
                        """,
                        (material_id,)
                    ).iloc[0]["solde"]
                )

                if (
                    movement_type == "Sortie"
                    and quantity > balance
                ):

                    st.error("Stock insuffisant.")

                else:

                    execute(
                        """
                        INSERT INTO mouvements_stock
                        (materiau_id, date, type,
                         quantite, projet_id, note)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            material_id,
                            movement_date.isoformat(),
                            movement_type,
                            quantity, project_id, note
                        )
                    )

                    st.rerun()

    data = query("""
        SELECT m.nom,
               COALESCE(SUM(
                   CASE WHEN s.type='Entrée'
                   THEN s.quantite ELSE -s.quantite END
               ), 0) AS stock
        FROM materiaux m
        LEFT JOIN mouvements_stock s
            ON s.materiau_id=m.id
        GROUP BY m.id
    """)

    st.dataframe(
        data, hide_index=True,
        use_container_width=True
    )

    export_excel(data, "stock")


# ==================================================
# ENTRETIEN
# ==================================================

elif menu == "Entretien":

    equipment_id = choose(
        "Matériel", "materiel", "maintenance_equipment"
    )

    with st.form("maintenance_form"):

        maintenance_date = st.date_input("Date")
        description = st.text_input("Description")

        cost = st.number_input(
            "Coût", min_value=0.0
        )

        if st.form_submit_button("Enregistrer"):

            if equipment_id and description.strip():

                execute(
                    """
                    INSERT INTO entretiens
                    (materiel_id, date, description, cout)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        equipment_id,
                        maintenance_date.isoformat(),
                        description, cost
                    )
                )

                st.rerun()

    data = query("""
        SELECT e.date, m.nom,
               e.description, e.cout
        FROM entretiens e
        JOIN materiel m ON m.id=e.materiel_id
        ORDER BY e.id DESC
    """)

    st.dataframe(
        data, hide_index=True,
        use_container_width=True
    )

    export_excel(data, "entretien")


# ==================================================
# FACTURES / ================================

elif menu in ["Factures", "Devis"]:

    is_invoice = menu == "Factures"

    document_table = (
        "factures" if is_invoice else "devis"
    )

    line_table = (
        "lignes_facture" if is_invoice
        else "lignes_devis"
    )

    foreign_key = (
        "facture_id" if is_invoice
        else "devis_id"
    )

    client_id = choose(
        "Client", "clients",
        f"{document_table}_client"
    )

    project_id = choose(
        "Projet", "projets",
        f"{document_table}_project"
    )

    count = int(
        query(
            f"SELECT COUNT(*) FROM {document_table}"
        ).iloc[0, 0]
    )

    prefix = "FAC" if is_invoice else "DEV"

    number = st.text_input(
        "Numéro",
        value=(
            f"{prefix}-{date.today().year}-"
            f"{count + 1:04d}"
        )
    )

    document_date = st.date_input(
        "Date",
        key=f"{document_table}_date"
    )

    tva = st.number_input(
        "TVA (%)",
        min_value=0.0,
        max_value=100.0,
        value=0.0,
        key=f"{document_table}_tva"
    )

    initial = pd.DataFrame([{
        "Désignation": "",
        "Unité": "U",
        "Quantité": 1.0,
        "Prix HT": 0.0
    }])

    edited = st.data_editor(
        initial,
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "Unité": st.column_config.SelectboxColumn(
                "Unité",
                options=UNITES,
                required=True
            ),
            "Quantité": st.column_config.NumberColumn(
                "Quantité",
                min_value=0.0,
                format="%.2f"
            ),
            "Prix HT": st.column_config.NumberColumn(
                "Prix HT",
                min_value=0.0,
                format="%.2f"
            )
        },
        key=f"{document_table}_editor"
    )

    rows = []

    for _, item in edited.iterrows():

        designation = str(
            item["Désignation"]
        ).strip()

        if (
            not designation
            or designation.lower() == "nan"
        ):
            continue

        try:

            quantity = max(
                0, float(item["Quantité"])
            )

            price = max(
                0, float(item["Prix HT"])
            )

        except (ValueError, TypeError):

            st.error("Quantité ou prix incorrect.")
            st.stop()

        rows.append({
            "Désignation": designation,
            "Unité": str(item["Unité"]),
            "Quantité": quantity,
            "Prix HT": price,
            "Montant": quantity * price
        })

    total_ht = sum(
        row["Montant"] for row in rows
    )

    total_ttc = total_ht * (1 + tva / 100)

    col1, col2 = st.columns(2)

    col1.metric("Total HT", money(total_ht))
    col2.metric("Total TTC", money(total_ttc))

    if rows:

        st.info(
            "Montant TTC en lettres : "
            + montant_en_lettres(total_ttc)
        )

    if rows and client_id:

        client = query(
            "SELECT * FROM clients WHERE id=?",
            (client_id,)
        ).iloc[0].to_dict()

        pdf = generate_pdf(
            number, client, rows,
            total_ht, tva, total_ttc,
            "FACTURE" if is_invoice else "DEVIS",
            document_date.isoformat()
        )

        st.download_button(
            "Télécharger PDF",
            pdf,
            file_name=f"{number}.pdf",
            mime="application/pdf"
        )

        export_excel(
            pd.DataFrame(rows),
            f"{number}_lignes"
        )

    if st.button(
        "Enregistrer",
        type="primary",
        key=f"save_{document_table}"
    ):

        if not client_id or not rows or not number.strip():

            st.error(
                "Client, numéro et lignes obligatoires."
            )

        else:

            try:

                with connect() as conn:

                    cursor = conn.execute(
                        f"""
                        INSERT INTO {document_table}
                        (numero, date, client_id,
                         projet_id, tva, ht, ttc)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            number,
                            document_date.isoformat(),
                            client_id, project_id,
                            tva, total_ht, total_ttc
                        )
                    )

                    document_id = cursor.lastrowid

                    for row in rows:

                        conn.execute(
                            f"""
                            INSERT INTO {line_table}
                            ({foreign_key}, designation,
                             unite, quantite, prix, montant)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (
                                document_id,
                                row["Désignation"],
                                row["Unité"],
                                row["Quantité"],
                                row["Prix HT"],
                                row["Montant"]
                            )
                        )

                st.success("Document enregistré.")

            except sqlite3.IntegrityError:
                st.error("Numéro déjà utilisé.")

    st.subheader("Historique")

    data = query(
        f"""
        SELECT d.numero, d.date,
               c.nom AS client,
               d.ht, d.tva, d.ttc
        FROM {document_table} d
        LEFT JOIN clients c ON c.id=d.client_id
        ORDER BY d.id DESC
        """
    )

    st.dataframe(
        data, hide_index=True,
        use_container_width=True
    )

    export_excel(data, document_table)


# ==================================================
# PAIEMENTS
# ==================================================

elif menu == "Paiements":

    invoices = query("""
        SELECT id, numero
        FROM factures ORDER BY id DESC
    """)

    invoice_options = {
        row.numero: int(row.id)
        for row in invoices.itertuples()
    }

    if not invoice_options:

        st.info("Ajoutez d'abord une facture.")

    else:

        with st.form("payment_form"):

            selected = st.selectbox(
                "Facture", list(invoice_options)
            )

            payment_date = st.date_input("Date")

            amount = st.number_input(
                "Montant reçu", min_value=0.01
            )

            note = st.text_input("Note")

            if st.form_submit_button("Enregistrer"):

                invoice_id = invoice_options[selected]

                total = float(
                    query(
                        "SELECT ttc FROM factures WHERE id=?",
                        (invoice_id,)
                    ).iloc[0]["ttc"]
                )

                paid = float(
                    query(
                        """
                        SELECT COALESCE(SUM(montant), 0)
                        FROM paiements WHERE facture_id=?
                        """,
                        (invoice_id,)
                    ).iloc[0, 0]
                )

                if amount > total - paid + 0.001:

                    st.error(
                        "Montant supérieur au solde."
                    )

                else:

                    execute(
                        """
                        INSERT INTO paiements
                        (facture_id, date, montant, note)
                        VALUES (?, ?, ?, ?)
                        """,
                        (
                            invoice_id,
                            payment_date.isoformat(),
                            amount, note
                        )
                    )

                    st.rerun()

    data = query("""
        SELECT f.numero, f.ttc,
               COALESCE(SUM(p.montant), 0) AS paye,
               f.ttc - COALESCE(SUM(p.montant), 0) AS reste
        FROM factures f
        LEFT JOIN paiements p ON p.facture_id=f.id
        GROUP BY f.id
    """)

    st.dataframe(
        data, hide_index=True,
        use_container_width=True
    )

    export_excel(data, "paiements")


# ==================================================
# SITUATIONS DE TRAVAUX
# ==================================================

elif menu == "Situations de Travaux":

    st.subheader("Marchés & Contrats")

    projects = query(
        "SELECT id, nom FROM projets ORDER BY nom"
    )

    if projects.empty:

        st.info(
            "Ajoutez d'abord un projet dans Projets."
        )

    else:

        project_options = {
            row.nom: int(row.id)
            for row in projects.itertuples()
        }

        project_name = st.selectbox(
            "Projet", list(project_options)
        )

        project_id = project_options[project_name]

        with st.expander("Nouveau marché"):

            with st.form("new_marche"):

                numero = st.text_input("N° du marché")
                objet = st.text_input("Objet")
                owner = st.text_input("Maître d'ouvrage")

                market_tva = st.number_input(
                    "TVA du marché (%)",
                    min_value=0.0,
                    max_value=100.0,
                    value=9.0
                )

                if st.form_submit_button("Créer le marché"):

                    if numero.strip():

                        try:

                            execute(
                                """
                                INSERT INTO marches
                                (projet_id, numero, objet,
                                 maitre_ouvrage, tva)
                                VALUES (?, ?, ?, ?, ?)
                                """,
                                (
                                    project_id,
                                    numero.strip(),
                                    objet, owner, market_tva
                                )
                            )

                            st.rerun()

                        except sqlite3.IntegrityError:
                            st.error("Marché déjà existant.")

        markets = query(
            """
            SELECT id, numero
            FROM marches
            WHERE projet_id=?
            ORDER BY id
            """,
            (project_id,)
        )

        if not markets.empty:

            market_options = {
                row.numero: int(row.id)
                for row in markets.itertuples()
            }

            market_name = st.selectbox(
                "Marché", list(market_options)
            )

            market_id = market_options[market_name]

            market = query(
                "SELECT * FROM marches WHERE id=?",
                (market_id,)
            ).iloc[0]

            st.subheader("Bordereau des travaux")

            with st.expander("Ajouter un poste"):

                with st.form("new_poste"):

                    lot = st.text_input("Lot")

                    designation = st.text_input(
                        "Désignation"
                    )

                    unite = st.selectbox(
                        "Unité", UNITES
                    )

                    qte = st.number_input(
                        "Quantité prévue",
                        min_value=0.0
                    )

                    pu = st.number_input(
                        "Prix unitaire HT",
                        min_value=0.0
                    )

                    if st.form_submit_button("Ajouter"):

                        if designation.strip():

                            execute(
                                """
                                INSERT INTO postes_marche
                                (marche_id, lot, designation,
                                 unite, qte_prevue, pu_ht)
                                VALUES (?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    market_id, lot,
                                    designation, unite, qte, pu
                                )
                            )

                            st.rerun()

            postes = query(
                """
                SELECT *
                FROM postes_marche
                WHERE marche_id=?
                ORDER BY id
                """,
                (market_id,)
            )

            if not postes.empty:

                st.dataframe(
                    postes[
                        [
                            "lot", "designation", "unite",
                            "qte_prevue", "pu_ht"
                        ]
                    ],
                    hide_index=True,
                    use_container_width=True
                )

                situations = query(
                    """
                    SELECT id, numero, date_arrete
                    FROM situations_travaux
                    WHERE marche_id=?
                    ORDER BY numero
                    """,
                    (market_id,)
                )

                next_number = (
                    int(situations.numero.max()) + 1
                    if not situations.empty else 1
                )

                st.subheader(
                    f"Situation N° {next_number:02d}"
                )

                previous = query(
                    """
                    SELECT
                        p.id,
                        COALESCE(SUM(q.qte_mois), 0)
                            AS q_precedente
                    FROM postes_marche p
                    LEFT JOIN quantites_situation q
                        ON q.poste_id=p.id
                    WHERE p.marche_id=?
                    GROUP BY p.id
                    """,
                    (market_id,)
                )

                previous_map = dict(
                    zip(
                        previous.id,
                        previous.q_precedente
                    )
                )

                lines = []

                for item in postes.itertuples():

                    lines.append({
                        "Poste ID": int(item.id),
                        "Lot": item.lot,
                        "Désignation": item.designation,
                        "Unité": item.unite,
                        "Prévu": float(item.qte_prevue),
                        "Précédent": float(
                            previous_map.get(item.id, 0)
                        ),
                        "Du mois": 0.0,
                        "P.U. HT": float(item.pu_ht)
                    })

                editor = st.data_editor(
                    pd.DataFrame(lines),
                    hide_index=True,
                    use_container_width=True,
                    disabled=[
                        "Poste ID", "Lot",
                        "Désignation", "Unité",
                        "Prévu", "Précédent", "P.U. HT"
                    ],
                    key=f"situation_{market_id}_{next_number}"
                )

                editor["Du mois"] = pd.to_numeric(
                    editor["Du mois"],
                    errors="coerce"
                )

                if (
                    editor["Du mois"].isna().any()
                    or (editor["Du mois"] < 0).any()
                ):

                    st.error("Quantités invalides.")

                else:

                    editor["Cumulé"] = (
                        editor["Précédent"]
                        + editor["Du mois"]
                    )

                    editor["Montant du mois"] = (
                        editor["Du mois"]
                        * editor["P.U. HT"]
                    )

                    editor["Montant cumulé"] = (
                        editor["Cumulé"]
                        * editor["P.U. HT"]
                    )

                    if (
                        editor["Cumulé"] > editor["Prévu"]
                    ).any():

                        st.warning(
                            "Certaines quantités dépassent "
                            "les quantités prévues."
                        )

                    ht = float(
                        editor["Montant du mois"].sum()
                    )

                    tva = float(market.tva)
                    ttc = ht * (1 + tva / 100)

                    c1, c2, c3 = st.columns(3)

                    c1.metric("HT du mois", money(ht))
                    c2.metric("TVA", f"{tva:g} %")
                    c3.metric("TTC du mois", money(ttc))

                    st.subheader("Verso - Déductions")

                    c1, c2 = st.columns(2)

                    avance = c1.number_input(
                        "Remboursement avances",
                        min_value=0.0
                    )

                    retenue = c2.number_input(
                        "Retenue de garantie",
                        min_value=0.0
                    )

                    penalites = c1.number_input(
                        "Pénalités",
                        min_value=0.0
                    )

                    autres = c2.number_input(
                        "Autres déductions",
                        min_value=0.0
                    )

                    net = (
                        ttc - avance - retenue
                        - penalites - autres
                    )

                    st.metric(
                        "Net indicatif à payer",
                        money(net)
                    )

                    st.warning(
                        "Vérifiez les conditions du marché "
                        "avant émission officielle."
                    )

                    if st.button(
                        "Enregistrer la situation",
                        type="primary"
                    ):

                        try:

                            with connect() as conn:

                                cursor = conn.execute(
                                    """
                                    INSERT INTO situations_travaux
                                    (marche_id, numero, date_arrete,
                                     avance, retenue,
                                     penalites, autres)
                                    VALUES (?, ?, ?, ?, ?, ?, ?)
                                    """,
                                    (
                                        market_id,
                                        next_number,
                                        date.today().isoformat(),
                                        avance, retenue,
                                        penalites, autres
                                    )
                                )

                                situation_id = cursor.lastrowid

                                for _, row in editor.iterrows():

                                    conn.execute(
                                        """
                                        INSERT INTO quantites_situation
                                        (situation_id, poste_id, qte_mois)
                                        VALUES (?, ?, ?)
                                        """,
                                        (
                                            situation_id,
                                            int(row["Poste ID"]),
                                            float(row["Du mois"])
                                        )
                                    )

                            st.success(
                                "Situation enregistrée."
                            )

                            st.rerun()

                        except sqlite3.IntegrityError:
                            st.error("Situation déjà existante.")

                    summary = pd.DataFrame([{
                        "Situation": next_number,
                        "Montant HT": ht,
                        "TVA %": tva,
                        "Montant TTC": ttc,
                        "Avances": avance,
                        "Retenue": retenue,
                        "Pénalités": penalites,
                        "Autres": autres,
                        "Net indicatif": net
                    }])

                    output = BytesIO()

                    with pd.ExcelWriter(
                        output,
                        engine="openpyxl"
                    ) as writer:

                        editor.to_excel(
                            writer,
                            sheet_name="Attachement",
                            index=False
                        )

                        editor.to_excel(
                            writer,
                            sheet_name="Décompte provisoire",
                            index=False
                        )

                        summary.to_excel(
                            writer,
                            sheet_name="Situation",
                            index=False
                        )

                        summary.to_excel(
                            writer,
                            sheet_name="Verso",
                            index=False
                        )

                    st.download_button(
                        "Télécharger Situation Excel",
                        output.getvalue(),
                        file_name=(
                            f"situation_{next_number:02d}.xlsx"
                        ),
                        mime=(
                            "application/vnd.openxmlformats-officedocument."
                            "spreadsheetml.sheet"
                        )
                    )

                if not situations.empty:

                    st.subheader(
                        "Situations enregistrées"
                    )

                    st.dataframe(
                        situations,
                        hide_index=True,
                        use_container_width=True
                    )


# ==================================================
# RAPPORTS
# ==================================================

elif menu == "Rapports":

    sources = {
        "Factures": ("factures", "ttc"),
        "Achats": ("achats", "montant"),
        "Dépenses": ("depenses", "montant"),
        "Salaires": ("salaires", "montant")
    }

    totals = {}

    for label, (table, column) in sources.items():

        totals[label] = float(
            query(
                f"""
                SELECT COALESCE(SUM({column}), 0)
                FROM {table}
                """
            ).iloc[0, 0]
        )

    cols = st.columns(4)

    for col, (label, value) in zip(
        cols, totals.items()
    ):

        col.metric(label, money(value))

    st.warning(
        "Le montant facturé n'est pas "
        "nécessairement encaissé. "
        "Résultats indicatifs."
    )

    difference = (
        totals["Factures"]
        - totals["Achats"]
        - totals["Dépenses"]
        - totals["Salaires"]
    )

    st.metric(
        "Écart indicatif",
        money(difference)
    )


# ==================================================
# PARAMETRES
# ==================================================

elif menu == "Paramètres":

    st.subheader("Informations de l'entreprise")

    if LOGO.exists():
        st.image(str(LOGO), width=230)

    with st.form("company_settings"):

        name = st.text_input(
            "Raison sociale",
            value=COMPANY["name"]
        )

        activity = st.text_input(
            "Activité",
            value=COMPANY["activity"]
        )

        address = st.text_area(
            "Adresse",
            value=COMPANY["address"]
        )

        rc = st.text_input(
            "RC", value=COMPANY["rc"]
        )

        nif = st.text_input(
            "NIF", value=COMPANY["nif"]
        )

        nis = st.text_input(
            "NIS", value=COMPANY["nis"]
        )

        bp = st.text_input(
            "BP", value=COMPANY["bp"]
        )

        submitted = st.form_submit_button(
            "Enregistrer les modifications",
            use_container_width=True
        )

        if submitted:

            COMPANY.update({
                "name": name,
                "activity": activity,
                "address": address,
                "rc": rc,
                "nif": nif,
                "nis": nis,
                "bp": bp
            })

            save_company()

            st.success(
                "Informations enregistrées."
            )

            st.rerun()

    st.divider()

    st.subheader("Sauvegarde")

    st.warning(
        "Conservez vos sauvegardes "
        "dans un emplacement sécurisé."
    )

    st.download_button(
        "Télécharger la base de données",
        DB.read_bytes(),
        file_name="ak_baticom_backup.db",
        mime="application/octet-stream"
    )


# ==================================================
# FOOTER
# ==================================================

st.markdown("""
<div class="ak-footer">
    AK BATICOM ERP PRO |
    EURL AK BATICOM |
    Gestion privée
</div>
""", unsafe_allow_html=True)
