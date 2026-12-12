# Quillora PDF Studio — Help & FAQ

## Getting started

**How do I install Quillora on another Windows computer?**
Install 64-bit Python 3.11 or 3.12 and the Python Launcher. Copy or clone the repository, then double-click `setup.bat` once. It creates an isolated `.venv`, installs runtime packages and verifies required imports. Developer tests are run separately by CI. After setup, double-click `start.bat`.

**Does Quillora require an internet connection?**
The application processes documents locally. Internet is needed for first-time dependency installation and for optional online resources. Once dependencies are installed, core PDF operations run offline.

**Where are my settings, history and logs stored?**
Application data is stored in the local `data` and `logs` folders. Do not delete these folders while the application is running.

## PDF files

**Can Quillora merge, split, rotate, reorder and compress PDFs?**
Yes. These are local PDF-engine operations. Compression is structural optimization; it cannot guarantee a smaller file if the original is already optimized or contains compressed images.

**Can I delete pages without changing the original?**
Save the result to a different output file. Quillora's engine rejects source/output path equality and refuses to create a zero-page PDF.

**Why does a PDF fail to open?**
It may be damaged, encrypted, incomplete, or not actually a PDF. Try opening it in another trusted reader and check the application log.

**Does password protection encrypt the document?**
The PDF security operation uses AES-256 encryption. Keep the password somewhere safe; losing it may make the protected document inaccessible.

## OCR

**Why is OCR unavailable after installing Quillora?**
Tesseract is a separate native application, not a Python package. Install Tesseract for Windows and its language data, then restart Quillora. The Python package `pytesseract` is only a connector to that executable.

**Can I OCR documents in languages other than English?**
Yes, if the matching Tesseract language data is installed. The OCR language list is determined by the installed language packs.

**Does OCR preserve the exact appearance of the original?**
Searchable OCR output may differ from the source. Keep the original scan and compare the OCR result before relying on it.

## Troubleshooting

**The application does not start.**
Run `setup.bat` again. If it still fails, open `logs\quillora.log` and include the final traceback when reporting the issue.

**A library installation fails.**
Confirm Python is 64-bit 3.11 or 3.12, then check internet access and run `setup.bat` again. Avoid installing packages into the system Python; Quillora uses its own virtual environment.

**Where do I report a bug?**
Open an issue in the Quillora PDF Studio GitHub repository. Include Windows version, Python version, steps to reproduce and relevant log output. Never attach confidential documents or passwords.

## Feature boundaries

Quillora processes PDFs locally by default. Optional WebDAV sharing supports remote upload/download and review-comment sidecars with ETag conflict checks; it is not real-time simultaneous editing. Configure an HTTPS WebDAV server and account in Document Security. Credentials are stored through the operating-system keyring. Office files can be converted to PDF with LibreOffice; PDF-to-DOCX reconstructs text and images and cannot guarantee exact layout. PDF/UA semantic tagging, reading order and legal signature acceptance still require specialist tools, issuer trust and human review.


## Advanced tools

**Can I add watermarks and page numbers?**
Yes. The PDF Tools section can add a text watermark or page numbering to a new output copy.

**Can I permanently redact information?**
The current phrase-redaction tool searches selectable/searchable PDF text and applies PDF redaction annotations before saving the output. It is not an automatic redaction solution for image-only scans, handwriting, or text that OCR failed to recognize. Always inspect the output, try searching for the removed phrase, and keep the original in a secure location.

**Can I edit metadata and bookmarks?**
The engine supports reading/writing standard document metadata and setting a table of contents. The UI currently exposes metadata inspection; richer editing controls are planned.


**Can Quillora compare two PDFs visually?**
Yes. Visual comparison renders corresponding pages and saves PNG difference overlays. Font rendering and antialiasing can create small differences, so review the images rather than treating every pixel change as a content change.

**Can I reduce the size of images inside a PDF?**
Yes. Image compression is a separate lossy operation. It can reduce image resolution and JPEG quality; the original is preserved. Review the output for legibility before sharing. Images with transparency masks may be skipped.

**Can I fill an existing PDF form?**
The Fill PDF Form tool lists interactive AcroForm fields and lets you update a selected field in a separate output copy. It does not execute embedded PDF JavaScript or support every proprietary form type.


