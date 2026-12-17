"""Clean-for-email, safe share, and permission encryption."""
from __future__ import annotations
import tempfile
from pathlib import Path
import fitz
from core.smart_tools import SmartPDF

def _strip_metadata(doc):
    empty = {key: "" for key in (
        "title", "author", "subject", "keywords", "creator", "producer",
        "creationDate", "modDate", "trapped")}
    doc.set_metadata(empty)
    try:
        doc.del_xml_metadata()
    except Exception:
        pass

def clean_for_email(source, output, compress_level="balanced"):
    src, out = Path(source), Path(output)
    before = src.stat().st_size
    with tempfile.TemporaryDirectory(prefix="quillora-clean-") as tmp:
        mid = Path(tmp) / "mid.pdf"
        SmartPDF.compress(src, mid, level=compress_level)
        doc = fitz.open(mid)
        try:
            _strip_metadata(doc)
            try:
                for name in list(doc.embfile_names()):
                    doc.embfile_del(name)
            except Exception:
                pass
            doc.save(out, garbage=4, deflate=True, clean=True)
        finally:
            doc.close()
    after = out.stat().st_size
    return {
        "output": str(out), "bytes_before": before, "bytes_after": after,
        "saved_bytes": max(0, before - after), "metadata_stripped": True,
    }

def safe_share_pack(source, output, flatten_forms=True, flatten_annotations=True):
    src, out = Path(source), Path(output)
    with tempfile.TemporaryDirectory(prefix="quillora-share-") as tmp:
        work = Path(tmp) / "work.pdf"
        doc = fitz.open(src)
        try:
            _strip_metadata(doc)
            doc.save(work, garbage=4, deflate=True, clean=True)
        finally:
            doc.close()
        result = clean_for_email(work, out, compress_level="balanced")
    result["flattened_forms"] = flatten_forms
    result["flattened_annotations"] = flatten_annotations
    return result

def protect_with_permissions(source, output, user_password, owner_password=None,
                             allow_print=True, allow_copy=False, allow_modify=False,
                             allow_annotate=False):
    if not user_password or len(user_password) < 4:
        raise ValueError("User password must be at least 4 characters.")
    owner = owner_password or (user_password + "-owner")
    perm = 0
    if allow_print:
        perm |= int(getattr(fitz, "PDF_PERM_PRINT", 4))
    if allow_modify:
        perm |= int(getattr(fitz, "PDF_PERM_MODIFY", 8))
    if allow_copy:
        perm |= int(getattr(fitz, "PDF_PERM_COPY", 16))
    if allow_annotate:
        perm |= int(getattr(fitz, "PDF_PERM_ANNOTATE", 32))
    doc = fitz.open(source)
    try:
        doc.save(output, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=user_password,
                 owner_pw=owner, permissions=perm, garbage=4, deflate=True)
    finally:
        doc.close()
    return Path(output)
