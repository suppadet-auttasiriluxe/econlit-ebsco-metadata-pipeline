# EconLit EBSCOhost Metadata Extraction Pipeline

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![Selenium](https://img.shields.io/badge/Automation-Selenium-green)
![License](https://img.shields.io/badge/License-MIT-brightgreen)
![Purpose](https://img.shields.io/badge/Purpose-Research%20Replicability-purple)

An automated Python pipeline using **Selenium**, **IMAP**, and **regular expressions** to systematically export, retrieve, and consolidate bibliographic metadata (`.ris`) from EBSCOhost's **EconLit with Full Text** database (1886–present).

---

## Overview & Research Context

This tool was developed during a **Research Assistantship at the University of Turin** under the supervision of **Prof. Aldo Geuna** and **Daniel Souza**. It is shared strictly **for academic research purposes and research replicability** to document how the complete EconLit bibliographic corpus can be systematically archived across publication periods without exceeding database export caps.

### Authorized Use Notice

- This repository contains **only replication code**—no proprietary bibliographic data, credentials, institutional proxy URLs, or browser binaries are included.
- Users must hold **valid institutional authorization** to access EBSCOhost EconLit, supply their own institutional login URL and credentials at runtime (or via environment variables), and comply with their library's and EBSCO's terms of use.

---

## Why This Pipeline Exists & How It Works

EBSCOhost restricts bulk email exports to **25,000 records per query**. While early publication years fall below this ceiling, post-1987 literature routinely exceeds 25,000 records per year and requires adaptive query subdivision.

[`src/econlit_extractor.py`](src/econlit_extractor.py) provides an interactive 5-step CLI workflow:

| Menu Option | Function | Scope & Mechanism |
|---|---|---|
| **1** | `function_1()` | **Access Verification**: Launches Chrome via Selenium, signs in through the user's institutional proxy URL, dismisses cookie banners, and verifies access to EBSCOhost EconLit. |
| **2** | `function_2()` | **Historical Export (1886–1987)**: Exports multi-year slices (`1886–1942`, `1943–1957`, `1958–1966`) followed by single-year exports (`1967–1987`), emailing RIS download links with retry handling. |
| **3** | `function_3()` | **Adaptive High-Volume Export (1988+)**: Queries each year **quarter by quarter**; whenever a quarter exceeds 25,000 hits, automatically switches to **monthly** queries; whenever a month still exceeds 25,000 hits, splits by **Publication Type** (`PT Journal Article` vs. `PT * NOT PT Journal Article`). Each query tags its sender slice (`support_<slice>@ebsco.com`) for reliable downstream matching. |
| **4** | `function_4()` | **IMAP Retrieval & Extraction**: Connects via `imaplib` (`IMAP4_SSL`) to the user's export mailbox, filters `"EBSCOhost Record Export"` messages, selects only the **latest link per time slice** (deduplicating retries), downloads `.zip` archives via `requests`, and extracts/renames `.ris` files cleanly. |
| **5** | `function_5()` | **RIS Consolidation**: Scans downloaded `.ris` files within a user-specified year range (`start_year`–`end_year`), merges them into `combined_<start>-<end>.ris`, and reports total record counts (counted via `Y1  -` tags). |

---

## Setup & Usage

### Prerequisites
- **Python 3.11+**
- **Google Chrome** (Selenium 4's built-in Selenium Manager resolves ChromeDriver automatically unless a custom driver path is provided)
- Authorized institutional library access to **EBSCOhost EconLit with Full Text**
- An **IMAP-enabled email account** with an app password (institutional SSO/OAuth2-only mailboxes are typically incompatible with standard `imaplib` username/password login)

### Installation

```bash
git clone https://github.com/suppadet-auttasiriluxe/econlit-ebsco-metadata-pipeline.git
cd econlit-ebsco-metadata-pipeline
pip install -r requirements.txt
```

### Configuration (Optional Environment Variables)

You can pre-populate settings via environment variables (see [`.env.example`](.env.example) for all supported keys: `EBSCO_LOGIN_URL`, `EBSCO_USER_ID`, `EBSCO_PASSWORD`, `EXPORT_EMAIL`, `IMAP_SERVER`, `IMAP_PASSWORD`, `CHROMEDRIVER_PATH`, `DOWNLOAD_DIR`), or enter them interactively at runtime (`getpass` masks password input).

### Running the Pipeline

```bash
python src/econlit_extractor.py
```

Follow the numbered menu (`1` -> `2` -> `3` -> `4` -> `5`), or type `exit` to quit.

---

## Repository Structure

```text
├── src/
│   └── econlit_extractor.py   # Sanitized, self-contained 5-stage extraction CLI
├── .env.example               # Template for optional runtime environment variables
├── .gitignore                 # Excludes .env, chromedriver binaries, .zip/.ris outputs & IDE files
├── LICENSE                    # MIT License
├── requirements.txt           # Python dependencies (selenium, requests)
└── README.md
```

---

## Technical Notes & Replicability Caveats

- **EBSCOhost Classic UI Selectors**: Element IDs in `src/econlit_extractor.py` (e.g., `Searchbox1`, `common_DT1_FromYear`, `ctl00_ctl00_MainContentArea_MainContentArea_lnkAlertSaveShare`) target the classic EBSCOhost interface active at the time of data collection (2024–2025). Institutions migrated to the newer EBSCO UI or using custom login portals may require selector updates in `function_1`–`function_3`.
- **Sequential Pacing & Retries**: `function_3` includes `refresh_and_retry` / quarter-skipping logic; monitor console logs for any failed month slices so they can be re-queried selectively.
- **No Sensitive Data**: All personal usernames, passwords, emails, local paths, and institutional library proxy signatures present during original development have been removed and replaced with runtime prompts / environment variables.

---

## Attribution & License

- **Author**: Suppadet Auttasiriluxe
- **Academic Context**: Research Assistantship, University of Turin — Supervised by **Prof. Aldo Geuna** and **Daniel Souza**
- **License**: MIT License — see [`LICENSE`](LICENSE) for details.
