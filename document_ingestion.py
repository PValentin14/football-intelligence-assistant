"""Préparation locale de documents ; aucun réseau, OCR, chunking ou embedding."""

import hashlib
import json
import re
from pathlib import Path

import pymupdf


def extract_pdf(path: Path) -> dict:
    """Extrait le texte page par page ; les numéros sont physiques, base 1."""
    with pymupdf.open(path) as pdf:
        if pdf.needs_pass:
            raise ValueError("PDF protégé par mot de passe : extraction impossible.")
        pages = [{"page_number": index + 1, "text": page.get_text("text", sort=True)}
                 for index, page in enumerate(pdf)]
        sections = [{"title": title, "page_number": page}
                    for _, title, page in pdf.get_toc()]
        if not sections:
            # Détecte les entrées du sommaire imprimé, sans inventer de titres.
            for page in pages[:6]:
                if not re.search(r"\bCONTENTS\b|\bSOMMAIRE\b", page["text"]):
                    continue
                for line in page["text"].splitlines():
                    match = re.fullmatch(r"\s*([A-Z][A-Z :’'\-]+?)\s{2,}(\d{1,3})\s*", line)
                    if match:
                        sections.append({"title": match[1].strip(), "printed_page": int(match[2])})
        return {"pages": pages, "sections": sections, "pdf_metadata": pdf.metadata,
                "empty_pages": [page["page_number"] for page in pages if not page["text"].strip()]}


def markdown_sections(text: str) -> list[str]:
    """Titres Markdown ATX, sans interpréter les blocs de code comme des titres."""
    titles, fence = [], False
    for line in text.splitlines():
        if re.match(r"^\s*(```|~~~)", line):
            fence = not fence
        if not fence:
            match = re.match(r"^#{1,6}\s+(.+?)\s*#*\s*$", line)
            if match:
                titles.append(match[1])
    return titles


def clean_markdown(text: str, profile: str = "generic", title: str | None = None) -> str:
    """Règles ciblées sur les exports présents ; chiffres, analyses et liens conservés.

    Un profil inconnu est refusé. Le profil générique reste conservateur.
    Les images ne sont pas téléchargées : leurs références sont conservées.
    """
    if profile not in {"generic", "uefa", "substack"}:
        raise ValueError("Profil de nettoyage inconnu.")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if profile == "uefa":
        start = re.search(r"^## Article (?:summary|body)\s*$", text, re.M)
        if not start:
            raise ValueError("Début d'article UEFA non identifié : vérification manuelle nécessaire.")
        text = text[start.start():]
        text = re.split(r"^## More like this\s*$|^Official global sponsors\s*$", text, maxsplit=1, flags=re.M)[0]
        text = re.sub(r"^## Article top media content\s*$", "", text, flags=re.M)
        # Contrôles vidéo : filtrage ligne par ligne, jamais un bloc d'analyse entier.
        controls = re.compile(
            r"^(?:\d+ seconds of .*Volume.*|Press shift question mark.*|Keyboard Shortcuts.*|"
            r"Shortcuts Open/Close.*|Play/Pause.*|Increase Volume.*|Decrease Volume.*|"
            r"Seek Forward.*|Seek Backward.*|Captions On/Off.*|Fullscreen/Exit Fullscreen.*|"
            r"Mute/Unmute.*|Decrease Caption Size.*|Increase Caption Size.*|Seek %.*|Live|\d{2}:\d{2}(?::\d{2})?)$"
        )
        text = "\n".join(line for line in text.splitlines() if not controls.fullmatch(line.strip()))
        if title:
            text = f"# {title}\n\n{text}"
    elif profile == "substack":
        # Ce profil vise l'export Scouting PSG, et refuse un autre début plutôt que tronquer au hasard.
        start = re.search(r"^# Scouting PSG\s*$", text, re.M)
        if not start:
            raise ValueError("Titre de l'article Substack non identifié : vérification manuelle nécessaire.")
        text = text[start.start():]
        text = re.split(r"^#{1,6} Discussion about this post\s*$", text, maxsplit=1, flags=re.M)[0]
        banners = list(re.finditer(r"^Billy['’]s BBQ is a reader-supported publication\..*$", text, re.M))
        if banners and re.search(r"avatar|Restacks|PreviousNext", text[banners[-1].end():], re.I):
            text = text[:banners[-1].start()]
        text = re.sub(r"^Billy['’]s BBQ is a reader-supported publication\..*$", "", text, flags=re.M)
        # Les compteurs sociaux sont retirés seulement dans le bloc de métadonnées initial.
        text = re.sub(r"(^[A-Z][a-z]+ \d{1,2}, \d{4}\s*\n)(?:\s*\d+\s*\n)+\s*Share\s*\n",
                      r"\1", text, count=1, flags=re.M)
    if profile != "generic":
        text = "\n".join(line for line in text.splitlines()
                         if line.strip() not in {"Subscribe", "SubscribeSign in", "Share", "Go back", "Top"})
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def document_metadata(path: Path, text: str) -> dict:
    """Métadonnées observées dans les exports locaux, jamais déduites d'Internet."""
    data = {"title": path.stem, "author": None, "source": None, "url": None,
            "date": None, "season": None, "cleaning_profile": "generic", "metadata_notes": []}
    if path.suffix.lower() == ".pdf":
        if "2025/26" in text and "TECHNICAL" in text and "REPORT" in text:
            data.update(title="Technical Report 2025/26", source="UEFA", season="2025-2026")
            data["metadata_notes"].append("Titre et saison lus sur la couverture ; source indiquée par le corpus fourni. URL et date de publication non présentes dans les métadonnées inspectées.")
    elif "## Article body" in text and "UEFA" in text:
        title = re.search(r"^UEFA Champions League - (.+) - News\s*$", text, re.M)
        url = re.search(r"\[Skip to main content\]\((https://www\.uefa\.com/[^)#]+)(?:#[^)]*)?\)", text)
        data.update(title=title[1] if title else path.stem, source="UEFA.com",
                    author="UEFA's game insights unit" if "UEFA's game insights unit" in text else None,
                    url=url[1] if url else None, cleaning_profile="uefa")
        if "2025_26" in text:
            data["season"] = "2025-2026"
        data["metadata_notes"].append("Date de publication absente ; les dates des articles recommandés ne sont pas utilisées. Saison étayée par les références médias 2025_26.")
    elif "# Scouting PSG" in text and "Billy Carpenter" in text:
        date = re.search(r"^May 29, 2026\s*$", text, re.M)
        url = re.search(r"https://billycarpenter\.substack\.com/p/scouting-psg(?=/|[)\s])", text)
        data.update(title="Scouting PSG", author="Billy Carpenter", source="Billy’s BBQ / Substack",
                    url=url[0] if url else None, date="2026-05-29" if date else None,
                    season="2025-2026" if date else None, cleaning_profile="substack")
        data["metadata_notes"].append("Date visible dans l'export ; URL canonique tirée des liens de commentaires. Saison inférée du contexte de fin de saison et de la date, à confirmer manuellement. Contributions de Jake / Set Piece Sicko et Bastian mentionnées dans le corps.")
    return data


