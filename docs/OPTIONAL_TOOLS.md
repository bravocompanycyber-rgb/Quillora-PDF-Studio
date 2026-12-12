# Optional external tools and services

Quillora's core PDF operations work locally after Python dependencies are installed. The following tools are optional and are needed only for the features listed.

| Tool or service | Needed for | Installation / setup |
|---|---|---|
| Tesseract OCR | OCR and searchable PDFs | Install the Windows build and language data. Restart Quillora after installation. |
| LibreOffice | Word/Excel/PowerPoint/OpenDocument to PDF, PDF/UA candidate export from Writer documents | Install LibreOffice for Windows. Ensure soffice.exe is on PATH. |
| Ghostscript | PDF/A-1b, PDF/A-2b and PDF/A-3b conversion | Install the Windows 64-bit build and ensure gswin64c.exe is on PATH. |
| ICC output profile | PDF/A conversion output intent | Select a valid ICC/ICM profile appropriate for the document and output workflow. Do not assume an arbitrary profile is suitable. |
| veraPDF CLI | PDF/A and PDF/UA conformance validation | Install veraPDF CLI and ensure verapdf or its Windows launcher is on PATH. |
| HTTPS WebDAV server and account | Remote document sharing and reviewer comment sidecars | Use a WebDAV service such as a self-hosted Nextcloud/ownCloud or another trusted provider. Create a dedicated account or app password. |
| PKCS#12 certificate (.p12/.pfx) | Certificate-backed PDF signing | Obtain a certificate from an issuer appropriate to your intended use. Keep its password private and maintain the issuer's trust chain. |

## WebDAV setup

1. Confirm that the provider supports WebDAV over HTTPS, PROPFIND, GET, PUT, OPTIONS, ETags and standard HTTP conditional headers.
2. Create the remote folder before connecting (the default is /Quillora).
3. In Quillora, open **Document Security → Configure shared workspace**.
4. Enter the HTTPS WebDAV base URL, username, app password and remote folder. Do not paste credentials into the URL.
5. Quillora stores the password through the operating-system credential manager. The JSON settings file contains the URL and username only.
6. Use **Share document** to upload, **Download shared document** to retrieve, and **Add reviewer comment** to write a review sidecar.

Uploads use ETags to avoid silently overwriting a changed remote document. If the server does not provide ETags, Quillora refuses an unsafe replacement. WebDAV sharing is file-based collaboration; it does not provide live simultaneous editing, identity management or merge conflict resolution. Keep a separate backup of important shared documents.

## PDF/UA authoring guidance

The tagged-PDF/UA export action works from Word/Writer documents. Before exporting:

- Use built-in heading styles in a logical hierarchy.
- Set the document language.
- Add meaningful alternative text to informative images; mark decorative images appropriately.
- Use real table header rows and avoid layout-only tables.
- Use descriptive hyperlink text.
- Check reading order and form labels.
- Run veraPDF on the exported PDF and complete a human accessibility review.

The export requests tagged PDF and PDF/UA options from LibreOffice; it cannot infer missing meaning or guarantee compliance.

## Licensing reminder

Review THIRD_PARTY_NOTICES.md before redistribution. PyMuPDF and Qt licensing choices must be resolved before proprietary or commercial distribution. Optional native tools have their own licences and redistribution terms; Quillora does not bundle them.
