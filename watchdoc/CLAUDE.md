# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Purpose

Stateless FastAPI service that generates DOCX documents for applicants, uploads them to Yandex Disk, and sends an email notification with a shared folder link.

## Endpoints (`src/main.py`)

| Method | Path                | Description                                                        |
|--------|---------------------|--------------------------------------------------------------------|
| POST   | `/applicants/`      | Generate all applicant documents, upload to Yandex Disk, send email (background task) |
| GET    | `/generate_docs/`   | Generate only the "Анкета абитуриента" form for a list of applicants, return as ZIP |

Both endpoints accept an `Applicant` (or list) Pydantic model defined in `src/proto.py`.

## Document Generation

Templates are DOCX files in `templates/` rendered with `docxtpl` (Jinja2 for Word). Template-to-output name mapping is defined in `src/main.py`.

Two custom Jinja2 filters are registered:
- `date_to_russian_format` — converts a date to `DD.MM.YYYY`
- `month_to_russian_title` — converts month number to Russian month name (genitive)

The `Applicant` model contains `photo` as a Base64-encoded string. During rendering this is decoded and embedded inline in the document.

## Yandex Disk Integration (`src/disk.py`)

Folder structure on disk:
```
watchdoc/Абитуриенты/Кампусы/{campus_name}/{applicant_surname} {applicant_name} {email}/
```

Key operations: create folder if missing (`obtain_folder`), upload DOCX files, make the folder publicly shareable and return the link.

## Email (`src/email_service.py`)

SMTP with TLS. Sends an HTML email to the applicant's corporate email after upload. The email contains the Yandex Disk shared link and instructions.

## Adding a New Document

1. Add a DOCX template to `templates/`
2. Add the template filename → output filename mapping in `main.py`
3. Extend the Jinja2 context dict in the generation function with any new fields from `Applicant`

## Configuration (`src/config.py`)

Key env vars: `YADISK_TOKEN`, SMTP settings (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USER`, `EMAIL_PASSWORD`, `EMAIL_USE_TLS`), `WATCHDOC_PORT`, `DEBUG`.

## Existing document downloads

`POST /applicant-documents/` lists existing DOCX metadata; `POST
/applicant-documents/download/` returns an individual DOCX when `document_id`
is provided, or a ZIP otherwise. Both require `X-Watchdoc-Download-Token` matching
`WATCHDOC_DOWNLOAD_TOKEN` configured identically on backend and watchdoc. An empty
secret disables these endpoints. Keep watchdoc on a private service network.
Do not put the secret or YADISK_TOKEN in frontend configuration.

The backend authorizes applicant and campus access before contacting watchdoc.
These endpoints accept a corporate email and opaque document identifier only,
never a Disk path or URL. Legacy folders are identified by an exact email suffix
in the five known campus roots. Current full name is not used. Missing or multiple
matches fail closed; manually changed emails, moved folders outside the known
roots, or duplicated sets require administrator investigation. The backend also
rejects a contact email that differs from the applicant account email.

Only immediate DOCX children are downloadable (32 files, 64 MiB total); no nested
folders, photos or unrelated file types are included. Directory listing is capped
at 10,000 children per directory. Errors are returned before any file response.
Downloads never generate, overwrite, publish, or email documents. Backend PDF
preview uses the existing LibreOffice conversion in a private temporary directory,
removed after opening the response. No preview is placed in public media storage.

Run the isolated tests with the watchdoc locked dependencies:
`PYTHONPATH=src python -m unittest discover -s tests -v`.

Document responses are buffered before delivery, and PDF conversion can take up
some of the request budget. Production Gunicorn timeout is 360 seconds; nginx
uses 340 seconds only for applicant document routes, and the per-file client
waits 330 seconds (listing 130 seconds). Keep these settings aligned when
changing the two 120-second upstream waits or the 60-second PDF converter.
