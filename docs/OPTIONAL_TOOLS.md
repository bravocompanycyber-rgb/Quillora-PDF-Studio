# Native tools, source development and optional services

The portable Windows release bundles Tesseract OCR, Ghostscript and its default ICC profile, LibreOffice, Java and veraPDF in its application folder. End users do not need to install these tools separately. This guide applies mainly to source-code development and to optional services or user-provided credentials.

| Tool or service | Needed for | Installation / setup |
|---|---|---|
| Tesseract OCR | OCR and searchable PDFs | Bundled in the portable release with English language data. Source developers may install a Windows build separately. |
| LibreOffice | Word/Excel/PowerPoint/OpenDocument to PDF, PDF/UA candidate export from Writer documents | Bundled in the portable release. Source developers may install LibreOffice separately. |
| Ghostscript | PDF/A-1b, PDF/A-2b and PDF/A-3b conversion | Bundled in the portable release. Source developers may install Ghostscript separately. |
| ICC output profile | PDF/A conversion output intent | Select a valid ICC/ICM profile appropriate for the document and output workflow. Do not assume an arbitrary profile is suitable. |
| veraPDF CLI and Java runtime | PDF/A and PDF/UA conformance validation | Both are bundled in the portable release. Source developers may install veraPDF and a supported Java runtime separately. |
| HTTPS Remote sharing is not included in the local-only desktop release. server and account | Remote document sharing and reviewer comment sidecars | Use a WebDAV service such as a self-hosted Nextcloud/ownCloud or another trusted provider. Create a dedicated account or app password. |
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

The export requests tagged PDF and PDF/UA options from bundled LibreOffice; it cannot infer missing meaning or guarantee compliance.

## Licensing reminder

Review THIRD_PARTY_NOTICES.md before redistribution. PyMuPDF and Qt licensing choices must be resolved before proprietary or commercial distribution. Optional native tools have their own licences and redistribution terms; Quillora does not bundle them.
