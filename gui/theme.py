"""Thème clair/sombre de l'application (palette Qt + feuille de style).

Les cases numériques et listes déroulantes ne sont pas stylées en QSS (cela casse
leurs flèches) : la palette Fusion suffit. La feuille de style ne fixe aucune police de texte : les zones d'alignement gardent
la police monospace donnée par police_mono() (setFont), qu'une règle QSS écraserait.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFontDatabase, QPalette

CHOIX = {"systeme": "Système", "clair": "Clair", "sombre": "Sombre"}

COULEURS = {
    "clair": {"fond": "#f4f5f7", "surface": "#ffffff", "texte": "#1d1f23", "discret": "#5f6670",
              "bord": "#c9ced6", "accent": "#2f6fdb", "accent_texte": "#ffffff",
              "survol": "#e6ebf3", "desactive": "#a3a9b2",
              "alerte": "#fff3d1", "alerte_bord": "#c98a00"},
    "sombre": {"fond": "#1f2125", "surface": "#2a2d32", "texte": "#e6e8eb", "discret": "#a2a8b1",
               "bord": "#41454d", "accent": "#5b8ff0", "accent_texte": "#0f1115",
               "survol": "#343840", "desactive": "#6b7079",
               "alerte": "#40351a", "alerte_bord": "#c79a3a"},
}


def police_mono():
    """Police à chasse fixe du système (alignements, sorties texte)."""
    return QFontDatabase.systemFont(QFontDatabase.FixedFont)


def theme_effectif(app, choix):
    """'clair' ou 'sombre' ; 'systeme' suit le réglage du système d'exploitation."""
    if choix in COULEURS:
        return choix
    sombre = app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    return "sombre" if sombre else "clair"


def palette(nom):
    c = {k: QColor(v) for k, v in COULEURS[nom].items()}
    p = QPalette()
    for role, cle in ((QPalette.Window, "fond"), (QPalette.WindowText, "texte"),
                      (QPalette.Base, "surface"), (QPalette.AlternateBase, "survol"),
                      (QPalette.Text, "texte"), (QPalette.Button, "surface"),
                      (QPalette.ButtonText, "texte"), (QPalette.ToolTipBase, "surface"),
                      (QPalette.ToolTipText, "texte"), (QPalette.PlaceholderText, "discret"),
                      (QPalette.Highlight, "accent"), (QPalette.HighlightedText, "accent_texte"),
                      (QPalette.Link, "accent")):
        p.setColor(role, c[cle])
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, c["desactive"])
    return p


def feuille_de_style(nom):
    c = COULEURS[nom]
    return f"""
QGroupBox {{
    border: 1px solid {c['bord']}; border-radius: 6px;
    margin-top: 1.1em; padding: 8px 8px 6px 8px; background: {c['surface']};
}}
QGroupBox[serre="titre"] {{ padding: 3px 8px 2px 8px; }}
QGroupBox[serre="sans titre"] {{ padding: 3px 8px 2px 8px; margin-top: 0; }}
QGroupBox::title {{
    subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {c['discret']};
}}
QPushButton {{
    background: {c['surface']}; color: {c['texte']};
    border: 1px solid {c['bord']}; border-radius: 5px; padding: 4px 12px;
}}
QPushButton:hover {{ background: {c['survol']}; border-color: {c['accent']}; }}
QPushButton:pressed {{ background: {c['accent']}; color: {c['accent_texte']}; }}
QPushButton:checked {{ border: 2px solid {c['accent']}; background: {c['survol']}; }}
QPushButton:disabled {{ color: {c['desactive']}; border-color: {c['bord']}; background: {c['fond']}; }}
QLineEdit, QTextEdit, QPlainTextEdit, QListWidget, QTableWidget, QTreeWidget {{
    background: {c['surface']}; color: {c['texte']};
    border: 1px solid {c['bord']}; border-radius: 4px; padding: 2px 4px;
    selection-background-color: {c['accent']}; selection-color: {c['accent_texte']};
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{ border-color: {c['accent']}; }}
QMenuBar {{ background: {c['fond']}; color: {c['texte']}; }}
QMenuBar::item:selected {{ background: {c['survol']}; }}
QMenu {{ background: {c['surface']}; color: {c['texte']}; border: 1px solid {c['bord']}; }}
QMenu::item:selected {{ background: {c['accent']}; color: {c['accent_texte']}; }}
QMenu::item:disabled {{ color: {c['desactive']}; }}
QStatusBar {{ background: {c['fond']}; color: {c['discret']}; border-top: 1px solid {c['bord']}; }}
QStatusBar QLabel {{ color: {c['discret']}; padding: 0 6px; }}
QLabel#accueil {{
    color: {c['discret']}; font-size: 15px;
    border: 2px dashed {c['bord']}; border-radius: 10px; padding: 24px;
}}
QLabel#note {{ color: {c['discret']}; }}
QLabel#perime {{
    background: {c['alerte']}; color: {c['texte']};
    border: 1px solid {c['alerte_bord']}; border-radius: 4px; padding: 3px 8px;
}}
QSplitter::handle {{ background: {c['bord']}; border-radius: 2px; margin: 2px; }}
QSplitter::handle:hover {{ background: {c['accent']}; }}
QToolTip {{ background: {c['surface']}; color: {c['texte']}; border: 1px solid {c['bord']}; }}
"""


def appliquer_theme(app, choix="systeme"):
    """Applique le thème à toute l'application (fenêtres et dialogues). Retourne le thème effectif."""
    nom = theme_effectif(app, choix)
    app.setStyle("Fusion")          # rendu identique sous Windows, Linux et macOS
    app.setPalette(palette(nom))
    app.setStyleSheet(feuille_de_style(nom))
    return nom
