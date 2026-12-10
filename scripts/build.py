#!/usr/bin/env python3
"""
Static site generator for Advanced Cardiovascular Specialists of Central California
(acscardiology.com). Zero external dependencies — Python 3 standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT / "content"
SRC_DIR = ROOT / "src"
DIST_DIR = ROOT / "dist"
LANGS = ("en", "es")
BASE_PATH = ""
NOINDEX = False
ASSET_HASHES: dict[str, str] = {}


def load_json(name: str) -> Any:
    with (CONTENT_DIR / name).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def esc(value: str) -> str:
    return html.escape(str(value), quote=True)


def loc(obj: Any, lang: str) -> Any:
    if isinstance(obj, dict) and lang in obj:
        return obj[lang]
    return obj


def route_url(route: str, lang: str) -> str:
    clean = route.strip("/")
    prefix = "" if lang == "en" else "/es"
    if not clean:
        path = f"{prefix}/" if prefix else "/"
    else:
        path = f"{prefix}/{clean}/"
    return f"{BASE_PATH}{path}"


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def asset_url(asset_path: str) -> str:
    clean = asset_path.lstrip("/")
    ver = ASSET_HASHES.get(clean)
    suffix = f"?v={ver}" if ver else ""
    return f"{BASE_PATH}/{clean}{suffix}"


def alt_lang(lang: str) -> str:
    return "es" if lang == "en" else "en"


def brand_logo_html(practice: dict[str, Any], lang: str, *, variant: str = "header") -> str:
    alt = esc(f'{practice["shortName"]} — {loc(practice["name"], lang)}')
    if variant == "footer":
        src = asset_url("assets/images/acs-logo-light.png")
        return f'<img class="footer-logo-img" src="{src}" alt="{alt}" width="149" height="52">'
    src = asset_url("assets/images/acs-logo.png")
    if variant == "referral":
        return f'<img class="referral-logo-img" src="{src}" alt="{alt}" width="149" height="52">'
    return f'<img class="brand-logo-img" src="{src}" alt="{alt}" width="280" height="98">'


def ecg_svg() -> str:
    return (
        '<svg class="ecg-line" viewBox="0 0 120 28" fill="none" aria-hidden="true">'
        '<path d="M2 15H24L31 15L36 6L42 23L48 3L54 19L59 15H84L90 11L96 15H118" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        "</svg>"
    )


def portrait_html(provider: dict[str, Any], lang: str) -> str:
    photo = provider.get("photo")
    alt_text = esc(loc(provider["photoAlt"], lang))
    if photo and (SRC_DIR / "assets" / "images" / photo).exists():
        return (
            '<div class="portrait-frame">'
            f'<img src="{asset_url("assets/images/" + photo)}" alt="{alt_text}" loading="lazy">'
            "</div>"
        )
    slot_label = (
        "Portrait Photo Slot" if lang == "en" else "Espacio para Fotografía"
    )
    return (
        '<div class="portrait-frame" role="img" aria-label="' + alt_text + '">'
        f'<div class="portrait-monogram">{esc(provider["initials"])}</div>'
        f'<span class="portrait-caption">{esc(slot_label)}</span>'
        "</div>"
    )


def clinic_photo_html(slot: dict[str, Any], lang: str) -> str:
    photo = slot.get("photo")
    caption = esc(loc(slot["caption"], lang))
    if photo and (SRC_DIR / "assets" / "images" / photo).exists():
        return (
            '<figure class="photo-slot" style="padding:0;border:none;">'
            f'<img src="{asset_url("assets/images/" + photo)}" alt="{caption}" loading="lazy">'
            "</figure>"
        )
    return (
        '<div class="photo-slot">'
        '<strong style="color:var(--ink);font-size:0.92rem;margin-bottom:0.35rem;">'
        + ("Real Practice Photography Slot" if lang == "en" else "Espacio para Fotografía Real")
        + "</strong>"
        f'<span style="font-size:0.84rem;max-width:32ch;">{caption}</span>'
        "</div>"
    )


def build_json_ld(practice: dict[str, Any], providers_data: dict[str, Any]) -> str:
    physicians = []
    for p in providers_data["providers"]:
        if p.get("placeholder"):
            continue
        physicians.append(
            {
                "@type": "Physician",
                "name": p["name"],
                "medicalSpecialty": "Cardiovascular",
                "worksFor": {"@type": "MedicalClinic", "name": practice["name"]["en"]},
            }
        )
    schema = {
        "@context": "https://schema.org",
        "@type": "MedicalClinic",
        "name": practice["name"]["en"],
        "alternateName": practice["shortName"],
        "url": practice["siteUrl"],
        "telephone": practice["contact"]["phoneHref"].replace("tel:", ""),
        "faxNumber": "+15598536659",
        "email": practice["contact"]["email"],
        "medicalSpecialty": [
            "Cardiovascular",
            "Women's Cardiovascular Health",
            "Cardio-Oncology",
            "Advanced Heart Failure and Transplant Cardiology",
        ],
        "address": {
            "@type": "PostalAddress",
            "streetAddress": practice["address"]["street"],
            "addressLocality": practice["address"]["city"],
            "addressRegion": practice["address"]["state"],
            "postalCode": practice["address"]["zip"],
            "addressCountry": "US",
        },
        "areaServed": ["Clovis, CA", "Fresno, CA", "Central Valley, CA"],
        "employee": physicians,
    }
    return json.dumps(schema, ensure_ascii=False)


def render_layout(
    *,
    lang: str,
    route: str,
    title: str,
    description: str,
    body_html: str,
    practice: dict[str, Any],
    providers_data: dict[str, Any],
    programs: list[dict[str, Any]],
    t: dict[str, Any],
    active_nav: str,
) -> str:
    other = alt_lang(lang)
    canonical = f'{practice["siteUrl"]}{route_url(route, lang)}'
    en_url = f'{practice["siteUrl"]}{route_url(route, "en")}'
    es_url = f'{practice["siteUrl"]}{route_url(route, "es")}'
    switch_href = route_url(route, other)

    nav_items = [
        ("home", "", t["nav"]["home"]),
        ("team", "team", t["nav"]["team"]),
        ("services", "services", t["nav"]["services"]),
        ("education", "education", t["nav"]["education"]),
        ("referring", "referring-providers", t["nav"]["referring"]),
        ("contact", "contact", t["nav"]["contact"]),
    ]

    nav_links_desktop = "".join(
        f'<a href="{route_url(r, lang)}"'
        + (' aria-current="page"' if key == active_nav else "")
        + f">{esc(label)}</a>"
        for key, r, label in nav_items
    )

    nav_links_mobile = "".join(
        f'<a href="{route_url(r, lang)}"'
        + (' aria-current="page"' if key == active_nav else "")
        + f">{esc(label)}</a>"
        for key, r, label in nav_items
    )

    footer_programs = "".join(
        f'<li><a href="{route_url("programs/" + p["slug"], lang)}">{esc(loc(p["title"], lang))}</a></li>'
        for p in programs
    )

    year = date.today().year
    json_ld = build_json_ld(practice, providers_data)
    robots_meta = '\n  <meta name="robots" content="noindex, nofollow">' if NOINDEX else ""

    return f"""<!DOCTYPE html>
<html lang="{esc(lang)}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(description)}">{robots_meta}
  <link rel="canonical" href="{esc(canonical)}">
  <link rel="alternate" hreflang="en" href="{esc(en_url)}">
  <link rel="alternate" hreflang="es" href="{esc(es_url)}">
  <link rel="alternate" hreflang="x-default" href="{esc(en_url)}">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:site_name" content="{esc(practice['shortName'])}">
  <link rel="icon" type="image/svg+xml" href="{asset_url('assets/favicon.svg')}">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;0,6..72,600;1,6..72,400&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{asset_url('assets/main.css')}">
  <script type="application/ld+json">{json_ld}</script>
