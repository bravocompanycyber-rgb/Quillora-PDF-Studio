"""Certificate-backed PDF signing and signature inspection using pyHanko.

Cryptographic integrity and certificate trust are reported separately. A valid
signature made with an untrusted/self-signed certificate is not called trusted.
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

from core.safe_io import atomic_output_path, validate_destination, validate_input_file


def sign_pdf(
    source, output, pfx_file, password, field_name="QuilloraSignature",
    *, reason=None, location=None, contact_info=None, timestamp_url=None,
):
    """Sign a PDF incrementally using a PKCS#12 (.p12/.pfx) certificate."""
    source = validate_input_file(source, suffixes=(".pdf",))
    pfx = validate_input_file(pfx_file, suffixes=(".p12", ".pfx"))
    destination = validate_destination(source, output)
    if not str(field_name).strip() or len(field_name) > 120:
        raise ValueError("Enter a signature field name of 1–120 characters.")
    if not password:
        raise ValueError("The certificate password is required.")
    for label, value, limit in (
        ("reason", reason, 500), ("location", location, 200),
        ("contact information", contact_info, 300),
    ):
        if value is not None and len(str(value)) > limit:
            raise ValueError(f"Signature {label} must not exceed {limit} characters.")
    if timestamp_url:
        parsed = urlsplit(str(timestamp_url).strip())
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Timestamp authority URL must be an HTTPS URL without embedded credentials.")
    try:
        from pyhanko.sign import signers, timestamps
        from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    except ImportError as exc:
        raise RuntimeError("Digital signing requires pyHanko. Run setup.bat to install the current dependencies.") from exc

    signer = signers.SimpleSigner.load_pkcs12(
        str(pfx), passphrase=str(password).encode("utf-8")
    )
    if signer is None:
        raise ValueError("The certificate could not be loaded. Check the PFX/P12 file and password.")
    with source.open("rb") as stream:
        writer = IncrementalPdfFileWriter(stream)
        metadata = signers.PdfSignatureMetadata(
            field_name=field_name.strip(), md_algorithm="sha256",
            reason=str(reason).strip() if reason else None,
            location=str(location).strip() if location else None,
            contact_info=str(contact_info).strip() if contact_info else None,
        )
        # Timestamping is opt-in because it contacts the named external TSA.
        timestamper = timestamps.HTTPTimeStamper(str(timestamp_url).strip()) if timestamp_url else None
        signed = signers.sign_pdf(
            writer, metadata, signer=signer, timestamper=timestamper,
        )
        with atomic_output_path(destination) as temporary:
            temporary.write_bytes(signed.getvalue())
    # Re-open and verify the new signature before returning success.
    report = verify_signatures(destination)
    if not report["signatures"] or not report["signatures"][0]["intact"]:
        destination.unlink(missing_ok=True)
        raise RuntimeError("The output signature did not pass its integrity check.")
    return {
        "path": destination, "signature": report["signatures"][0],
        "timestamp_requested": bool(timestamp_url),
        "timestamp_authority": urlsplit(str(timestamp_url)).hostname if timestamp_url else None,
        "metadata": {
            "reason": reason, "location": location,
            "contact_info": contact_info,
        },
        "note": (
            "An RFC 3161 timestamp was requested from the named TSA; independently "
            "review timestamp and certificate trust in the signature validation report."
            if timestamp_url else
            "No trusted timestamp was requested. The signing time shown by a viewer "
            "is not, by itself, independent proof of time."
        ),
    }


def verify_signatures(source, trust_certificates=None):
    """Inspect embedded signatures; trust is assessed only against supplied CA roots."""
    source = validate_input_file(source, suffixes=(".pdf",))
    try:
        from pyhanko.pdf_utils.reader import PdfFileReader
        from pyhanko.sign.validation import validate_pdf_signature
        from pyhanko_certvalidator import ValidationContext
        from pyhanko.sign import load_certs_from_pemder
    except ImportError as exc:
        raise RuntimeError("Signature verification requires pyHanko. Run setup.bat.") from exc

    roots = []
    if trust_certificates:
        for cert in trust_certificates:
            cert_path = validate_input_file(cert, suffixes=(".pem", ".der", ".crt", ".cer"))
            roots.extend(load_certs_from_pemder([str(cert_path)]))
    context = ValidationContext(trust_roots=roots, allow_fetching=False)
    results = []
    with source.open("rb") as stream:
        reader = PdfFileReader(stream)
        for index, embedded in enumerate(reader.embedded_signatures, start=1):
            status = validate_pdf_signature(
                embedded, signer_validation_context=context,
                ts_validation_context=context,
            )
            timestamp = getattr(status, "timestamp_validity", None)
            results.append({
                "index": index,
                "field_name": str(getattr(embedded, "field_name", "") or f"Signature {index}"),
                "intact": bool(getattr(status, "intact", False)),
                "cryptographically_valid": bool(getattr(status, "valid", False)),
                "trusted": bool(getattr(status, "trusted", False)),
                "timestamp_present": timestamp is not None,
                "timestamp_intact": (
                    bool(getattr(timestamp, "intact", False)) if timestamp is not None else None
                ),
                "timestamp_valid": (
                    bool(getattr(timestamp, "valid", False)) if timestamp is not None else None
                ),
                "timestamp_trusted": (
                    bool(getattr(timestamp, "trusted", False)) if timestamp is not None else None
                ),
                "timestamp_summary": (
                    str(getattr(timestamp, "summary", "")) if timestamp is not None else ""
                ),
                "summary": str(getattr(status, "summary", "")),
                "bottom_line": bool(getattr(status, "bottom_line", False)),
            })
    return {
        "file": source.name,
        "signature_count": len(results),
        "signatures": results,
        "note": (
            "Trusted means the certificate chain validated against the CA certificates you supplied. "
            "No supplied trust roots means trust cannot be established. This report is not legal advice."
        ),
    }
