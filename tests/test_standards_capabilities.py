from core.standards import pdfa_conversion_capabilities


def test_pdfa_capabilities_do_not_confuse_validation_with_conversion(monkeypatch):
    monkeypatch.setattr("core.standards.pdfa_converter_status", lambda: "gswin64c.exe")
    result = pdfa_conversion_capabilities()
    assert result["converter_available"] is True
    assert result["conversion_profiles"] == ["1b", "2b", "3b"]
    assert "4" in result["validation_profiles"]
    assert "4" in result["not_yet_convertible"]
    assert "veraPDF validates" in result["note"]


def test_pdfa_capabilities_report_missing_converter(monkeypatch):
    monkeypatch.setattr("core.standards.pdfa_converter_status", lambda: None)
    result = pdfa_conversion_capabilities()
    assert result["converter_available"] is False
    assert result["conversion_profiles"] == ["1b", "2b", "3b"]
