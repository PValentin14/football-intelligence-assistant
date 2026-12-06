"""Retrieval testé avec FAISS réel et un encodeur déterministe sans modèle."""

import json
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import Mock, patch

import faiss
import numpy as np

import rag_index as rag


class FakeEncoder:
    model_name = "fake-local-test-encoder"

    def __init__(self):
        self.inputs = []

    def encode(self, texts):
        self.inputs.extend(texts)
        return np.array([[text.lower().count("vitinha") + 0.1,
                          text.lower().count("pressing") + 0.1,
                          text.lower().count("corner") + 0.1] for text in texts], dtype=np.float64)


def metadata(document_id="article", **overrides):
    return {"document_id": document_id, "title": "Fictional study", "source": "Fictional source",
            "url": None, "access_level": "public", "manual_review_status": "pending",
            "format": "md", "processed_path": f"documents/processed/{document_id}.md", **overrides}


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        blocker = patch("socket.socket.connect", side_effect=AssertionError("Réseau interdit"))
        blocker.start()
        self.addCleanup(blocker.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "documents/processed").mkdir(parents=True)
        self.doc = metadata()
        self.write_corpus([self.doc], {"article": "# Vitinha\n\nVitinha vitinha pressing.\n\n# Corners\n\ncorner corner corner."})
        self.encoder = FakeEncoder()
        suppress = warnings.catch_warnings()
        suppress.__enter__()
        self.addCleanup(suppress.__exit__, None, None, None)
        warnings.simplefilter("ignore", UserWarning)

    def write_corpus(self, docs, texts):
        for doc in docs:
            path = self.root / doc["processed_path"]
            path.write_text(texts.get(doc["document_id"], ""), encoding="utf-8")
        (self.root / "documents/manifest.json").write_text(json.dumps({"documents": docs}), encoding="utf-8")

    def build(self):
        return rag.build_index(self.root, encoder=self.encoder)

    def test_chunk_size_overlap_sections_and_stable_ids(self):
        words = [f"word{i}" for i in range(700)]
        document = {"metadata": self.doc, "units": [("# First\n\n" + " ".join(words) + "\n\n# Second\n\nother section", None)]}
        chunks = rag.chunk_document(document)
        self.assertEqual([len(chunk["text"].split()) for chunk in chunks[:2]], [300, 300])
        self.assertEqual(chunks[0]["text"].split()[-40:], chunks[1]["text"].split()[:40])
        self.assertEqual(chunks[-1]["section"], "Second")
        self.assertNotIn("word", chunks[-1]["text"])
        self.assertEqual(chunks, rag.chunk_document(document))
        self.assertEqual(len({chunk["chunk_id"] for chunk in chunks}), len(chunks))

    def test_paragraph_boundaries_and_short_sections(self):
        paragraphs = [" ".join([f"a{i}"] * 130) for i in range(5)]
        chunks = rag.chunk_document({"metadata": self.doc, "units": [("# Tactics\n" + "\n\n".join(paragraphs), None)]})
        self.assertEqual(len(chunks[0]["text"].split()), 260)
        self.assertTrue(chunks[0]["text"].endswith("a1"))

    def test_pdf_pages_and_sections_are_preserved(self):
        doc = {"metadata": metadata(format="pdf"), "units": [
            ("PRESS RESISTANCE\n\n" + " ".join(["alpha"] * 200), 4),
            (" ".join(["beta"] * 200), 5),
            ("SET PLAYS\n\n" + " ".join(["corner"] * 50), 6)]}
        chunks = rag.chunk_document(doc)
        self.assertEqual(chunks[0]["section"], "PRESS RESISTANCE")
        self.assertEqual(chunks[0]["pages"], [4, 5])
        self.assertEqual((chunks[0]["page_start"], chunks[0]["page_end"]), (4, 5))
        self.assertEqual(chunks[-1]["pages"], [6])
        self.assertEqual(chunks[-1]["section"], "SET PLAYS")

    def test_token_budget_reduces_chunks_without_lost_text(self):
        words = [f"word{i}" for i in range(400)]
        chunks = rag.chunk_document({"metadata": self.doc, "units": [(" ".join(words), 1)]},
                                    fits=lambda text: len(text.split()) <= 120)
        self.assertTrue(all(len(chunk["text"].split()) <= 120 for chunk in chunks))
        self.assertEqual(set(words), {word for chunk in chunks for word in chunk["text"].split()})

    def test_build_real_faiss_float32_norms_prefixes_and_topk(self):
        config = self.build()
        index, chunks, loaded = rag.load_index(self.root)
        self.assertIsInstance(index, faiss.IndexFlatIP)
        self.assertEqual(index.ntotal, len(chunks))
        self.assertEqual(config["dimension"], 3)
        vectors = index.reconstruct_n(0, index.ntotal)
        self.assertEqual(vectors.dtype, np.float32)
        np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-6)
        self.assertTrue(all(value.startswith("passage: ") for value in self.encoder.inputs))
        hits = rag.search(self.root, "vitinha pressing", 20, self.encoder)
        self.assertEqual(len(hits), 2)
        self.assertEqual(hits[0]["section"], "Vitinha")
        self.assertGreater(hits[0]["score"], hits[1]["score"])
        self.assertEqual(self.encoder.inputs[-1], "query: vitinha pressing")
        self.assertEqual(loaded["document_fingerprints"], config["document_fingerprints"])

    def test_bad_embeddings_dimension_zero_nan_and_model_mismatch(self):
        for vectors in ([[0, 0, 0]], [[float("nan"), 1]], [1, 2], [[1], [2]]):
            with self.subTest(vectors=vectors), self.assertRaises(rag.RetrievalError):
                rag.encode_normalized(Mock(encode=Mock(return_value=vectors)), ["text"], "query: ")
        self.build()
        wrong = Mock(model_name=self.encoder.model_name, encode=Mock(return_value=[[1, 0]]))
        with self.assertRaises(rag.RetrievalError):
            rag.search(self.root, "question", encoder=wrong)
        wrong.model_name = "another-model"
        with self.assertRaises(rag.RetrievalError):
            rag.search(self.root, "question", encoder=wrong)

    def test_metadata_and_index_file_integrity_before_faiss_read(self):
        for filename in ("index.faiss", "chunks.json"):
            self.build()
            with (self.root / "rag_store" / filename).open("ab") as file:
                file.write(b"corrupt")
            with patch("rag_index.faiss.read_index") as read:
                with self.assertRaises(rag.RetrievalError):
                    rag.load_index(self.root)
                read.assert_not_called()

    def test_config_dimension_count_and_duplicate_metadata_mismatch(self):
        for key, value in (("dimension", 99), ("chunk_count", 99), ("dtype", "float64")):
            self.build()
            path = self.root / "rag_store/config.json"
            config = rag.read_json(path)
            config[key] = value
            path.write_text(json.dumps(config), encoding="utf-8")
            with self.assertRaises(rag.RetrievalError):
                rag.load_index(self.root)
        self.build()
        path = self.root / "rag_store/chunks.json"
        chunks = rag.read_json(path)
        chunks[1]["chunk_id"] = chunks[0]["chunk_id"]
        path.write_text(json.dumps(chunks), encoding="utf-8")
        config_path = self.root / "rag_store/config.json"
        config = rag.read_json(config_path)
        config["file_hashes"]["chunks.json"] = rag.file_hash(path)
        config_path.write_text(json.dumps(config), encoding="utf-8")
        with self.assertRaises(rag.RetrievalError):
            rag.load_index(self.root)

    def test_changed_corpus_is_stale(self):
        self.build()
        (self.root / self.doc["processed_path"]).write_text("modified", encoding="utf-8")
        with self.assertRaises(rag.RetrievalError):
            rag.load_index(self.root)

    def test_absent_data_query_validation_and_no_model_load(self):
        with patch("rag_index.get_encoder") as model:
            with self.assertRaises(rag.RetrievalError):
                rag.search(self.root, "question")
            self.write_corpus([], {})
            with self.assertRaises(rag.RetrievalError):
                rag.build_index(self.root)
            model.assert_not_called()
        for question, top_k in (("", 5), ("text", 0), ("text", True)):
            with self.assertRaises(rag.RetrievalError):
                rag.search(self.root, question, top_k, self.encoder)

    def test_missing_text_and_pdf_traceability_rejected(self):
        self.write_corpus([self.doc], {"article": ""})
        with self.assertRaises(rag.RetrievalError):
            rag.load_corpus(self.root)
        pdf = metadata(format="pdf")
        self.write_corpus([pdf], {"article": "text"})
        with self.assertRaises(rag.RetrievalError):
            rag.load_corpus(self.root)
        pdf["pages_path"] = "documents/processed/pages.json"
        self.write_corpus([pdf], {"article": "text"})
        (self.root / pdf["pages_path"]).write_text(json.dumps({"document_id": "article", "pages": [
            {"page_number": 1, "text": "text"}, {"page_number": 3, "text": "bad"}]}), encoding="utf-8")
        with self.assertRaises(rag.RetrievalError):
            rag.load_corpus(self.root)

    def test_encoder_cache_loaded_once_and_download_requires_opt_in(self):
        # Pas d'import de la bibliothèque lourde ni de téléchargement en test.
        fake_library = Mock()
        rag._ENCODERS.clear()
        self.addCleanup(rag._ENCODERS.clear)
        with patch.dict("sys.modules", {"sentence_transformers": fake_library}):
            first = rag.get_encoder(self.root)
            self.assertIs(first, rag.get_encoder(self.root, allow_download=True))
            fake_library.SentenceTransformer.assert_called_once()
            self.assertTrue(fake_library.SentenceTransformer.call_args.kwargs["local_files_only"])
            self.assertEqual(fake_library.SentenceTransformer.call_args.kwargs["device"], "cpu")
            rag._ENCODERS.clear()
            fake_library.SentenceTransformer.reset_mock()
            fake_library.SentenceTransformer.side_effect = OSError("offline")
            with self.assertRaises(rag.RetrievalError):
                rag.get_encoder(self.root)
            fake_library.SentenceTransformer.assert_called_once()
            rag._ENCODERS.clear()
            fake_library.SentenceTransformer.reset_mock()
            fake_library.SentenceTransformer.side_effect = [OSError("cache absent"), Mock()]
            rag.get_encoder(self.root, allow_download=True)
            self.assertEqual(fake_library.SentenceTransformer.call_count, 2)
            self.assertFalse(fake_library.SentenceTransformer.call_args.kwargs["local_files_only"])

    def test_no_source_files_modified(self):
        paths = [self.root / "documents/manifest.json", self.root / self.doc["processed_path"]]
        before = {path: rag.file_hash(path) for path in paths}
        self.build()
        rag.search(self.root, "pressing", encoder=self.encoder)
        self.assertEqual(before, {path: rag.file_hash(path) for path in paths})

    def test_prepare_embedding_text_is_pure_and_keeps_titles(self):
        chunk = {'title': 'Rapport UEFA', 'section': 'Pressing', 'text': 'Texte original.'}
        original = dict(chunk)
        self.assertEqual(rag.prepare_embedding_text(chunk), 'Document: Rapport UEFA\nSection: Pressing\n\nTexte original.')
        self.assertEqual(chunk, original)
        self.build()
        self.assertTrue(any('Document: Fictional study' in text and 'Section: Vitinha' in text for text in self.encoder.inputs))

    def test_full_embedding_budget_including_prefix_titles_and_special_tokens(self):
        model = Mock(max_seq_length=1024)
        model.tokenizer = lambda text, truncation=False: {'input_ids': [0] * (len(text.split()) + 2)}
        encoder = rag.E5Encoder(model)
        self.assertTrue(encoder.fits(' '.join(['word'] * 509)))  # prefix + 509 + 2 = 512
        self.assertFalse(encoder.fits(' '.join(['word'] * 510)))
        with self.assertRaises(rag.RetrievalError):
            encoder.encode(['query: ' + ' '.join(['word'] * 510)])
        doc = {'metadata': metadata(title=' '.join(['title'] * 470)),
               'units': [('PRESS RESISTANCE\n\n' + ' '.join(f'word{i}' for i in range(150)), 1)]}
        chunks = rag.chunk_document(doc, fits=encoder.fits)
        self.assertTrue(all(encoder.fits(rag.prepare_embedding_text(chunk)) for chunk in chunks))
        expected = {f'word{i}' for i in range(150)} | {'PRESS', 'RESISTANCE'}
        self.assertEqual(expected, {word for chunk in chunks for word in chunk['text'].split()})

    def test_pdf_false_headings_remain_content_not_sections(self):
        for title in ('NEWCASTLE              NEWCASTLE', '22  2025/26 UEFA TECHNICAL REPORT', 'HEAD OF', '12 BAY'):
            self.assertFalse(rag.pdf_heading(title))
        text = 'SET PLAYS\n\nAn analysis paragraph.\n\nNEWCASTLE              NEWCASTLE\n\nStatistics retained.'
        chunks = rag.chunk_document({'metadata': metadata(format='pdf'), 'units': [(text, 4)]})
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]['section'], 'SET PLAYS')
        self.assertIn('NEWCASTLE NEWCASTLE', chunks[0]['text'])

    def test_pdf_short_same_section_merged_but_distinct_sections_kept(self):
        doc = {'metadata': metadata(format='pdf'), 'units': [
            ('SET PLAYS\n\n' + 'caption ' * 12, 4), ('SET PLAYS\n\n' + 'analysis ' * 130, 5),
            ('PRESS RESISTANCE\n\n' + 'other ' * 20, 6)]}
        chunks = rag.chunk_document(doc)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0]['pages'], [4, 5])
        self.assertEqual(chunks[1]['section'], 'PRESS RESISTANCE')
        self.assertEqual(chunks[1]['pages'], [6])

    def test_diagnostics_and_legacy_config_compatibility(self):
        config = self.build()
        index, chunks, _ = rag.load_index(self.root)
        stats = rag.chunk_diagnostics(chunks)['article']
        self.assertEqual(stats['count'], 2)
        self.assertEqual(stats['under_80_words'], 2)
        path = self.root / 'rag_store/config.json'
        config['schema_version'] = 1
        config.pop('embedding_text_version')
        path.write_text(json.dumps(config), encoding='utf-8')
        self.assertEqual(rag.load_index(self.root)[0].ntotal, index.ntotal)
        config['schema_version'] = 2
        config['embedding_text_version'] = 999
        path.write_text(json.dumps(config), encoding='utf-8')
        with self.assertRaises(rag.RetrievalError):
            rag.load_index(self.root)

    def test_pdf_frontmatter_excluded_but_chapter_opening_and_caption_kept(self):
        doc = {'metadata': metadata(format='pdf'), 'units': [
            ('TECHNICAL\nREPORT\n2025/26', 1),
            ('CONTENTS\n\nTHE FINAL      8', 3),
            ('THE FINAL\n\n8 2025/26 UEFA CHAMPIONS LEAGUE TECHNICAL REPORT', 8),
            ('A useful caption followed by analysis of the final.', 9)]}
        chunks = rag.chunk_document(doc)
        self.assertTrue(chunks)
        self.assertEqual(chunks[0]['section'], 'THE FINAL')
        self.assertEqual(chunks[0]['pages'], [8, 9])
        self.assertIn('useful caption', chunks[0]['text'])


if __name__ == "__main__":
    unittest.main()
