from datetime import datetime, timedelta, timezone

import pymupdf as fitz
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID

from core.signatures import sign_pdf, verify_signatures


def make_certificate_files(tmp_path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Quillora Test Signer")])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    pfx = pkcs12.serialize_key_and_certificates(
        b"Quillora Test", key, cert, None,
        serialization.BestAvailableEncryption(b"test-password"),
    )
    pfx_path = tmp_path / "test-certificate.pfx"
    cert_path = tmp_path / "test-certificate.pem"
    pfx_path.write_bytes(pfx)
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return pfx_path, cert_path


def test_certificate_sign_and_verify_pdf(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Certificate signed document")
    doc.save(source)
    doc.close()
    pfx, cert = make_certificate_files(tmp_path)

    result = sign_pdf(source, output, pfx, "test-password")
    assert output.exists()
    assert result["signature"]["intact"] is True

    report = verify_signatures(output, [cert])
    assert report["signature_count"] == 1
    assert report["signatures"][0]["intact"] is True


def test_signature_verification_reports_unsigned_pdf(tmp_path):
    source = tmp_path / "unsigned.pdf"
    doc = fitz.open()
    doc.new_page()
    doc.save(source)
    doc.close()
    report = verify_signatures(source)
    assert report["signature_count"] == 0



def test_signing_rejects_non_https_timestamp_authority(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    pfx, _ = make_certificate_files(tmp_path)
    doc = fitz.open()
    doc.new_page()
    doc.save(source)
    doc.close()
    import pytest
    with pytest.raises(ValueError, match="HTTPS URL"):
        sign_pdf(
            source, output, pfx, "test-password",
            timestamp_url="http://tsa.example.test",
        )
    assert not output.exists()


def test_signing_rejects_timestamp_url_with_embedded_credentials(tmp_path):
    source, output = tmp_path / "source.pdf", tmp_path / "signed.pdf"
    pfx, _ = make_certificate_files(tmp_path)
    doc = fitz.open()
    doc.new_page()
    doc.save(source)
    doc.close()
    import pytest
    with pytest.raises(ValueError, match="without embedded credentials"):
        sign_pdf(
            source, output, pfx, "test-password",
            timestamp_url="https://user:secret@tsa.example.test",
        )
    assert not output.exists()
