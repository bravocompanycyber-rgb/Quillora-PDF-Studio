# Extended archival and accessibility engine

Quillora can optionally use **pdftopdfa 0.10.3**, an MPL-2.0-or-later open-source engine, for:

- PDF/A-2a and PDF/A-3a (tagged archival profiles)
- PDF/A-2u and PDF/A-3u (Unicode archival profiles)
- PDF/UA-1 dual conformance when paired with PDF/A-2a or PDF/A-3a

The engine creates or repairs semantic structure using document provenance and layout evidence, then submits the candidate to veraPDF. A passing machine report does not prove that reading order, alternative text, labels, or semantics are meaningful. The result can still require author review. Quillora uses fail-closed output handling and does not retain a rejected candidate as a conforming result.

## Install on a source checkout

The optional package requires Python 3.12 or newer and has a larger dependency footprint than the base editor. It is not silently installed into Python 3.11 environments.

From PowerShell in the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install_extended_standards.ps1
```

Restart Quillora after installation. The Security workspace only offers profiles detected in the current runtime.

## PDF/A-4 status

PDF/A-4, PDF/A-4e and PDF/A-4f are not offered as conversion targets. veraPDF can validate those profiles, but a validator is not a converter. Kura advertises PDF/A-4 and PDF/UA-2 generation, but its repository is AGPL-3.0. It is not bundled into this application without a separate licensing decision and a review of distribution obligations. No paid SDK or trial converter is included.

## Privacy and network behavior

The conversion itself runs locally. The pdftopdfa engine may invoke the locally bundled veraPDF validator. Installing the optional engine downloads its software dependencies from package repositories; document content is not uploaded by Quillora. Digital timestamping is a separate, explicit operation and contacts the TSA URL entered by the user.

## Limits

- PDF/UA-1 only; PDF/UA-2 is not implemented.
- The engine's semantic inference must be reviewed by a document author.
- Encrypted and digitally signed inputs may be copied unchanged or rejected rather than converted, to avoid silently losing protections or signatures.
- The output is only called conformant when the engine reports the requested target was produced and validated.