**Can Quillora compare two PDFs visually?**
Yes. Visual comparison renders corresponding pages and saves PNG difference overlays. Font rendering and antialiasing can create small differences, so review the images.

**Can I reduce the size of images inside a PDF?**
Yes. Image compression is a separate lossy operation that can reduce image resolution and JPEG quality. The original is preserved; review the output for legibility. Images with transparency masks may be skipped.

**Can I fill an existing PDF form?**
The Fill PDF Form tool lists interactive AcroForm fields and lets you update a selected field in a separate output copy. It does not execute embedded PDF JavaScript or support every proprietary form type.

**What does System Self-check do?**
It checks the Python runtime, required libraries, app folders, database and project files. It also detects optional Tesseract OCR. Its repair action recreates app-owned folders and verifies the SQLite schema without deleting documents, settings or output files.


**Can Quillora convert a file to PDF/A or PDF/UA?**
Quillora can validate a selected PDF/A or PDF/UA profile when the separate veraPDF command-line tool is installed and available on PATH. It does not currently convert or remediate a PDF to meet those standards. PDF/UA also requires human accessibility review beyond automated checks.


## Signing, advanced forms and standards

**How do I sign a PDF with a digital certificate?**
Use Document Security → Certificate digital signature and select a PKCS#12 certificate file (.p12/.pfx). The certificate password is requested for the signing operation and is not saved by Quillora. A self-signed certificate can produce a cryptographically verifiable signature but is not automatically trusted by recipients. Ask the relevant certificate issuer or organisation which trust chain they require.

**What does signature verification mean?**
Quillora reports signature integrity/cryptographic validity separately from certificate trust. To establish trust, provide the relevant trusted CA certificate(s). An intact signature does not by itself establish the signer's identity or legal acceptance in every jurisdiction.

**How do I create a multi-field form with rules?**
Use the Advanced form builder and select a JSON template. A sample is in `examples/advanced_form_template.json`; sample values are in `examples/form_values.json`. Field rectangles use PDF points and page numbers start at 1. The rules engine supports required values, regular-expression format checks, length limits, numeric ranges, allowed choices and safe decimal calculations. Rules are embedded in the output PDF as JSON.

**Does Quillora run PDF JavaScript?**
No. Arbitrary embedded PDF JavaScript is intentionally not executed. This avoids running untrusted document code. Form behaviour is implemented with a limited, data-only rules and calculations format.

**Can I edit text and images while preserving the original layout?**
Text replacement approximates the original text size, colour and basic style, but exact font embedding, kerning, complex scripts and line wrapping are not guaranteed. Image replacement retains the PDF image resource's placement geometry; if that resource is shared, all uses of it change together. Inspect every page before distributing the edited PDF.

**How do I create PDF/A?**
Install Ghostscript separately, select a suitable RGB ICC profile, then use Document Security → Convert to PDF/A. The current converter targets PDF/A-1b, PDF/A-2b or PDF/A-3b only. Install veraPDF separately and run Validate PDF/A or PDF/UA on the output. Conversion alone is not proof of conformance.

**Does PDF/UA preflight automatically make a PDF accessible?**
No. It reports common issues and suggested actions. Semantic tags, logical reading order, table header relationships, form labels and meaningful alternative descriptions require remediation in an accessibility-aware authoring workflow and human review. A clean preflight is not a PDF/UA compliance certificate.


## Office conversion and shared workspaces

**How do I convert Word, Excel or PowerPoint files to PDF?**
Install LibreOffice and ensure `soffice.exe` is on PATH. Use the Office to PDF action in PDF Tools. Supported formats include DOCX, DOC, ODT, RTF, PPTX, PPT, XLSX, XLS and ODS.

**Can I edit a PDF in Word?**
Use PDF to editable DOCX. Quillora reconstructs text and embedded images in an editable Word file. Review columns, tables, typography and page breaks; this is not a pixel-identical conversion.

**How do I share documents with colleagues?**
Configure an HTTPS WebDAV endpoint in Document Security. The server must support standard WebDAV methods and ETags. Uploads use conditional requests to detect concurrent changes. This is file sharing and review-comment exchange, not live co-authoring.
