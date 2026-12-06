"""Codes football-data.org pris en charge et alias explicites, sans déduction."""

import unicodedata


COMPETITIONS = {
    "PL": ("Premier League", "English Premier League", "EPL", "première division anglaise", "championnat anglais"),
    "FL1": ("Ligue 1", "L1", "Ligue 1 française", "French Ligue 1", "French League", "championnat de France"),
    "PD": ("La Liga", "LaLiga", "Primera Division", "Primera División", "Spanish La Liga", "championnat espagnol"),
    "BL1": ("Bundesliga", "1. Bundesliga", "German Bundesliga", "championnat allemand"),
    "SA": ("Serie A", "Série A italienne", "Italian Serie A", "championnat italien"),
    "DED": ("Eredivisie", "Dutch Eredivisie", "championnat néerlandais", "championnat des Pays-Bas"),
    "PPL": ("Primeira Liga", "Liga Portugal", "Portuguese Primeira Liga", "Portuguese League", "championnat portugais"),
    "BSA": ("Brasileirão Série A", "Brasileirão", "Brasileirao", "Brazilian Serie A", "Brazilian Série A", "championnat brésilien"),
    "ELC": ("Championship", "EFL Championship", "English Championship", "English League Championship", "deuxième division anglaise"),
    "CL": ("Champions League", "UEFA Champions League", "Ligue des champions", "Ligue des champions de l'UEFA", "UCL"),
}


def _normalize_name(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.replace("’", "'").replace("-", " ").split())


_ALIASES = {
    _normalize_name(alias): code
    for code, names in COMPETITIONS.items()
    for alias in (code, *names)
}
COMPETITION_GUIDE = "; ".join(f"{names[0]}={code}" for code, names in COMPETITIONS.items())


def normalize_competition_code(value: str) -> str:
    """Retourne un des dix codes officiels ; corrige L1 vers FL1.

    Refuse toute valeur inconnue avec ValueError, sans reproduire l'entrée
    dans le message (elle pourrait contenir un secret).
    """
    if not isinstance(value, str):
        raise ValueError("La compétition doit être une chaîne connue.")
    code = _ALIASES.get(_normalize_name(value))
    if code is None:
        raise ValueError("Compétition inconnue. Précisez un nom ou un code pris en charge.")
    return code
