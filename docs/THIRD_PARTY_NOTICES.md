# Third-party software and licensing notes

Quillora PDF Studio uses third-party libraries and native components. This file is a starting inventory, not a substitute for reviewing the complete dependency tree and each package's licence before distributing a release.

## Important distribution review

### PyMuPDF / MuPDF

PyMuPDF is offered under the GNU Affero General Public License version 3 (AGPLv3) or a separate commercial licence from Artifex. If Quillora is distributed as a proprietary product, the AGPL obligations may be incompatible with that distribution model; obtain the appropriate commercial licence or replace the dependency with a suitably licensed alternative before shipping proprietary binaries.

Official licensing information:
- https://pymupdf.io/licensing
- https://pymupdf.readthedocs.io/en/latest/about.html

### PySide6 / Qt for Python

The community PySide6 distribution is available under LGPLv3/GPLv3 terms, with commercial licensing also available. A packaged Windows application must meet the applicable Qt licence obligations, including notices and any applicable relinking/replacement requirements. Review the official deployment and licensing guidance before release.

Official information:
- https://doc.qt.io/qtforpython-6/commercial/index.html
- https://doc.qt.io/qtforpython-6/deployment/index.html

### Tesseract OCR

Tesseract is licensed under Apache License 2.0. Preserve required copyright and licence notices when redistributing it. Tesseract is an optional native executable and language-data installation; it is not installed by pip.

Official information:
- https://github.com/tesseract-ocr/tesseract/blob/main/LICENSE
- https://tesseract-ocr.github.io/tessdoc/Installation.html

## Other Python packages

The runtime and development dependency manifests are:
- requirements.txt
- requirements-dev.txt

Before making a release, generate a complete dependency inventory for the exact environment used to build the application, verify each direct and transitive dependency licence, include applicable notices, and record the exact package versions. Do not assume that a public GitHub repository alone grants redistribution rights for bundled dependencies.

### Additional direct dependencies

- python-docx: MIT licence.
- requests: Apache License 2.0.
- keyring: MIT licence.
- LibreOffice is an optional separately installed native application. Review its current distribution and licence notices if you choose to bundle it; Quillora does not bundle LibreOffice.

Preserve the notices for the exact versions included in a packaged build. Verify transitive dependency licences as part of the release inventory.

## Release gate

Do not publish a proprietary commercial binary until the PyMuPDF and Qt licensing choices have been resolved and documented. This is a software compliance checkpoint, not legal advice.
