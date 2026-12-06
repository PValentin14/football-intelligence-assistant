"""Accès minimal au classement football-data.org v4."""

import os
import re
import unicodedata
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

from competitions import normalize_competition_code


class FootballAPIError(RuntimeError):
    """Erreur de configuration, de connexion ou de réponse de l'API."""


class FootballQuotaError(FootballAPIError):
    """Quota épuisé ; aucun nouvel essai automatique."""


def _get_json(path: str, params: dict | None = None) -> dict:
    """Protections HTTP des nouveaux endpoints, sans exposer les réponses brutes."""
    load_dotenv(Path(__file__).with_name(".env"), override=False)
    key = os.getenv("FOOTBALL_DATA_API_KEY", "").strip()
    if not key:
        raise FootballAPIError("Configurez FOOTBALL_DATA_API_KEY localement.")
    try:
        response = requests.get(
            f"https://api.football-data.org/v4/{path}", params=params,
            headers={"X-Auth-Token": key}, timeout=(5, 20), allow_redirects=False,
        )
    except requests.Timeout:
        raise FootballAPIError("Délai de connexion ou de lecture dépassé.") from None
    except requests.RequestException:
        raise FootballAPIError("Impossible de contacter football-data.org.") from None
    with response:
        if response.status_code == 429:
            raise FootballQuotaError("Quota API atteint (HTTP 429). Réessayez plus tard.")
        if response.status_code in (401, 403):
            raise FootballAPIError("Accès API refusé : vérifiez la clé et l'abonnement localement.")
        if response.status_code != 200:
            raise FootballAPIError(f"Erreur API (HTTP {response.status_code}).")
        try:
            data = response.json()
        except ValueError:
            raise FootballAPIError("Réponse JSON invalide.") from None
        if not isinstance(data, dict):
            raise FootballAPIError("Structure JSON inattendue.")
        return data


def get_team_matches(team_id: int, limit: int = 5, competition_code: str | None = None) -> dict:
    """Derniers matchs FINISHED reçus de l'API, triés avant limitation.

    fullTime représente le score de fin de match fourni par football-data.org ;
    la durée est conservée pour distinguer prolongations et tirs au but.
    competition_code=None couvre toutes les compétitions ; un code filtre côté API
    et côté Python, car la page v4 des équipes ne documente pas ce paramètre.
    """
    if type(team_id) is not int or team_id <= 0:
        raise ValueError("team_id doit être un entier strictement positif.")
    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("limit doit être un entier entre 1 et 20.")
    code = None if competition_code is None else normalize_competition_code(competition_code)
    params = {"status": "FINISHED"}
    if code:
        params["competitions"] = code
    payload = _get_json(f"teams/{team_id}/matches", params)
    try:
        rows = payload["matches"]
        if not isinstance(rows, list):
            raise ValueError
        finished = []
        for row in rows:
            if row["status"] != "FINISHED":
                continue
            # Avant tri et limite : un autre match ne doit pas occuper une place.
            if code and row["competition"].get("code") != code:
                continue
            date = row["utcDate"]
            timestamp = datetime.fromisoformat(date.replace("Z", "+00:00"))
            if timestamp.tzinfo is None:
                raise ValueError
            home, away = row["homeTeam"], row["awayTeam"]
            if team_id not in (home["id"], away["id"]):
                raise ValueError
            score = row["score"]["fullTime"]
            home_goals, away_goals = score["home"], score["away"]
            competition = row["competition"]["name"]
            if (not all(isinstance(name, str) and name.strip()
                        for name in (home["name"], away["name"], competition))
                    or type(home_goals) is not int or home_goals < 0
                    or type(away_goals) is not int or away_goals < 0):
                raise ValueError
            finished.append((timestamp, {
                "date": date, "home_team": home["name"], "away_team": away["name"],
                "goals": {"home": home_goals, "away": away_goals},
                "competition": competition, "status": "FINISHED",
                "duration": row["score"].get("duration"),
            }))
        if not finished:
            raise FootballAPIError("Aucun match terminé disponible pour cette équipe.")
        finished.sort(key=lambda item: item[0], reverse=True)
        return {"team_id": team_id, "matches": [match for _, match in finished[:limit]]}
    except (KeyError, TypeError, ValueError, AttributeError):
        raise FootballAPIError("Données de matchs incomplètes ou invalides ; aucun score fiable disponible.") from None


def _normalize_team_name(name: str) -> str:
    text = unicodedata.normalize("NFKD", name.casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(re.findall(r"\w+", text))


def resolve_team_id(team_name: str, competition_code: str = "PL") -> dict:
    """Compare les noms officiels, noms courts et sigles, sans table d'IDs inventés."""
    if not isinstance(team_name, str) or not 1 <= len(team_name.strip()) <= 100:
        raise ValueError("Le nom d'équipe doit contenir entre 1 et 100 caractères.")
    query = _normalize_team_name(team_name)
    if not query:
        raise ValueError("Le nom d'équipe doit contenir des lettres ou chiffres.")
    code = normalize_competition_code(competition_code)
    payload = _get_json(f"competitions/{code}/teams")
    try:
        teams = payload["teams"]
        if not isinstance(teams, list) or not teams:
            raise ValueError
        exact, partial = {}, {}
        for team in teams:
            team_id, name = team["id"], team["name"]
            if type(team_id) is not int or team_id <= 0 or not isinstance(name, str) or not name.strip():
                raise ValueError
            aliases = [team.get(field) for field in ("name", "shortName", "tla")]
            aliases = [_normalize_team_name(alias) for alias in aliases if isinstance(alias, str)]
            candidate = {"team_id": team_id, "name": name}
            if query in aliases:
                exact[team_id] = candidate
            elif any(f" {query} " in f" {alias} " for alias in aliases):
                partial[team_id] = candidate
        candidates = list((exact or partial).values())
        if len(candidates) == 1:
            return {"status": "resolved", "competition": code, **candidates[0]}
        return {"status": "ambiguous" if candidates else "not_found",
                "competition": code, "candidates": candidates,
                "message": "Précisez le nom du club ou la compétition ; aucun ID n'est sélectionné."}
    except (KeyError, TypeError, ValueError):
        raise FootballAPIError("Liste d'équipes absente, incomplète ou invalide.") from None


def get_league_standings(competition_code: str = "PL") -> dict:
    """Retourne les classements TOTAL sous forme de dictionnaire simple.

    Lève FootballAPIError en cas d'échec, sans exposer le jeton.
    Aucun nouvel essai automatique n'est effectué pour préserver le quota.
    Pour CL, la présence d'un classement dépend de la phase et de l'API.
    """
    code = normalize_competition_code(competition_code)
    payload = _get_json(f"competitions/{code}/standings")
    try:
        standings = []
        for group in payload["standings"]:
            if group["type"] != "TOTAL":
                continue
            teams = []
            for row in group["table"]:
                name, position, points = row["team"]["name"], row["position"], row["points"]
                if (not isinstance(name, str) or type(position) is not int
                        or type(points) is not int):
                    raise ValueError
                teams.append({"name": name, "position": position, "points": points})
            standings.append({"group": group.get("group"), "teams": teams})
            if code == "CL":
                standings[-1]["stage"] = group.get("stage")
        if not standings or not any(group["teams"] for group in standings):
            raise FootballAPIError("Aucun classement TOTAL disponible pour cette compétition.")
        return {"competition": code, "standings": standings}
    except (ValueError, KeyError, TypeError):
        raise FootballAPIError("Réponse JSON invalide ou structure de classement inattendue.") from None