</head>
<body>
  <a class="skip-link" href="#main-content">{"Skip to main content" if lang == "en" else "Ir al contenido principal"}</a>

  <div class="utility-bar">
    <div class="container utility-inner">
      <div class="utility-info">
        <span>{esc(practice["address"]["full"])}</span>
        <span class="utility-sep" aria-hidden="true">·</span>
        <a href="{esc(practice['contact']['phoneHref'])}">{esc(practice["contact"]["phoneDisplay"])}</a>
      </div>
      <div class="utility-actions">
        <a href="{route_url('referring-providers', lang)}" style="color:var(--ink-on-dark-muted);text-decoration:none;">{esc(t["nav"]["referring"])}</a>
        <a class="lang-switch" href="{esc(switch_href)}" hreflang="{esc(other)}">{esc(t["otherLangLabel"])}</a>
      </div>
    </div>
  </div>

  <header class="site-header">
    <div class="container header-brand-row">
      <a class="brand" href="{route_url('', lang)}">
        {brand_logo_html(practice, lang, variant="header")}
      </a>

      <div class="header-ctas">
        <a class="btn btn-outline" href="{esc(practice['epic']['myChartUrl'])}" target="_blank" rel="noopener noreferrer">{"MyChart Login" if lang == "en" else "Acceso a MyChart"}</a>
        <a class="btn btn-primary" href="{esc(practice['contact']['phoneHref'])}">{esc(t["cta"]["callOffice"])}</a>
      </div>

      <button class="nav-toggle" type="button" data-nav-toggle aria-expanded="false" aria-controls="mobile-drawer">
        <span>{"Menu" if lang == "en" else "Menú"}</span>
      </button>
    </div>

    <div class="mobile-drawer" id="mobile-drawer" data-mobile-drawer>
      <nav class="mobile-nav-list" aria-label="{"Mobile navigation" if lang == "en" else "Navegación móvil"}">
        {nav_links_mobile}
      </nav>
      <div class="btn-group">
        <a class="btn btn-primary btn-sm" href="{esc(practice['contact']['phoneHref'])}">{esc(t["cta"]["callOffice"])}</a>
        <a class="btn btn-outline btn-sm" href="{esc(practice['epic']['myChartUrl'])}" target="_blank" rel="noopener noreferrer">{esc(t["cta"]["myChart"])}</a>
        <a class="btn btn-outline btn-sm" href="{esc(switch_href)}">{esc(t["otherLangLabel"])}</a>
      </div>
    </div>
  </header>

  <div class="nav-bar">
    <div class="container nav-bar-inner">
      <nav class="main-nav" aria-label="{"Primary navigation" if lang == "en" else "Navegación principal"}">
        {nav_links_desktop}
      </nav>
      <div class="nav-bar-quick">
        <a href="{route_url('programs/womens-heart', lang)}">{"Women's Heart Program →" if lang == "en" else "Salud Cardíaca Femenina →"}</a>
      </div>
    </div>
  </div>

  <main id="main-content">
    {body_html}
  </main>

  <footer class="site-footer">
    <div class="container">
      <div class="footer-grid">
        <div>
          <a class="brand" href="{route_url('', lang)}" style="margin-bottom:1.15rem;">
            {brand_logo_html(practice, lang, variant="footer")}
          </a>
          <p style="color:var(--ink-on-dark-muted);max-width:38ch;margin-bottom:1.15rem;">{esc(t["footer"]["practiceSummary"])}</p>
          <div class="btn-group">
            <a class="btn btn-primary btn-sm" href="{esc(practice['contact']['phoneHref'])}">{esc(t["cta"]["callOffice"])}</a>
            <a class="btn btn-ghost-dark btn-sm" href="{esc(practice['epic']['myChartUrl'])}" target="_blank" rel="noopener noreferrer">{esc(t["cta"]["myChart"])}</a>
          </div>
        </div>

        <div>
          <h3>{esc(t["footer"]["navHeading"])}</h3>
          <ul class="footer-links">
            <li><a href="{route_url('', lang)}">{esc(t["nav"]["home"])}</a></li>
            <li><a href="{route_url('team', lang)}">{esc(t["nav"]["team"])}</a></li>
            <li><a href="{route_url('services', lang)}">{esc(t["nav"]["services"])}</a></li>
            <li><a href="{route_url('education', lang)}">{esc(t["nav"]["education"])}</a></li>
            <li><a href="{route_url('referring-providers', lang)}">{esc(t["nav"]["referring"])}</a></li>
            <li><a href="{route_url('contact', lang)}">{esc(t["nav"]["contact"])}</a></li>
          </ul>
        </div>

        <div>
          <h3>{esc(t["footer"]["programsHeading"])}</h3>
          <ul class="footer-links">
            {footer_programs}
            <li><a href="{route_url('referral-form', lang)}">{esc(t["cta"]["printReferral"])}</a></li>
          </ul>
        </div>

        <div>
          <h3>{esc(t["footer"]["contactHeading"])}</h3>
          <p style="color:var(--ink-on-dark-muted);margin-bottom:0.5rem;">{esc(practice["address"]["street"])}<br>{esc(practice["address"]["city"])}, {esc(practice["address"]["state"])} {esc(practice["address"]["zip"])}</p>
          <p style="color:var(--ink-on-dark-muted);margin-bottom:0.35rem;"><strong style="color:#fff;">{"Phone" if lang == "en" else "Teléfono"}:</strong> <a href="{esc(practice['contact']['phoneHref'])}" style="color:var(--gold-light);">{esc(practice["contact"]["phoneDisplay"])}</a></p>
          <p style="color:var(--ink-on-dark-muted);margin-bottom:0.35rem;"><strong style="color:#fff;">Fax:</strong> {esc(practice["contact"]["faxDisplay"])}</p>
          <p style="color:var(--ink-on-dark-muted);margin-bottom:0;"><strong style="color:#fff;">Email:</strong> <a href="mailto:{esc(practice['contact']['email'])}" style="color:var(--gold-light);">{esc(practice["contact"]["email"])}</a></p>
        </div>
      </div>

      <div class="footer-bottom">
        <span>© {year} {esc(t["footer"]["copyright"])}</span>
        <span>{esc(t["footer"]["phiNote"])}</span>
      </div>
    </div>
  </footer>

  <script src="{asset_url('assets/site.js')}" defer></script>
