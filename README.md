# ACS Cardiology Website (`acscardiology.com`)

Modern, zero-dependency, bilingual (English & Spanish) static website for **Advanced Cardiovascular Specialists of Central California (ACS Cardiology)** in Clovis, California.

## Architecture
- **100% Static & PHI-Free:** Appointments use **Phone (`(559) 571-1524`)** and **Community Health System MyChart** only—no unencrypted web contact forms and zero server-side PHP dependencies.
- **Zero-Dependency Static Generator:** `scripts/build.py` uses Python 3's standard library to compile structured JSON files in `content/` and styles/assets in `src/` into `dist/`.
- **Bilingual Native Routes:** Generates English (`/`) and Spanish (`/es/`) pages, plus `robots.txt`, `sitemap.xml`, and Schema.org `MedicalClinic` / `Physician` JSON-LD.

## Project Structure
```text
acscardiology-website/
├── content/                # Edit practice info, providers, services, prep & translations here
│   ├── practice.json       # Contact info, MyChart URL, hours, insurance, legal notices
│   ├── providers.json      # Physicians, Nurse Practitioner, and Our Care Team section
│   ├── programs.json       # 3 flagship subspecialty landing pages (SEO hubs)
│   ├── services.json       # 14 diagnostic tests & clinical services + test prep checklists
│   ├── education.json      # Patient education guides, 10 conditions & ACC CardioSmart links
│   └── i18n.json           # English & Spanish UI copy
├── src/
│   ├── styles/main.css     # Editorial terracotta/gold/alabaster design system + print CSS
│   ├── js/site.js          # Minimal progressive enhancement (mobile nav, accordions, print)
│   └── assets/images/      # Drop real headshots, office/staff photos & logo files here
├── scripts/
│   └── build.py            # Static site generator -> outputs to dist/
└── dist/                   # Generated static site (deploy this directory)
```

## Build & Preview Locally
```bash
python3 scripts/build.py
python3 -m http.server 8080 --directory dist
```
Then open `http://localhost:8080`.

## Swapping In Real Photos & Office Details
1. **Provider & Office Photos:** Place optimized `.jpg`/`.webp` photos in `src/assets/images/` (e.g., `dr-daniele.jpg`, `dr-kunchakarra.jpg`, `dr-kiel.jpg`, `np-provider.jpg`, `care-team.jpg`, `clinic-interior.jpg`) and set the matching `photo` filename in `content/providers.json`.
2. **Nurse Practitioner Details:** Update the `nurse-practitioner` entry in `content/providers.json`.
3. **Hours & Accepted Insurance:** Update `hours` and `insurance` in `content/practice.json`.
4. **Clinical Review Sign-Off:** Once physicians review the drafted test prep checklists in `content/services.json` and guides in `content/education.json`, update `reviewStatus` and `lastReviewed`.
5. Rebuild with `python3 scripts/build.py`.

## Deploying to Cloudflare Pages or Vercel (Keeping Domain on GoDaddy)
- **Cloudflare Pages (Recommended):** Connect this Git repo → Build command: `python3 scripts/build.py` → Build output directory: `dist`. Add custom domain `www.acscardiology.com` and `acscardiology.com`, then update the DNS `CNAME` / `A` records in GoDaddy.
- **Vercel:** Connect this Git repo → Build command: `python3 scripts/build.py` → Output directory: `dist`. Point GoDaddy DNS per Vercel's domain instructions.
