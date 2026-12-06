"""Petits documents fictifs générés localement ; aucun accès réseau."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf

from document_ingestion import (clean_markdown, extract_pdf, markdown_sections,
                                prepare_documents, sha256_file)


class DocumentIngestionTests(unittest.TestCase):
    def setUp(self):
        block = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        block.start()
        self.addCleanup(block.stop)
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.raw = self.root / "documents" / "raw"
        self.raw.mkdir(parents=True)

    def make_pdf(self):
        path = self.raw / "fictif.pdf"
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((72, 72), "Fictitious tactics report")
            pdf.new_page().insert_text((72, 72), "Passing accuracy: 91 percent")
            pdf.new_page()  # Page d'image sans texte, signalée plutôt qu'inventée.
            pdf.set_toc([[1, "Tactics", 1], [1, "Statistics", 2]])
            pdf.save(path)
        return path

    def test_pdf_page_numbers_text_toc_and_empty_page(self):
        result = extract_pdf(self.make_pdf())
        self.assertEqual([page["page_number"] for page in result["pages"]], [1, 2, 3])
        self.assertIn("91 percent", result["pages"][1]["text"])
        self.assertEqual(result["empty_pages"], [3])
        self.assertEqual(result["sections"][1], {"title": "Statistics", "page_number": 2})

    def test_uefa_cleaner_keeps_analysis_stats_links_and_headings(self):
        source = """Menu du site
## Article summary
An article about a fictional player.
## Article top media content
![Statistics](https://example.invalid/chart.png)
## Article body
The player completed 476 passes (91%).
## Creativity
0 seconds of 0 secondsVolume 0%
Play/PauseSPACE
00:00
This video illustrates the 3v2 build-up.
[Source analysis](https://example.invalid/analysis)
## More like this
Unrelated story
Official global sponsors
Sponsor
"""
        result = clean_markdown(source, "uefa", "Fictional analysis")
        for phrase in ("476 passes (91%)", "## Creativity", "3v2", "https://example.invalid/analysis", "chart.png"):
            self.assertIn(phrase, result)
        for phrase in ("Menu du site", "Volume", "Play/Pause", "Unrelated story", "Sponsor"):
            self.assertNotIn(phrase, result)

    def test_substack_preserves_numbers_tables_contributions_and_sources(self):
        source = """# Publication
SubscribeSign in
# Scouting PSG
### Fictional tactical report
[Fictional author](https://example.invalid/author)
May 29, 2026

221

35

20

Share

## Matchup overview
Possession: 63%; xG: 0.84 vs 1.38.
Billy's BBQ is a reader-supported publication. Subscribe to support.
Subscribe
## Set pieces
Contribution by [Jake](https://example.invalid/jake).
| Team | Shots |
| A | 20 |

35

Final useful analysis.
Billy's BBQ is a reader-supported publication. Subscribe to support.
Subscribe
User avatar
221 Likes
#### Discussion about this post
A comment, not the article.
"""
        result = clean_markdown(source, "substack")
        for value in ("63%", "0.84 vs 1.38", "## Set pieces", "https://example.invalid/jake", "| A | 20 |", "\n35\n", "Final useful analysis"):
            self.assertIn(value, result)
        for value in ("221", "Subscribe", "reader-supported", "User avatar", "A comment"):
            self.assertNotIn(value, result)

    def test_generic_profile_is_conservative_and_code_headings_ignored(self):
        text = "# Tactics\n\n123\n\n```python\n# Not a section\n```\n\n## Stats\n"
        self.assertEqual(clean_markdown(text), text)
        self.assertEqual(markdown_sections(text), ["Tactics", "Stats"])
        with self.assertRaises(ValueError):
            clean_markdown(text, "unknown")
        with self.assertRaises(ValueError):
            clean_markdown(text, "uefa")

    def test_processing_manifest_unknown_metadata_and_raw_unchanged(self):
        pdf = self.make_pdf()
        article = self.raw / "fictif.md"
        article.write_text("# Fictional study\n\nAccuracy: 90%.\n", encoding="utf-8")
        hashes = {path: sha256_file(path) for path in (pdf, article)}
        inspected = prepare_documents(self.root)
        self.assertEqual(len(inspected["documents"]), 2)
        self.assertFalse((self.root / "documents" / "manifest.json").exists())
        result = prepare_documents(self.root, write=True)
        self.assertFalse(result["errors"])
        for doc in result["documents"]:
            for key in ("document_id", "title", "author", "source", "url", "date", "season", "format", "original_path", "access_level"):
                self.assertIn(key, doc)
            self.assertIsNone(doc["date"])
            self.assertIsNone(doc["url"])
            self.assertEqual(doc["access_level"], "public")
            self.assertEqual(doc["manual_review_status"], "pending")
            self.assertTrue((self.root / doc["processed_path"]).exists())
            self.assertEqual(sha256_file(self.root / doc["original_path"]), doc["sha256"])
            if doc["format"] == "pdf":
                pages = json.loads((self.root / doc["pages_path"]).read_text(encoding="utf-8"))["pages"]
                self.assertEqual(pages[-1]["page_number"], 3)
        for path, digest in hashes.items():
            self.assertEqual(sha256_file(path), digest)
        self.assertEqual([doc["document_id"] for doc in result["documents"]],
                         [doc["document_id"] for doc in prepare_documents(self.root)["documents"]])

    def test_missing_files_not_fabricated_and_bad_pdf_reported(self):
        self.assertEqual(prepare_documents(self.root)["documents"], [])
        (self.raw / "broken.pdf").write_bytes(b"not a PDF")
        (self.raw / "ignored.csv").write_text("not supported", encoding="utf-8")
        result = prepare_documents(self.root, write=True)
        self.assertEqual(result["documents"], [])
        self.assertEqual(len(result["errors"]), 1)
        self.assertEqual(len(result["ignored_files"]), 1)


if __name__ == "__main__":
    unittest.main()
