from core.standards import pdfa_conversion_capabilities


def test_pdfa_capabilities_prefer_fynepdf(monkeypatch):
    monkeypatch.setattr("core.bundled_tools.bundled_fynepdf_cli", lambda: "fynepdf-pdfa.exe")
    monkeypatch.setattr("core.standards.bundled_executable", lambda *parts: None)
    monkeypatch.setattr("core.standards.shutil.which", lambda name: None)
    result = pdfa_conversion_capabilities()
    assert result["converter"] == "FynePDF (MIT)"
    assert result["conversion_profiles"] == ["1b", "2b", "3b"]
    assert "4" in result["not_yet_convertible"]


def test_pdfa_capabilities_fall_back_to_ghostscript(monkeypatch):
    monkeypatch.setattr("core.bundled_tools.bundled_fynepdf_cli", lambda: None)
    monkeypatch.setattr("core.standards.bundled_executable", lambda *parts: "gswin64c.exe")
    monkeypatch.setattr("core.standards.shutil.which", lambda name: None)
    result = pdfa_conversion_capabilities()
    assert result["converter"] == "Ghostscript"
    assert result["conversion_profiles"] == ["1b", "2b", "3b"]


def test_pdfa_capabilities_report_missing_converter(monkeypatch):
    monkeypatch.setattr("core.bundled_tools.bundled_fynepdf_cli", lambda: None)
    monkeypatch.setattr("core.standards.bundled_executable", lambda *parts: None)
    monkeypatch.setattr("core.standards.shutil.which", lambda name: None)
    result = pdfa_conversion_capabilities()
    assert result["converter_available"] is False
    assert result["conversion_profiles"] == []
