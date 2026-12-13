import pymupdf as fitz
import pytest

from core.smart_tools import SmartPDF


def test_repair_refuses_encrypted_pdf_without_password(tmp_path):
    source = tmp_path / "locked.pdf"
    output = tmp_path / "repaired.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(source, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="reader")
    doc.close()
    with pytest.raises(ValueError, match="Unlock"):
        SmartPDF.repair(source, output)
    assert not output.exists()


def test_repair_never_overwrites_source(tmp_path):
    source = tmp_path / "source.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(source)
    doc.close()
    original = source.read_bytes()
    with pytest.raises(ValueError):
        SmartPDF.repair(source, source)
    assert source.read_bytes() == original


def test_failed_ghostscript_recovery_leaves_no_partial_output(tmp_path, monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace
    import core.smart_tools as smart_tools

    source = tmp_path / "damaged.pdf"
    output = tmp_path / "recovered.pdf"
    source.write_bytes(b"%PDF-1.7\ncorrupt body")
    real_open = fitz.open

    def reject_source(path=None, *args, **kwargs):
        if path is not None and Path(path) == source:
            raise RuntimeError("synthetic damaged input")
        return real_open(path, *args, **kwargs)

    def fail_converter(*args, **kwargs):
        return SimpleNamespace(returncode=1, stdout="", stderr="synthetic converter failure")

    monkeypatch.setattr(fitz, "open", reject_source)
    monkeypatch.setattr(smart_tools.shutil, "which",
                        lambda name: "gswin64c.exe" if name == "gswin64c" else None)
    monkeypatch.setattr(smart_tools.subprocess, "run", fail_converter)
    with pytest.raises(RuntimeError, match="Both PDF repair attempts failed"):
        SmartPDF.repair(source, output)
    assert source.read_bytes() == b"%PDF-1.7\ncorrupt body"
    assert not output.exists()


def test_repair_recovers_pdf_with_damaged_startxref_when_mupdf_can_rebuild(tmp_path):
    source = tmp_path / "xref-damaged.pdf"
    output = tmp_path / "recovered.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Recoverable page")
    doc.save(source)
    doc.close()
    data = source.read_bytes()
    marker = data.rfind(b"startxref")
    assert marker >= 0
    line_start = data.find(b"\n", marker) + 1
    line_end = data.find(b"\n", line_start)
    assert line_end > line_start
    source.write_bytes(data[:line_start] + b"0" + data[line_end:])
    SmartPDF.repair(source, output)
    with fitz.open(output) as recovered:
        assert len(recovered) == 1
        assert "Recoverable page" in recovered[0].get_text()