def inspect_document(path: Path, project_root: Path) -> tuple[dict, dict]:
    """Retourne entrée du manifest et données d'inspection/préparation."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        extracted = extract_pdf(path)
        raw_text = "\n".join(page["text"] for page in extracted["pages"])
        metadata = document_metadata(path, raw_text[:20000])
        cleaned = "\n\n".join(f"## Page {page['page_number']}\n\n{page['text'].strip()}"
                                for page in extracted["pages"]) + "\n"
        sections = extracted["sections"]
    elif suffix == ".md":
        raw_text = path.read_text(encoding="utf-8-sig")
        metadata = document_metadata(path, raw_text)
        cleaned = clean_markdown(raw_text, metadata["cleaning_profile"], metadata["title"])
        sections = markdown_sections(cleaned)
        extracted = {"pages": None, "empty_pages": []}
    else:
        raise ValueError("Format non pris en charge.")
    relative = path.relative_to(project_root).as_posix()
    document_id = re.sub(r"[^a-zA-Z0-9_-]", "_", path.stem) + "_" + hashlib.sha256(relative.encode()).hexdigest()[:8]
    entry = {"document_id": document_id, **metadata, "format": suffix[1:],
             "original_path": relative, "access_level": "public",
             "rights_note": "Public dans l'application ne signifie pas libre de droits. Droits d'utilisation et de redistribution à vérifier séparément.",
             "sha256": sha256_file(path), "manual_review_status": "pending"}
    info = {"size_bytes": path.stat().st_size,
            "page_count": len(extracted["pages"]) if suffix == ".pdf" else None,
            "original_characters": len(raw_text), "processed_characters": len(cleaned),
            "sections": sections, "original_sections": markdown_sections(raw_text) if suffix == ".md" else sections,
            "empty_pages": extracted["empty_pages"], "cleaned_text": cleaned,
            "pages": extracted["pages"], "pdf_metadata": extracted.get("pdf_metadata")}
    return entry, info


def prepare_documents(project_root: Path, write: bool = False) -> dict:
    """Inspecte uniquement raw ; écrit manifest et textes seulement avec write=True."""
    raw = project_root / "documents" / "raw"
    output = project_root / "documents" / "processed"
    entries, inspections, ignored, errors = [], {}, [], []
    files = sorted(raw.rglob("*")) if raw.exists() else []
    if write:
        output.mkdir(parents=True, exist_ok=True)
    for path in files:
        if not path.is_file():
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(raw.resolve()):
            errors.append({"path": path.name, "error": "Lien ou chemin hors raw refusé."})
            continue
        if path.suffix.lower() not in {".pdf", ".md"}:
            ignored.append(path.relative_to(project_root).as_posix())
            continue
        try:
            entry, info = inspect_document(path, project_root)
        except (ValueError, RuntimeError, OSError, UnicodeError) as error:
            errors.append({"path": path.relative_to(project_root).as_posix(), "error": str(error)})
            continue
        if write:
            target = output / f"{entry['document_id']}.md"
            target.write_text(info["cleaned_text"], encoding="utf-8")
            entry["processed_path"] = target.relative_to(project_root).as_posix()
            if info["pages"] is not None:
                pages_path = output / f"{entry['document_id']}.pages.json"
                pages_path.write_text(json.dumps({"document_id": entry["document_id"], "pages": info["pages"]}, ensure_ascii=False, indent=2), encoding="utf-8")
                entry["pages_path"] = pages_path.relative_to(project_root).as_posix()
        entries.append(entry)
        inspections[entry["document_id"]] = {key: value for key, value in info.items()
                                             if key not in {"cleaned_text", "pages"}}
    result = {"schema_version": 1, "documents": entries, "inspections": inspections,
              "ignored_files": ignored, "errors": errors,
              "review_note": "Extraction texte uniquement : images, tableaux complexes et vidéos nécessitent une vérification visuelle, sans OCR automatique."}
    if write:
        manifest = {"schema_version": 1, "documents": entries}
        (project_root / "documents" / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        (output / "inspection_report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
