import json

import fitz

from core.repair_corpus import run_repair_corpus


def test_repair_corpus_reports_hashes_without_storing_document_text(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    source = corpus / "sample.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Sensitive document text")
    doc.save(source)
    doc.close()
    original = source.read_bytes()
    report_path = tmp_path / "report.json"

    report = run_repair_corpus(corpus, report_path)

    assert report["summary"]["files_tested"] == 1
    assert report["summary"]["verified_same_text"] == 1
    assert source.read_bytes() == original
    stored = report_path.read_text(encoding="utf-8")
    assert "Sensitive document text" not in stored
    assert report["results"][0]["source_sha256"]
    assert report["results"][0]["content_fingerprint_match"] is True


def test_repair_corpus_rejects_empty_directory(tmp_path):
    import pytest
    with pytest.raises(ValueError, match="No PDF files"):
        run_repair_corpus(tmp_path)