</body>
</html>
"""


def render_home(
    lang: str,
    practice: dict[str, Any],
    providers_data: dict[str, Any],
    programs: list[dict[str, Any]],
    services: list[dict[str, Any]],
    education: dict[str, Any],
    t: dict[str, Any],
) -> str:
    ht = t["home"]
    trust_items = "".join(
        f'<div class="trust-item"><div class="trust-value">{esc(item["value"])}</div>'
        f'<div class="trust-label">{esc(item["label"])}</div></div>'
        for item in ht["trustBar"]
    )

    program_cards = "".join(
        f"""<article class="card card-interactive card-accent">
          <span class="badge badge-terracotta" style="align-self:flex-start;margin-bottom:0.85rem;">{esc(loc(p["eyebrow"], lang))}</span>
          <h3>{esc(loc(p["title"], lang))}</h3>
          <p>{esc(loc(p["shortDescription"], lang))}</p>
          <a class="card-footer-link" href="{route_url('programs/' + p['slug'], lang)}">{esc(t['cta']['exploreProgram'])} →</a>
        </article>"""
        for p in programs
    )

    provider_cards = "".join(
        f"""<article class="provider-card">
          {portrait_html(p, lang)}
          <div class="provider-body">
            <h3 style="margin-bottom:0.25rem;">{esc(p["name"])}</h3>
            <div class="provider-role">{esc(loc(p["featuredBadge"], lang))}</div>
            <p style="font-size:0.9rem;margin-bottom:0.75rem;">{esc(loc(p["bio"], lang)[0])}</p>
            <a class="card-footer-link" href="{route_url('team', lang)}#{esc(p['id'])}">{esc("View full bio" if lang == "en" else "Ver biografía completa")} →</a>
          </div>
        </article>"""
        for p in providers_data["providers"]
    )

    care_team = providers_data["careTeam"]
    care_pillars = "".join(
        f"""<div class="card">
          <h3>{esc(loc(item["title"], lang))}</h3>
          <p style="margin-bottom:0;">{esc(loc(item["body"], lang))}</p>
        </div>"""
        for item in care_team["pillars"]
    )
    care_photos = "".join(clinic_photo_html(slot, lang) for slot in care_team["officePhotos"])

    featured_services = services[:6]
    service_cards = "".join(
        f"""<article class="card card-interactive">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.75rem;flex-wrap:wrap;">
            <span class="badge badge-forest">{esc(loc(s["locationLabel"], lang))}</span>
            <span style="font-size:0.8rem;color:var(--ink-muted);">{esc(loc(s["duration"], lang))}</span>
          </div>
          <h3>{esc(loc(s["name"], lang))}</h3>
          <p style="font-size:0.92rem;">{esc(loc(s["shortSummary"], lang))}</p>
          <a class="card-footer-link" href="{route_url('services/' + s['slug'], lang)}">{esc(t['cta']['viewPrep'])} →</a>
        </article>"""
        for s in featured_services
    )

    conditions_html = "".join(
        f"""<div class="condition-card">
          <h3>{esc(loc(c["name"], lang))}</h3>
          <p>{esc(loc(c["blurb"], lang))}</p>
        </div>"""
        for c in education["conditionsOverview"]
    )

    hospitals_html = "".join(
        f"""<div class="card" style="padding:1.25rem;">
          <span class="badge badge-sand" style="align-self:flex-start;margin-bottom:0.6rem;">{esc(h["system"])}</span>
          <h3 style="font-size:1.15rem;margin-bottom:0.25rem;">{esc(h["name"])}</h3>
          <p style="font-size:0.86rem;margin-bottom:0;">{esc(h["city"])} · {esc(loc(h["scope"], lang))}</p>
        </div>"""
        for h in practice["hospitalPrivileges"]
    )

    womens_callout_title = (
        "Two Female Cardiologists in Fresno & Clovis"
        if lang == "en"
        else "Dos Cardiólogas Especialistas en Fresno y Clovis"
    )
    womens_callout_body = (
        "Dr. Teresa Daniele and Dr. Siri Kunchakarra lead one of the Central Valley's rare female-led cardiovascular practices—anchored by attentive listening and specialized clinical precision."
        if lang == "en"
        else "La Dra. Teresa Daniele y la Dra. Siri Kunchakarra lideran una de las pocas prácticas cardiovasculares dirigidas por médicas en el Valle Central—con escucha atenta y precisión clínica especializada."
    )

    return f"""
    <section class="hero">
      <div class="container hero-grid">
        <div>
          <span class="eyebrow">{esc(ht["heroEyebrow"])}</span>
          <h1>{esc(ht["heroTitle"])}</h1>
          <p class="lead">{esc(ht["heroLead"])}</p>
          <div class="btn-group" style="margin-top:1.75rem;">
            <a class="btn btn-primary" href="{esc(practice['contact']['phoneHref'])}">{esc(t["cta"]["callOffice"])}</a>
            <a class="btn btn-secondary" href="{esc(practice['epic']['myChartUrl'])}" target="_blank" rel="noopener noreferrer">{esc(t["cta"]["myChart"])}</a>
            <a class="btn btn-outline" href="{route_url('referring-providers', lang)}">{esc(t["cta"]["referPatient"])}</a>
          </div>
          <div class="hero-meta-note">
            <span><strong>{"Location" if lang == "en" else "Ubicación"}:</strong> Clovis, CA (Suite 221)</span>
            <span><strong>{"Portal" if lang == "en" else "Portal"}:</strong> Community Health System MyChart</span>
            <span><strong>Fax:</strong> {esc(practice["contact"]["faxDisplay"])}</span>
          </div>
        </div>

        <aside class="hero-panel" aria-label="{"Practice Clinical Highlights" if lang == "en" else "Destacados Clínicos"}">
          <div class="hero-panel-top">
            <span class="hero-panel-label">{"Signature Practice Focus" if lang == "en" else "Enfoque Distintivo"}</span>
            {ecg_svg()}
          </div>
          <div class="hero-highlight-box">
            <h2>{esc(womens_callout_title)}</h2>
            <p>{esc(womens_callout_body)}</p>
          </div>
          <ul class="hero-sub-list">
            <li>
              <span class="sub-title">{"Women's Heart & Preventive Cardiology" if lang == "en" else "Salud Cardíaca Femenina y Prevención"}</span>
              <span class="sub-lead">Dr. Daniele · Dr. Kunchakarra</span>
            </li>
            <li>
              <span class="sub-title">{"Cardio-Oncology & Cardiac CT / MRI" if lang == "en" else "Cardio-Oncología y TC / RM Cardíaca"}</span>
              <span class="sub-lead">Dr. Kunchakarra</span>
            </li>
            <li>
              <span class="sub-title">{"Advanced Heart Failure, LVAD & Transplant" if lang == "en" else "Insuficiencia Cardíaca Avanzada y LVAD"}</span>
              <span class="sub-lead">Dr. Kiel</span>
            </li>
            <li>
              <span class="sub-title">{"Expanded Follow-Up & Continuity" if lang == "en" else "Seguimiento Continuo"}</span>
              <span class="sub-lead">{"Cardiology NP + Staff" if lang == "en" else "NP + Equipo Clínico"}</span>
            </li>
          </ul>
        </aside>
      </div>
    </section>

    <section class="trust-strip" aria-label="{"Practice Highlights" if lang == "en" else "Fortalezas de la Práctica"}">
      <div class="container trust-grid">
        {trust_items}
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="section-header">
          <span class="eyebrow">{esc(ht["pillarsEyebrow"])}</span>
          <h2>{esc(ht["pillarsTitle"])}</h2>
          <p class="lead">{esc(ht["pillarsSubtitle"])}</p>
        </div>
        <div class="grid-3">
          {program_cards}
        </div>
      </div>
    </section>

    <section class="section section-white">
      <div class="container">
        <div class="section-header">
          <span class="eyebrow">{esc(ht["teamEyebrow"])}</span>
          <h2>{esc(ht["teamTitle"])}</h2>
          <p class="lead">{esc(ht["teamSubtitle"])}</p>
        </div>
        <div class="grid-4">
          {provider_cards}
        </div>
        <div style="margin-top:2rem;">
          <a class="btn btn-outline" href="{route_url('team', lang)}">{esc(t["cta"]["meetTeam"])} →</a>
        </div>
      </div>
    </section>

    <section class="section section-sand">
      <div class="container">
        <div class="section-header">
          <span class="eyebrow">{esc(loc(care_team["eyebrow"], lang))}</span>
          <h2>{esc(loc(care_team["title"], lang))}</h2>
          <p class="lead">{esc(loc(care_team["subtitle"], lang))}</p>
        </div>
        <div class="grid-3" style="margin-bottom:1.75rem;">
          {care_pillars}
        </div>
        <div class="grid-2">
          {care_photos}
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="section-header">
          <span class="eyebrow">{esc(t["servicesPage"]["eyebrow"])}</span>
          <h2>{esc(t["servicesPage"]["title"])}</h2>
          <p class="lead">{esc(t["servicesPage"]["lead"])}</p>
        </div>
        <div class="grid-3">
          {service_cards}
        </div>
        <div style="margin-top:2rem;">
          <a class="btn btn-primary" href="{route_url('services', lang)}">{esc(t["cta"]["allServices"])} →</a>
        </div>
      </div>
    </section>

    <section class="section section-white">
      <div class="container">
        <div class="section-header">
          <span class="eyebrow">{esc(ht["conditionsEyebrow"])}</span>
          <h2>{esc(ht["conditionsTitle"])}</h2>
        </div>
        <div class="conditions-grid">
          {conditions_html}
        </div>
      </div>
    </section>

    <section class="section section-sand">
      <div class="container">
        <div class="section-header">
          <span class="eyebrow">{esc(ht["hospitalsEyebrow"])}</span>
          <h2>{esc(ht["hospitalsTitle"])}</h2>
          <p class="lead">{esc(ht["hospitalsLead"])}</p>
        </div>
        <div class="grid-4">
          {hospitals_html}
        </div>
      </div>
    </section>

    <section class="section section-dark">
      <div class="container">
        <div style="max-width:740px;">
          <span class="eyebrow">{esc(ht["appointmentBannerEyebrow"])}</span>
          <h2>{esc(ht["appointmentBannerTitle"])}</h2>
          <p class="lead" style="color:var(--ink-on-dark-muted);">{esc(ht["appointmentBannerLead"])}</p>
          <div class="btn-group" style="margin-top:1.75rem;">
            <a class="btn btn-primary" href="{esc(practice['contact']['phoneHref'])}">{esc(t["cta"]["callOffice"])}</a>
            <a class="btn btn-light" href="{esc(practice['epic']['myChartUrl'])}" target="_blank" rel="noopener noreferrer">{esc(t["cta"]["myChart"])}</a>
            <a class="btn btn-ghost-dark" href="{route_url('contact', lang)}">{esc(t["nav"]["contact"])}</a>
          </div>
        </div>
      </div>
    </section>

    <section class="section" style="padding:2rem 0;">
      <div class="container">
        <div class="emergency-banner" role="note">
          <strong>{"Emergency Notice:" if lang == "en" else "Aviso de Emergencia:"}</strong> {esc(loc(practice["emergencyNotice"], lang))}
        </div>
      </div>
    </section>
    """


def render_program_page(
    lang: str,
    program: dict[str, Any],
    practice: dict[str, Any],
    providers_by_id: dict[str, Any],
    services_by_slug: dict[str, Any],
    t: dict[str, Any],
) -> str:
    highlights = "".join(f"<li>{esc(item)}</li>" for item in loc(program["highlights"], lang))
    who_list = "".join(f"<li>{esc(item)}</li>" for item in loc(program["whoShouldVisit"], lang))

    lead_cards = "".join(
        f"""<article class="card" style="flex-direction:row;gap:1.25rem;align-items:center;">
          <div style="width:92px;flex-shrink:0;">{portrait_html(providers_by_id[pid], lang)}</div>
          <div>
            <h3 style="margin-bottom:0.2rem;">{esc(providers_by_id[pid]["name"])}</h3>
            <p style="font-size:0.86rem;color:var(--terracotta);font-weight:600;margin-bottom:0.4rem;">{esc(loc(providers_by_id[pid]["featuredBadge"], lang))}</p>
            <a href="{route_url('team', lang)}#{esc(pid)}" style="font-size:0.86rem;font-weight:700;">{"View profile" if lang == "en" else "Ver perfil"} →</a>
          </div>
        </article>"""
        for pid in program["leadProviderIds"]
        if pid in providers_by_id
    )

    related_services = "".join(
        f"""<article class="card card-interactive">
          <span class="badge badge-forest" style="align-self:flex-start;margin-bottom:0.65rem;">{esc(loc(services_by_slug[slug]["locationLabel"], lang))}</span>
          <h3>{esc(loc(services_by_slug[slug]["name"], lang))}</h3>
          <p style="font-size:0.9rem;">{esc(loc(services_by_slug[slug]["shortSummary"], lang))}</p>
          <a class="card-footer-link" href="{route_url('services/' + slug, lang)}">{esc(t["cta"]["viewPrep"])} →</a>
        </article>"""
        for slug in program["relatedServiceSlugs"]
        if slug in services_by_slug
    )

    return f"""
    <section class="page-hero">
      <div class="container">
        <a class="breadcrumb" href="{route_url('', lang)}">← {esc(t["nav"]["home"])}</a>
        <span class="eyebrow">{esc(loc(program["eyebrow"], lang))}</span>
        <h1>{esc(loc(program["title"], lang))}</h1>
        <p class="lead">{esc(loc(program["heroSummary"], lang))}</p>
        <div class="btn-group" style="margin-top:1.5rem;">
          <a class="btn btn-primary" href="{esc(practice['contact']['phoneHref'])}">{esc(t["cta"]["callOffice"])}</a>
          <a class="btn btn-secondary" href="{route_url('referring-providers', lang)}">{esc(t["cta"]["referPatient"])}</a>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container grid-2">
        <div class="card card-accent">
          <h2>{"Program Strengths" if lang == "en" else "Fortalezas del Programa"}</h2>
          <ul class="check-list">{highlights}</ul>
        </div>
        <div class="card">
          <h2>{"Who Should Consider an Evaluation" if lang == "en" else "Quién Debe Considerar una Evaluación"}</h2>
          <ul class="check-list">{who_list}</ul>
        </div>
      </div>

      <div class="container" style="margin-top:2.75rem;">
        <h2>{"Program Leadership" if lang == "en" else "Liderazgo del Programa"}</h2>
        <div class="grid-2" style="margin-top:1rem;">
          {lead_cards}
        </div>
      </div>

      <div class="container" style="margin-top:3rem;">
        <h2>{"Key Diagnostics & Services" if lang == "en" else "Estudios y Servicios Clave"}</h2>
        <div class="grid-4" style="margin-top:1rem;">
          {related_services}
        </div>

        <div class="review-byline">
          <span><strong>{esc(t["servicesPage"]["reviewedByLabel"])}:</strong> {esc(program["reviewedBy"])}</span>
          <span class="badge badge-draft">{esc(loc(program["reviewStatus"], lang))}</span>
        </div>
      </div>
    </section>
    """


def render_team_page(
    lang: str,
    practice: dict[str, Any],
    providers_data: dict[str, Any],
    t: dict[str, Any],
) -> str:
    tp = t["teamPage"]
    bios = []
    for p in providers_data["providers"]:
        paras = "".join(f"<p>{esc(para)}</p>" for para in loc(p["bio"], lang))
        specs = "".join(f"<li>{esc(s)}</li>" for s in loc(p["specialties"], lang))
        certs = "".join(f"<li>{esc(c)}</li>" for c in loc(p["certifications"], lang))
        placeholder_badge = (
            '<span class="badge badge-draft" style="margin-left:0.5rem;">Profile Pending Name &amp; Bio</span>'
            if p.get("placeholder")
            else ""
        )
        bios.append(
            f"""<article class="provider-bio-full" id="{esc(p['id'])}">
              <div>
                {portrait_html(p, lang)}
              </div>
              <div>
                <div style="display:flex;flex-wrap:wrap;align-items:center;gap:0.5rem;margin-bottom:0.4rem;">
                  <span class="badge badge-terracotta">{esc(loc(p["featuredBadge"], lang))}</span>
                  {placeholder_badge}
                </div>
                <h2 style="margin-bottom:0.3rem;">{esc(p["name"])}</h2>
                <p style="font-weight:600;color:var(--ink);margin-bottom:1rem;">{esc(loc(p["role"], lang))}</p>
                {paras}
                <h3 style="font-family:var(--font-sans);font-size:0.84rem;text-transform:uppercase;letter-spacing:0.06em;color:var(--ink-muted);margin-top:1.15rem;">{esc(tp["specialtiesLabel"])}</h3>
                <ul class="pill-list">{specs}</ul>
                <h3 style="font-family:var(--font-sans);font-size:0.84rem;text-transform:uppercase;letter-spacing:0.06em;color:var(--ink-muted);margin-top:1rem;">{esc(tp["certificationsLabel"])}</h3>
                <ul class="check-list">{certs}</ul>
                <p style="font-size:0.9rem;margin-bottom:0;"><strong>{esc(tp["privilegesLabel"])}:</strong> {esc(loc(p["privileges"], lang))}</p>
              </div>
            </article>"""
        )

    care = providers_data["careTeam"]
    care_pillars = "".join(
        f'<div class="card"><h3>{esc(loc(item["title"], lang))}</h3><p style="margin-bottom:0;">{esc(loc(item["body"], lang))}</p></div>'
        for item in care["pillars"]
    )
    care_photos = "".join(clinic_photo_html(slot, lang) for slot in care["officePhotos"])

    return f"""
    <section class="page-hero">
      <div class="container">
        <span class="eyebrow">{esc(tp["eyebrow"])}</span>
        <h1>{esc(tp["title"])}</h1>
        <p class="lead">{esc(tp["lead"])}</p>
      </div>
    </section>

    <section class="section">
      <div class="container">
        {"".join(bios)}
      </div>
    </section>

    <section class="section section-sand" id="care-team">
      <div class="container">
        <div class="section-header">
          <span class="eyebrow">{esc(loc(care["eyebrow"], lang))}</span>
          <h2>{esc(loc(care["title"], lang))}</h2>
          <p class="lead">{esc(loc(care["subtitle"], lang))}</p>
        </div>
        <div class="grid-3" style="margin-bottom:1.75rem;">{care_pillars}</div>
        <div class="grid-2">{care_photos}</div>
      </div>
    </section>
    """


def render_services_hub(
    lang: str,
    services: list[dict[str, Any]],
    t: dict[str, Any],
) -> str:
    sp = t["servicesPage"]
    groups = [
        ("in-office", sp["inOfficeHeading"]),
        ("hospital-based", sp["hospitalHeading"]),
        ("preventive-clinic", sp["preventiveHeading"]),
    ]

    sections_html = []
    for cat_key, heading in groups:
        items = [s for s in services if s["category"] == cat_key]
        if not items:
            continue
        cards = "".join(
            f"""<article class="card card-interactive">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;margin-bottom:0.7rem;flex-wrap:wrap;">
                <span class="badge {'badge-forest' if cat_key == 'in-office' else 'badge-terracotta'}">{esc(loc(s["locationLabel"], lang))}</span>
                {'<span class="badge badge-sand">' + esc(sp["prepBadge"]) + '</span>' if s.get("prepRequired") else ''}
              </div>
              <h3>{esc(loc(s["name"], lang))}</h3>
              <p style="font-size:0.92rem;">{esc(loc(s["shortSummary"], lang))}</p>
              <p style="font-size:0.82rem;color:var(--ink-muted);margin-bottom:0.5rem;"><strong>{esc(sp["durationLabel"])}:</strong> {esc(loc(s["duration"], lang))}</p>
              <a class="card-footer-link" href="{route_url('services/' + s['slug'], lang)}">{esc(t['cta']['viewPrep'])} →</a>
            </article>"""
            for s in items
        )
        sections_html.append(
            f"""<div style="margin-bottom:3.25rem;">
              <h2 style="margin-bottom:1.25rem;">{esc(heading)}</h2>
              <div class="grid-3">{cards}</div>
            </div>"""
        )

    return f"""
    <section class="page-hero">
      <div class="container">
        <span class="eyebrow">{esc(sp["eyebrow"])}</span>
        <h1>{esc(sp["title"])}</h1>
        <p class="lead">{esc(sp["lead"])}</p>
      </div>
    </section>

    <section class="section">
      <div class="container">
        {"".join(sections_html)}
      </div>
    </section>
    """


def render_service_detail(
    lang: str,
    service: dict[str, Any],
    practice: dict[str, Any],
    t: dict[str, Any],
) -> str:
    sp = t["servicesPage"]
    prep_items = "".join(f"<li>{esc(step)}</li>" for step in loc(service["prepSteps"], lang))
    return f"""
    <section class="page-hero">
      <div class="container-narrow">
        <a class="breadcrumb no-print" href="{route_url('services', lang)}">{esc(sp["backToServices"])}</a>
        <div style="display:flex;flex-wrap:wrap;gap:0.55rem;margin-bottom:0.85rem;">
          <span class="badge badge-forest">{esc(loc(service["locationLabel"], lang))}</span>
          <span class="badge badge-sand">{esc(sp["durationLabel"])}: {esc(loc(service["duration"], lang))}</span>
        </div>
        <h1>{esc(loc(service["name"], lang))}</h1>
        <p class="lead">{esc(loc(service["shortSummary"], lang))}</p>
        <div class="btn-group no-print" style="margin-top:1.35rem;">
          <a class="btn btn-primary btn-sm" href="{esc(practice['contact']['phoneHref'])}">{esc(t["cta"]["callOffice"])}</a>
          <button class="btn btn-outline btn-sm" type="button" data-print-trigger>{"Print Preparation Sheet" if lang == "en" else "Imprimir Instrucciones"}</button>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container-narrow">
        <div class="prep-callout" style="margin-bottom:2rem;">
          <h2 style="font-size:1.55rem;margin-bottom:0.85rem;">{esc(sp["howToPrepareLabel"])}</h2>
          <ul class="check-list" style="margin-bottom:0;">
            {prep_items}
          </ul>
        </div>

        <div class="grid-2" style="margin-bottom:2rem;">
          <div class="card">
            <h3>{esc(sp["whatItIsLabel"])}</h3>
            <p style="margin-bottom:0;">{esc(loc(service["whatItIs"], lang))}</p>
          </div>
          <div class="card">
            <h3>{esc(sp["whatToExpectLabel"])}</h3>
            <p style="margin-bottom:0;">{esc(loc(service["whatToExpect"], lang))}</p>
          </div>
        </div>

        <div class="emergency-banner" style="margin-bottom:1.5rem;">
          <strong>{"Questions Before Your Test?" if lang == "en" else "¿Preguntas Antes de su Estudio?"}</strong>
          {" Call our Clovis office at " if lang == "en" else " Llame a nuestra oficina de Clovis al "}
          <a href="{esc(practice['contact']['phoneHref'])}" style="color:inherit;font-weight:700;">{esc(practice["contact"]["phoneDisplay"])}</a>
          {" at least 48 hours ahead if you are unsure whether to hold any medication." if lang == "en" else " con al menos 48 horas de anticipación si tiene dudas sobre algún medicamento."}
        </div>

        <div class="review-byline">
          <span><strong>{esc(sp["reviewedByLabel"])}:</strong> {esc(service["reviewedBy"])}</span>
          <span class="badge badge-draft">{esc(loc(service["reviewStatus"], lang))}</span>
        </div>
      </div>
    </section>
    """


def render_education_page(
    lang: str,
    education: dict[str, Any],
    practice: dict[str, Any],
    t: dict[str, Any],
) -> str:
    ep = t["educationPage"]
    items_html = []
    for idx, guide in enumerate(education["guides"]):
        points = "".join(f"<li>{esc(pt)}</li>" for pt in loc(guide["keyPoints"], lang))
        open_attr = " open" if idx == 0 else ""
        items_html.append(
            f"""<details class="accordion-item" id="{esc(guide['id'])}"{open_attr}>
              <summary>
                <span><span class="accordion-num">{esc(guide["number"])}</span>{esc(loc(guide["title"], lang))}</span>
                <span class="accordion-icon" aria-hidden="true">+</span>
              </summary>
              <div class="accordion-body">
                <p style="font-size:1.02rem;color:var(--ink);">{esc(loc(guide["summary"], lang))}</p>
                <h3 style="font-family:var(--font-sans);font-size:0.84rem;text-transform:uppercase;letter-spacing:0.06em;color:var(--terracotta);margin-top:1rem;">{esc(ep["keyTakeawaysLabel"])}</h3>
                <ul class="check-list">{points}</ul>
                <a class="btn btn-outline btn-sm" href="{esc(guide['cardioSmartUrl'])}" target="_blank" rel="noopener noreferrer">{esc(loc(guide["cardioSmartLabel"], lang))} ↗</a>
              </div>
            </details>"""
        )

    ext_cards = "".join(
        f"""<article class="card card-interactive">
          <h3>{esc(r["name"])}</h3>
          <p style="font-size:0.9rem;">{esc(loc(r["description"], lang))}</p>
          <a class="card-footer-link" href="{esc(r['url'])}" target="_blank" rel="noopener noreferrer">{"Visit Resource" if lang == "en" else "Visitar Recurso"} ↗</a>
        </article>"""
        for r in education["externalResources"]
    )

    return f"""
    <section class="page-hero">
      <div class="container">
        <span class="eyebrow">{esc(ep["eyebrow"])}</span>
        <h1>{esc(ep["title"])}</h1>
        <p class="lead">{esc(ep["lead"])}</p>
      </div>
    </section>

    <section class="section">
      <div class="container-narrow">
        <div class="accordion">
          {"".join(items_html)}
        </div>

        <div class="review-byline" style="margin-top:2rem;">
          <span>{esc(ep["disclaimer"])}</span>
          <span class="badge badge-draft">{"Draft — Pending Physician Sign-Off" if lang == "en" else "Borrador — Pendiente de Aprobación Médica"}</span>
        </div>
      </div>
    </section>

    <section class="section section-sand">
      <div class="container">
        <h2 style="margin-bottom:1.25rem;">{esc(ep["trustedLinksHeading"])}</h2>
        <div class="grid-3">{ext_cards}</div>
      </div>
    </section>
    """


def render_referring_page(
    lang: str,
    practice: dict[str, Any],
    t: dict[str, Any],
) -> str:
    rp = t["referringPage"]
    fax_steps = "".join(f"<li>{esc(s)}</li>" for s in rp["faxSteps"])
    epic_steps = "".join(f"<li>{esc(s)}</li>" for s in rp["epicSteps"])
    col_program = "Clinical Program" if lang == "en" else "Programa Clínico"
    col_indications = "Common Referral Indications" if lang == "en" else "Indicaciones Frecuentes"
    col_specialists = "Lead Specialists" if lang == "en" else "Especialistas"
    routing_rows = "".join(
        f"""<tr>
          <td data-label="{esc(col_program)}"><strong>{esc(r["program"])}</strong></td>
          <td data-label="{esc(col_indications)}">{esc(r["indications"])}</td>
          <td data-label="{esc(col_specialists)}">{esc(r["specialists"])}</td>
        </tr>"""
        for r in rp["routingRows"]
    )

    return f"""
    <section class="page-hero">
      <div class="container">
        <span class="eyebrow">{esc(rp["eyebrow"])}</span>
        <h1>{esc(rp["title"])}</h1>
        <p class="lead">{esc(rp["lead"])}</p>
        <div class="btn-group" style="margin-top:1.5rem;">
          <a class="btn btn-primary" href="{route_url('referral-form', lang)}">{esc(t["cta"]["printReferral"])}</a>
          <a class="btn btn-outline" href="{esc(practice['contact']['phoneHref'])}">{esc(t["cta"]["callOffice"])}</a>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <h2 style="margin-bottom:1.25rem;">{esc(rp["howToReferTitle"])}</h2>
        <div class="grid-2" style="margin-bottom:3rem;">
          <div class="card card-accent">
            <span class="badge badge-terracotta" style="align-self:flex-start;margin-bottom:0.75rem;">Fax: {esc(practice["contact"]["faxDisplay"])}</span>
            <h3>{esc(rp["faxCardTitle"])}</h3>
            <ul class="check-list">{fax_steps}</ul>
            <a class="card-footer-link" href="{route_url('referral-form', lang)}">{esc(t["cta"]["printReferral"])} →</a>
          </div>
          <div class="card">
            <span class="badge badge-forest" style="align-self:flex-start;margin-bottom:0.75rem;">Community Health System Epic</span>
            <h3>{esc(rp["epicCardTitle"])}</h3>
            <ul class="check-list" style="margin-bottom:0;">{epic_steps}</ul>
          </div>
        </div>

        <h2>{esc(rp["routingTitle"])}</h2>
        <p class="lead" style="margin-bottom:1.5rem;">{esc(rp["routingSubtitle"])}</p>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>{"Clinical Program" if lang == "en" else "Programa Clínico"}</th>
                <th>{"Common Referral Indications" if lang == "en" else "Indicaciones Frecuentes"}</th>
                <th>{"Lead Specialists" if lang == "en" else "Especialistas"}</th>
              </tr>
            </thead>
            <tbody>
              {routing_rows}
            </tbody>
          </table>
        </div>
      </div>
    </section>
    """


def render_referral_form(
    lang: str,
    practice: dict[str, Any],
    t: dict[str, Any],
) -> str:
    rf = t["referralForm"]
    return f"""
    <section class="section" style="padding:2rem 0 4rem;">
      <div class="container-narrow">
        <div class="btn-group no-print" style="justify-content:space-between;margin-bottom:1.25rem;">
          <a class="btn btn-outline btn-sm" href="{route_url('referring-providers', lang)}">{esc(rf["backBtn"])}</a>
          <button class="btn btn-primary btn-sm" type="button" data-print-trigger>{esc(rf["printBtn"])}</button>
        </div>

        <div class="referral-sheet">
          <div class="referral-sheet-header">
            <div>
              {brand_logo_html(practice, lang, variant="referral")}
              <h1 style="font-size:1.55rem;margin-bottom:0.25rem;">{esc(rf["title"])}</h1>
              <p style="font-size:0.88rem;margin-bottom:0;color:var(--ink-secondary);">{esc(practice["address"]["full"])}</p>
            </div>
            <div style="text-align:right;font-size:0.88rem;">
              <strong style="color:var(--terracotta-dark);font-size:1rem;">FAX: {esc(practice["contact"]["faxDisplay"])}</strong><br>
              <span>Phone: {esc(practice["contact"]["phoneDisplay"])}</span>
            </div>
          </div>

          <p style="font-size:0.86rem;margin-bottom:1rem;">{esc(rf["subtitle"])}</p>

          <div class="form-section-title">1. Patient Information</div>
          <div class="fill-grid">
            <div class="fill-field"><span class="fill-label">Patient Full Name</span>&nbsp;</div>
            <div class="fill-field"><span class="fill-label">Date of Birth</span>&nbsp;</div>
            <div class="fill-field"><span class="fill-label">Primary Phone</span>&nbsp;</div>
            <div class="fill-field"><span class="fill-label">Preferred Language (English / Spanish / Other)</span>&nbsp;</div>
            <div class="fill-field"><span class="fill-label">Primary Insurance &amp; Member ID</span>&nbsp;</div>
            <div class="fill-field"><span class="fill-label">Authorization # (if HMO/Required)</span>&nbsp;</div>
          </div>

          <div class="form-section-title">2. Referring Provider Information</div>
          <div class="fill-grid">
            <div class="fill-field"><span class="fill-label">Referring Physician / Provider Name</span>&nbsp;</div>
            <div class="fill-field"><span class="fill-label">NPI # / Clinic Name</span>&nbsp;</div>
            <div class="fill-field"><span class="fill-label">Office Phone</span>&nbsp;</div>
            <div class="fill-field"><span class="fill-label">Office Fax (for Consult Note Return)</span>&nbsp;</div>
          </div>

          <div class="form-section-title">3. Requested Specialist or Subspecialty Program</div>
          <div class="checkbox-grid" style="margin-bottom:0.75rem;">
            <div class="checkbox-item"><span class="checkbox-box"></span>First Available / Triage by Subspecialty</div>
            <div class="checkbox-item"><span class="checkbox-box"></span>Women's Cardiovascular Health (Dr. Daniele / Dr. Kunchakarra)</div>
            <div class="checkbox-item"><span class="checkbox-box"></span>Teresa Daniele, MD, FACC (General / Women's / Preventive)</div>
            <div class="checkbox-item"><span class="checkbox-box"></span>Siri Kunchakarra, MD (Cardio-Oncology / Cardiac CT &amp; MRI)</div>
            <div class="checkbox-item"><span class="checkbox-box"></span>Richard Kiel, MD (Advanced Heart Failure / LVAD / Transplant)</div>
            <div class="checkbox-item" style="gap:0.75rem;flex-wrap:wrap;">
              <strong>Urgency:</strong>
              <span style="display:inline-flex;align-items:center;gap:0.35rem;"><span class="checkbox-box"></span>Routine</span>
              <span style="display:inline-flex;align-items:center;gap:0.35rem;"><span class="checkbox-box"></span>Expedited (Call office if urgent)</span>
            </div>
          </div>

          <div class="form-section-title">4. Reason for Consultation &amp; Clinical Summary</div>
          <div class="fill-grid">
            <div class="fill-field fill-field-full"><span class="fill-label">Primary Diagnosis / ICD-10 / Symptoms</span>&nbsp;</div>
            <div class="fill-field fill-field-full"><span class="fill-label">Requested Diagnostics (if applicable: Echo, Stress Echo, Nuclear, Holter, Event, Carotid/Vascular, Device Check)</span>&nbsp;</div>
          </div>

          <div class="form-section-title">5. Please Attach (Helps Avoid Scheduling Delays)</div>
          <div class="checkbox-grid">
            <div class="checkbox-item"><span class="checkbox-box"></span>Patient Demographics &amp; Insurance Card (Front/Back)</div>
            <div class="checkbox-item"><span class="checkbox-box"></span>Most Recent Clinical Progress Note &amp; Med List</div>
            <div class="checkbox-item"><span class="checkbox-box"></span>Recent EKG, Labs (BMP/Lipids/BNP), or Oncology Regimen</div>
            <div class="checkbox-item"><span class="checkbox-box"></span>Prior Echo, Stress, Cath, CT/MRI, or Hospital Discharge Summary</div>
          </div>
        </div>
      </div>
    </section>
    """


def render_contact_page(
    lang: str,
    practice: dict[str, Any],
    t: dict[str, Any],
) -> str:
    cp = t["contactPage"]
    hours_rows = "".join(
        f'<div style="display:flex;justify-content:space-between;padding:0.45rem 0;border-bottom:1px solid var(--border);">'
        f'<span>{esc(loc(row["days"], lang))}</span><strong>{esc(loc(row["time"], lang))}</strong></div>'
        for row in practice["hours"]["rows"]
    )
    first_visit = "".join(f"<li>{esc(item)}</li>" for item in cp["firstVisitItems"])

    return f"""
    <section class="page-hero">
      <div class="container">
        <span class="eyebrow">{esc(cp["eyebrow"])}</span>
        <h1>{esc(cp["title"])}</h1>
        <p class="lead">{esc(cp["lead"])}</p>
      </div>
    </section>

    <section class="section">
      <div class="container">
        <div class="emergency-banner" style="margin-bottom:2rem;">
          <strong>{"Medical Emergency:" if lang == "en" else "Emergencia Médica:"}</strong> {esc(loc(practice["emergencyNotice"], lang))}
        </div>

        <div class="grid-2" style="margin-bottom:2.5rem;">
          <div class="card card-accent">
            <span class="badge badge-terracotta" style="align-self:flex-start;margin-bottom:0.75rem;">{"Direct Phone Scheduling" if lang == "en" else "Citas por Teléfono"}</span>
            <h2>{esc(cp["newPatientsTitle"])}</h2>
            <p>{esc(cp["newPatientsBody"])}</p>
            <div class="btn-group" style="margin-top:auto;">
              <a class="btn btn-primary" href="{esc(practice['contact']['phoneHref'])}">{esc(t["cta"]["callOffice"])}</a>
            </div>
          </div>

          <div class="card">
            <span class="badge badge-forest" style="align-self:flex-start;margin-bottom:0.75rem;">Community Health System Epic</span>
            <h2>{esc(cp["existingPatientsTitle"])}</h2>
            <p>{esc(cp["existingPatientsBody"])}</p>
            <div class="btn-group" style="margin-top:auto;">
              <a class="btn btn-secondary" href="{esc(practice['epic']['myChartUrl'])}" target="_blank" rel="noopener noreferrer">{esc(t["cta"]["myChart"])} ↗</a>
            </div>
          </div>
        </div>

        <div class="grid-2" style="margin-bottom:2.5rem;align-items:start;">
          <div class="card">
            <h3>{esc(cp["officeDetailsTitle"])}</h3>
            <p><strong>{"Address" if lang == "en" else "Dirección"}:</strong><br>{esc(practice["address"]["street"])}<br>{esc(practice["address"]["city"])}, {esc(practice["address"]["state"])} {esc(practice["address"]["zip"])}</p>
            <p><strong>{"Phone" if lang == "en" else "Teléfono"}:</strong> <a href="{esc(practice['contact']['phoneHref'])}">{esc(practice["contact"]["phoneDisplay"])}</a><br>
            <strong>Fax:</strong> {esc(practice["contact"]["faxDisplay"])}<br>
            <strong>Email ({"Non-medical administrative inquiries only" if lang == "en" else "Solo consultas administrativas, sin datos médicos"}):</strong> <a href="mailto:{esc(practice['contact']['email'])}">{esc(practice["contact"]["email"])}</a></p>

            <h4 style="font-family:var(--font-sans);font-size:0.84rem;text-transform:uppercase;letter-spacing:0.06em;color:var(--ink-muted);margin:1.25rem 0 0.4rem;">{esc(cp["hoursLabel"])}</h4>
            {hours_rows}
            <p style="font-size:0.8rem;color:var(--ink-muted);margin-top:0.65rem;margin-bottom:1.1rem;">* {esc(loc(practice["hours"]["note"], lang))}</p>

            <a class="btn btn-outline btn-sm" href="{esc(practice['address']['mapsQueryUrl'])}" target="_blank" rel="noopener noreferrer">{esc(t["cta"]["directions"])} ↗</a>
          </div>

          <div>
            <iframe
              class="map-frame"
              title="{"Map showing ACS Cardiology at 729 N. Medical Center Drive West, Suite 221, Clovis, CA 93611" if lang == "en" else "Mapa de ACS Cardiology en Clovis, CA"}"
              src="{esc(practice['address']['mapsEmbedUrl'])}"
              loading="lazy"
              referrerpolicy="no-referrer-when-downgrade">
            </iframe>
          </div>
        </div>

        <div class="grid-2" style="margin-bottom:2.5rem;">
          <div class="card">
            <h3>{esc(cp["insuranceTitle"])}</h3>
            <p>{esc(loc(practice["insurance"]["summary"], lang))}</p>
            <p style="font-size:0.82rem;color:#7c5812;background:#fef8e8;padding:0.65rem 0.85rem;border-radius:6px;border:1px solid #ecd69c;margin-bottom:0;">{esc(loc(practice["insurance"]["placeholderNote"], lang))}</p>
          </div>
          <div class="card">
            <h3>{"What to Bring to Your Visit" if lang == "en" else "Qué Traer a su Primera Consulta"}</h3>
            <ul class="check-list" style="margin-bottom:0;">{first_visit}</ul>
          </div>
        </div>

        <div class="grid-2">
          <div class="card" style="background:var(--bg-sand);">
            <h3>{esc(loc(practice["compliance"]["privacyNotice"]["title"], lang))}</h3>
            <p style="font-size:0.9rem;margin-bottom:0;">{esc(loc(practice["compliance"]["privacyNotice"]["body"], lang))}</p>
          </div>
          <div class="card" style="background:var(--bg-sand);">
            <h3>{esc(loc(practice["compliance"]["goodFaithEstimate"]["title"], lang))}</h3>
            <p style="font-size:0.9rem;margin-bottom:0;">{esc(loc(practice["compliance"]["goodFaithEstimate"]["body"], lang))}</p>
          </div>
        </div>
      </div>
    </section>
    """


def write_page(route: str, lang: str, html_content: str) -> None:
    clean = route.strip("/")
    base = DIST_DIR if lang == "en" else DIST_DIR / "es"
    target = base / clean / "index.html" if clean else base / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html_content, encoding="utf-8")


def build_sitemap(site_url: str, routes: list[str]) -> str:
    today = date.today().isoformat()
    entries = []
    for route in routes:
        for lang in LANGS:
            loc_url = f"{site_url}{route_url(route, lang)}"
            en_url = f"{site_url}{route_url(route, 'en')}"
            es_url = f"{site_url}{route_url(route, 'es')}"
            entries.append(
                "  <url>\n"
                f"    <loc>{esc(loc_url)}</loc>\n"
                f"    <lastmod>{today}</lastmod>\n"
                f'    <xhtml:link rel="alternate" hreflang="en" href="{esc(en_url)}" />\n'
                f'    <xhtml:link rel="alternate" hreflang="es" href="{esc(es_url)}" />\n'
                "  </url>"
            )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )


def main() -> None:
    global BASE_PATH, NOINDEX
    parser = argparse.ArgumentParser(description="Build ACS Cardiology static site.")
    parser.add_argument("--base-path", default="", help="Optional URL subpath prefix, e.g. /acscardiology-website")
    parser.add_argument("--noindex", action="store_true", help="Emit noindex meta tags and Disallow robots.txt for staging previews")
    args = parser.parse_args()
    BASE_PATH = "/" + args.base_path.strip("/") if args.base_path.strip("/") else ""
    NOINDEX = args.noindex

    practice = load_json("practice.json")
    providers_data = load_json("providers.json")
    programs = load_json("programs.json")
    services = load_json("services.json")
    education = load_json("education.json")
    i18n = load_json("i18n.json")

    providers_by_id = {p["id"]: p for p in providers_data["providers"]}
    services_by_slug = {s["slug"]: s for s in services}

    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)
    (DIST_DIR / "assets" / "images").mkdir(parents=True, exist_ok=True)

    # Copy static assets & compute cache-busting hashes
    ASSET_HASHES.clear()
    css_dst = DIST_DIR / "assets" / "main.css"
    js_dst = DIST_DIR / "assets" / "site.js"
    fav_dst = DIST_DIR / "assets" / "favicon.svg"
    shutil.copy2(SRC_DIR / "styles" / "main.css", css_dst)
    shutil.copy2(SRC_DIR / "js" / "site.js", js_dst)
    shutil.copy2(SRC_DIR / "assets" / "favicon.svg", fav_dst)
    ASSET_HASHES["assets/main.css"] = file_hash(css_dst)
    ASSET_HASHES["assets/site.js"] = file_hash(js_dst)
    ASSET_HASHES["assets/favicon.svg"] = file_hash(fav_dst)
    images_src = SRC_DIR / "assets" / "images"
    if images_src.exists():
        for img_file in images_src.iterdir():
            if img_file.is_file() and img_file.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".svg"}:
                dst_img = DIST_DIR / "assets" / "images" / img_file.name
                shutil.copy2(img_file, dst_img)
                ASSET_HASHES[f"assets/images/{img_file.name}"] = file_hash(dst_img)

    all_routes: list[str] = [
        "",
        "team",
        "services",
        "education",
        "referring-providers",
        "referral-form",
        "contact",
    ]
    all_routes.extend(f"programs/{p['slug']}" for p in programs)
    all_routes.extend(f"services/{s['slug']}" for s in services)

    page_count = 0
    for lang in LANGS:
        t = i18n[lang]

        # Home
        write_page(
            "",
            lang,
            render_layout(
                lang=lang,
                route="",
                title=t["home"]["metaTitle"],
                description=t["home"]["metaDesc"],
                body_html=render_home(lang, practice, providers_data, programs, services, education, t),
                practice=practice,
                providers_data=providers_data,
                programs=programs,
                t=t,
                active_nav="home",
            ),
        )
        page_count += 1

        # Flagship Subspecialty Program pages
        for program in programs:
            route = f"programs/{program['slug']}"
            write_page(
                route,
                lang,
                render_layout(
                    lang=lang,
                    route=route,
                    title=f'{loc(program["title"], lang)} | {practice["shortName"]} — Clovis & Fresno, CA',
                    description=loc(program["shortDescription"], lang),
                    body_html=render_program_page(lang, program, practice, providers_by_id, services_by_slug, t),
                    practice=practice,
                    providers_data=providers_data,
                    programs=programs,
                    t=t,
                    active_nav="home",
                ),
            )
            page_count += 1

        # Team
        write_page(
            "team",
            lang,
            render_layout(
                lang=lang,
                route="team",
                title=t["teamPage"]["metaTitle"],
                description=t["teamPage"]["metaDesc"],
                body_html=render_team_page(lang, practice, providers_data, t),
                practice=practice,
                providers_data=providers_data,
                programs=programs,
                t=t,
                active_nav="team",
            ),
        )
        page_count += 1

        # Services hub
        write_page(
            "services",
            lang,
            render_layout(
                lang=lang,
                route="services",
                title=t["servicesPage"]["metaTitle"],
                description=t["servicesPage"]["metaDesc"],
                body_html=render_services_hub(lang, services, t),
                practice=practice,
                providers_data=providers_data,
                programs=programs,
                t=t,
                active_nav="services",
            ),
        )
        page_count += 1

        # Individual Service & Test Prep detail pages
        for service in services:
            route = f"services/{service['slug']}"
            write_page(
                route,
                lang,
                render_layout(
                    lang=lang,
                    route=route,
                    title=f'{loc(service["name"], lang)} | {practice["shortName"]}',
                    description=loc(service["shortSummary"], lang),
                    body_html=render_service_detail(lang, service, practice, t),
                    practice=practice,
                    providers_data=providers_data,
                    programs=programs,
                    t=t,
                    active_nav="services",
                ),
            )
            page_count += 1

        # Patient Education
        write_page(
            "education",
            lang,
            render_layout(
                lang=lang,
                route="education",
                title=t["educationPage"]["metaTitle"],
                description=t["educationPage"]["metaDesc"],
                body_html=render_education_page(lang, education, practice, t),
                practice=practice,
                providers_data=providers_data,
                programs=programs,
                t=t,
                active_nav="education",
            ),
        )
        page_count += 1

        # Referring Providers
        write_page(
            "referring-providers",
            lang,
            render_layout(
                lang=lang,
                route="referring-providers",
                title=t["referringPage"]["metaTitle"],
                description=t["referringPage"]["metaDesc"],
                body_html=render_referring_page(lang, practice, t),
                practice=practice,
                providers_data=providers_data,
                programs=programs,
                t=t,
                active_nav="referring",
            ),
        )
        page_count += 1

        # Printable Referral Form
        write_page(
            "referral-form",
            lang,
            render_layout(
                lang=lang,
                route="referral-form",
                title=t["referralForm"]["metaTitle"],
                description=t["referralForm"]["subtitle"],
                body_html=render_referral_form(lang, practice, t),
                practice=practice,
                providers_data=providers_data,
                programs=programs,
                t=t,
                active_nav="referring",
            ),
        )
        page_count += 1

        # Contact
        write_page(
            "contact",
            lang,
            render_layout(
                lang=lang,
                route="contact",
                title=t["contactPage"]["metaTitle"],
                description=t["contactPage"]["metaDesc"],
                body_html=render_contact_page(lang, practice, t),
                practice=practice,
                providers_data=providers_data,
                programs=programs,
                t=t,
                active_nav="contact",
            ),
        )
        page_count += 1

    # Branded 404
    not_found_body = f"""
    <section class="section">
      <div class="container-narrow" style="text-align:center;">
        <span class="eyebrow">404</span>
        <h1>Page Not Found</h1>
        <p class="lead" style="margin-inline:auto;">The page you requested may have moved as part of our new website. Use the links below or call our Clovis office at {esc(practice["contact"]["phoneDisplay"])}.</p>
        <div class="btn-group" style="justify-content:center;margin-top:1.5rem;">
          <a class="btn btn-primary" href="{route_url('', 'en')}">Return Home</a>
          <a class="btn btn-outline" href="{route_url('services', 'en')}">Services &amp; Test Prep</a>
          <a class="btn btn-outline" href="{route_url('contact', 'en')}">Contact &amp; MyChart</a>
        </div>
      </div>
    </section>
    """
    (DIST_DIR / "404.html").write_text(
        render_layout(
            lang="en",
            route="",
            title=f'Page Not Found | {practice["shortName"]}',
            description="Page not found on ACS Cardiology.",
            body_html=not_found_body,
            practice=practice,
            providers_data=providers_data,
            programs=programs,
            t=i18n["en"],
            active_nav="",
        ),
        encoding="utf-8",
    )

    # SEO files: robots.txt & sitemap.xml
    robots_body = (
        "User-agent: *\nDisallow: /\n"
        if NOINDEX
        else f"User-agent: *\nAllow: /\n\nSitemap: {practice['siteUrl']}/sitemap.xml\n"
    )
    (DIST_DIR / "robots.txt").write_text(robots_body, encoding="utf-8")
    (DIST_DIR / "sitemap.xml").write_text(
        build_sitemap(practice["siteUrl"], all_routes),
        encoding="utf-8",
    )

    print(f"Built {page_count} localized pages + 404.html + robots.txt + sitemap.xml into {DIST_DIR}")


if __name__ == "__main__":
    main()
