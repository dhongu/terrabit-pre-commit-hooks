#!/usr/bin/env python3
"""
tb_gen_index.py — generează static/description/index.html DIRECT din fragmentele
readme/*.md + __manifest__.py, în stil Terrabit (v1, succesorul lui tb_skin_index.py).

Sursă unică: repo-ul dhongu/terrabit-pre-commit-hooks, hook-ul `tb-gen-index`. Suitele îl
folosesc cu `rev:` fixat; diferențele dintre suite sunt opțiuni de linie de comandă, puse
în `args:` din .pre-commit-config.yaml-ul suitei (--allow-ro, --lang, --scope-note).

De ce generare directă (nu skin peste docutils):
  tb_skin_index.py (v1–v5) post-procesa cu regex HTML-ul produs de oca-gen-addon-readme —
  fragil (TOC, shields, heading duplicat, secțiune RO…). Aici controlăm HTML-ul de la
  sursă: citim readme/DESCRIPTION.md, CONFIGURE.md, USAGE.md, HISTORY.md (+ INSTALL.md,
  CONTEXT.md), le randăm cu python-markdown și le așezăm în structura noastră.
  README.rst rămâne în continuare treaba lui oca-gen-addon-readme — nu ne atingem de el.

Reguli sanitizer Apps Store (moștenite din tb_skin_index v5, validate pe store real):
  - ȘTERGE <style> și <script>       → doar clase Bootstrap + stiluri inline;
  - ȘTERGE <svg> inline              → logo doar <img> sau wordmark text;
  - style inline trece prin whitelist-ul `_Cleaner._style_whitelist` din odoo/tools/mail.py:
    `background-image` (gradienți, url()) și `font-family` TREC; forma prescurtată
    `background:`, `gap`, `flex-basis`, `overflow`, `position` și variabilele `--*` NU.
    `border-left` (prescurtat) nu trece, longhand-urile `border-left-width/style/color` da.
    Gradientul stă mereu peste un `background-color` solid, rezerva pentru backend;
  - Font Awesome 4 (`fa fa-*`) și fontul Caveat sunt încărcate de store, iar markerele de
    titlu sunt SVG-urile store-ului (openerp_website/.../highlights/), ca pe paginile Odoo.
    (Văzut pe eb_bill_integration / echoBitz, 09.11.2026.)
  - PĂSTREAZĂ `class` și `data-bs-*` → clasele Bootstrap 5 sunt stilizate de bundle-ul
    frontend al store-ului, iar componentele declarative (nav-pills cu data-bs-toggle)
    sunt activate de bootstrap.bundle.js al store-ului — fără JS propriu.
    (Confirmat pe module live, ex. bom_excel_import / NextERP.)

Structura paginii (doar EN):
  HERO verde brand, pe un rând: icon.png | nume + summary (din banner.json, altfel din
  manifest) + badge-uri din manifest
  (versiune, categorie, găzduire, licență) | panou cu teste și bara de acoperire din
  scripts/test_stats.json (panoul lipsește la modulele fără teste)
  NAV-PILLS cu taburi: Overview / Presentation / Configuration / Usage / Română / Versions
    - Overview      = GIF-ul demo, primul sub titlu, dacă există (static/description/en/demo.gif;
                      pagina RO: demo.gif, altfel en/demo.gif; îl face `capture_gif` din
                      deltatech_doc_screenshots), apoi
                      DESCRIPTION.md (+ CONTEXT.md la final); listele de funcții cu
                      ≥3 itemi devin carduri Bootstrap cu bifă verde. La final, filmul YouTube (`"youtube"` din
                      banner.json: miniatură + link). Dacă modulul
                      depinde (oricât de indirect, în aceeași suită) de un modul cu
                      readme/FRAMEWORK_FEATURES.md, fragmentul acela se anexează aici
                      (ex. capacitățile comune ale conectoarelor deltatech_marketplace)
    - Presentation  = PRESENTATION.md (opțional): slide-uri exportate ca imagini în
                      static/description/, cu căile relative la index.html
                      (generate de scripts/tb_slides_render.py)
    - Configuration = INSTALL.md + CONFIGURE.md
    - Usage         = USAGE.md
    - Română        = DESCRIPTION.ro.md + CONFIGURE.ro.md + USAGE.ro.md (doar la modulele RO)
    - Versions      = HISTORY.md (limitat la ultimele MAX_HISTORY_VERSIONS versiuni)
    (taburile fără fragment sursă nu apar; cu un singur tab, nav-ul se omite)
  STATS Terrabit (3 carduri) + nota de acoperire a pretului (doar cu --scope-note)
  + bloc suport/CTA (mereu vizibile, sub taburi)
  CROSS-SELL „More apps by Terrabit" — carduri către module-surori din aceeași suită
    (aceeași categorie întâi, alfabetic), link spre apps.odoo.com

Textul primește `color` explicit (TB["body"] / TB["muted"]): store-ul Odoo Apps
randează descrierea pe fundal alb, iar culoarea moștenită de acolo ieșea gri-deschis
și greu lizibilă. Ambele nuanțe sunt alese pentru fundal deschis, iar wrapper-ul își
impune propriul `background-color:#ffffff` + reset de variabile Bootstrap (THEME_RESET):
în backendul Odoo aceeași descriere e randată în tema curentă, iar pe tema dark fundalul
moștenit e închis — fără fundal propriu, textul închis devine invizibil.
Verdele Terrabit DOAR ca `background-color`/bordură, niciodată singura sursă de
lizibilitate. Validare: tb_apps_preview.py din același repo (light + dark-sane).

Ieșirea e un FRAGMENT de body (fără <html>/<head>) — store-ul oricum despachetează,
iar tb_apps_preview.py îl îmbracă în shell-ul lui.

Suprascriere: scrie peste index.html DOAR dacă lipsește sau poartă un marcaj de
generator cunoscut (oca-gen-addon-readme / tb-skin / tb-gen). Un index.html scris
de mână e sărit (folosește --force ca să-l înlocuiești).

Utilizare (din rădăcina suitei):
    pre-commit run tb-gen-index --hook-stage manual       # toată suita
    tb-gen-index --addon-dir deltatech_delivery_status    # după `pip install` din repo-ul hook-urilor
    tb-gen-index --addon-dir X --no-cross-sell
    tb-gen-index --addons-dir . --allow-ro --scope-note   # l10n_ro_ent
"""

import argparse
import ast
import html as html_mod
import json
import logging
import os
import re
import subprocess
import sys

import markdown

_logger = logging.getLogger(__name__)

TB_MARKER = "<!-- tb-gen v1 -->"
KNOWN_MARKERS = ("oca-gen-addon-readme", "tb-skin v", "tb-gen v")

MAX_HISTORY_VERSIONS = 10
CROSS_SELL_COUNT = 8

# ---- Paletă & branding (un singur loc pentru toate modulele) ----
# Nuanțele oficiale din logo-ul Terrabit: #006F42 verde închis, #57B952 verde deschis.
TB = {
    "primary": "#006F42",
    "dark": "#00432a",
    "accent": "#57B952",
    "website": "https://www.terrabit.ro",
    # Apps Store: în descriere sunt permise doar linkuri mailto:, YouTube și resurse din
    # static/description/ — orice alt link extern e invalidat (vendor guidelines).
    "contact_url": "mailto:support@terrabit.ro",
    "company": "Terrabit Solutions SRL",
    "apps_author": "Terrabit",  # filtru author pe apps.odoo.com
    "body": "#212529",  # culoarea de corp, vezi BODY/MUTED mai jos
    "muted": "#3d4752",  # gri-inchis: ~9.5:1 pe alb, lizibil si la 11-12px
}

FONT = "'Segoe UI','Avenir Next','Helvetica Neue',Arial,sans-serif"

# Titlurile de secțiune: Caveat, fontul de mână al paginilor Odoo, încărcat de apps.odoo.com.
# În backend (Apps > modul) Caveat poate lipsi; rezerva Georgia rămâne lizibilă.
TITLE_FONT = "'Caveat',Georgia,'Times New Roman',serif"
# Markerul de sub ultimul cuvânt din titlu: SVG-ul store-ului, ca pe paginile Odoo. Fiind
# `background-image` pe un <span>, unde nu se încarcă imaginea titlul rămâne simplu.
MARKER_URL = "https://apps.odoo.com/openerp_website/static/src/img/highlights/green_highlight_03.svg"
MARKER_STYLE = (
    "display:inline-block;padding:0 6px;white-space:nowrap;"
    f"background-image:url({MARKER_URL});background-position:center 75%;"
    "background-repeat:no-repeat;background-size:100% 60%;"
)
PALE = "#DEF1DD"  # verdele pal al casetelor (rating, abonament, iconițe)

MD_EXTENSIONS = ["tables", "fenced_code", "sane_lists"]

# Capacități comune unei familii de module (ex. toate conectoarele marketplace: async prin
# queue_job, starea de sincronizare, Update Price Only...), scrise o singură dată în
# readme/FRAMEWORK_FEATURES.md al modulului de bază și anexate automat la Overview-ul
# oricărui modul care depinde de el — inclusiv la el însuși. Înainte, doar Shopify le
# documenta, de mână, și rămăsese deja o versiune în urmă până a apucat să iasă pe store.
FRAMEWORK_FRAGMENT = "FRAMEWORK_FEATURES.md"

# Badge-ul de teste din antet: `scripts/test_stats.json` al suitei, scris de
# tb-test-stats (teste numărate din cod, acoperire din Codecov). Fără fișier,
# badge-ul lipsește, deci suitele care nu-l produc rămân neschimbate. Acoperirea apare doar
# de la COVERAGE_MIN în sus; sub prag, badge-ul arată doar numărul de teste.
TEST_STATS = os.path.join("scripts", "test_stats.json")
COVERAGE_MIN = 70

# ----------------------------------------------------------------------------- #
# Stringurile vizibile ale paginii, pe limbi
#
# Conținutul taburilor vine din `readme/*.md` și are limba suitei; ce e generat aici
# (etichete de tab, stats, note, CTA) are nevoie de o limbă explicită, altfel pagina
# iese amestecată — corp românesc în ramă englezească. `--lang ro` e pentru suitele de
# localizare, unde publicul de pe Apps Store e românesc; restul suitelor rămân pe EN.
# ----------------------------------------------------------------------------- #

# Eticheta cardului de parteneriat: „Silver Partner” pe primul rând, în albastrul-gri al insignei
# Odoo Silver, apoi ce facem (implementare și suport).
SILVER_LABEL = '<span class="d-block fw-bold" style="color:#5B899E;">Silver Partner</span>%s'

I18N = {
    "en": {
        "tab_overview": "Overview",
        "tab_presentation": "Presentation",
        "tab_configure": "Configuration",
        "tab_usage": "Usage",
        "tab_versions": "Versions",
        "tab_romana": "Română",
        "stat_modules": "Modules published on Odoo Apps",
        "stat_partner": SILVER_LABEL % "Implementation &amp; Support",
        "scope_title": "What the price covers",
        "scope_licence": "<strong>The module licence only.</strong> Assistance, installation, "
        "configuration, data migration and training are not included and are quoted separately "
        "&mdash; except for Terrabit support customers, whose subscription covers them.",
        "scope_used": "<strong>These modules are not shelfware.</strong> We build and maintain them "
        "for our own Odoo implementations &mdash; they run in production at our customers, which is "
        "why they keep up with each Odoo release and with the changes ANAF publishes.",
        "scope_fit": "<strong>Romanian localisation needs fitting to your company.</strong> Chart of "
        "accounts, fiscal positions, journals and reporting practice differ from one company to the "
        "next, so a working setup is a configuration exercise, not just an install.",
        "support_title": "Need help getting started?",
        # ruperile de rând reproduc exact pagina generată înainte de unificare în suitele
        # EN, ca sincronizarea să nu rescrie sute de index.html doar pe spații
        # sub story_body, în același card: invitația la suport, urmată de buton
        "support_body": "Questions about this module? Write to us &mdash; the developers who build it will answer.",
        "feature_title": "Missing a feature?",
        "feature_body": "Tell us in a comment on this page before you buy. If it is useful to other users too, we can add it to the module; "
        "if it is specific to your company, we will quote the customisation.",
        "feature_cta": "Leave a comment &darr;",
        "support_cta": "Terrabit support &rarr;",
        # ruperile de rând reproduc pagina generată înainte, ca sincronizarea să nu rescrie
        # sute de index.html doar pe spații; titlul cardului e support_title
        "story_body": "Our 800+ apps on the Odoo Apps Store are used in Odoo implementations across Europe,\n"
        "     the Americas, Asia and Africa &mdash; by companies we have never even met. That is the\n"
        "     advantage of building modules that simply work.",
        "cross_title": "More apps by Terrabit",
        "cross_body": "Other modules from the same publisher, built to work together.",
        "cross_all": "All apps &rarr;",
        "deps_title": "What the price includes",
        "deps_intro_own": "Odoo Apps adds the paid modules this one needs to the same order, so the price shown "
        "at the top of this page is the total for all of them.",
        "deps_intro_free": "This module is free. The price shown at the top of this page is that of the paid "
        "modules it needs, which Odoo Apps adds to the same order.",
        "deps_auto": "It installs itself once these modules are present, so it is not charged separately.",
        "deps_free_price": "Free",
        "deps_own_row": "This module",
        "deps_total_row": "Price on Odoo Apps",
        "badge_hosting": "Odoo.sh &bull; On-premise",
        "badge_eu": "European Union",
        "badge_hosting_online": "Odoo Online &bull; Odoo.sh &bull; On-premise",
        "quality_test": "1 automated test",
        "quality_tests": "%(n)s automated tests",
        "quality_coverage": "%(p)s%% code coverage",
        "subscription_title": "Included in the Terrabit support subscription",
        "subscription_body": "If Terrabit is your Odoo implementation partner, your support subscription includes the "
        "right to use this module and every other Terrabit module, with no separate purchase. The modules are kept up "
        "to date with each new Odoo version and supported by the developers who build them.",
        "rating_cta": "Leave a rating &darr;",
        "rating_free_title": "Did this module help you?",
        "rating_free_body": "It is free, built and maintained by the Terrabit developers. If it saved you time, "
        "a rating on this page is the best way to say thanks &mdash; and it helps other Odoo users find it too. "
        "Thank you for your support!",
        "demo_alt": "Animated demo of the module",
        "video_title": "Watch the presentation",
        "video_body": "A short video that walks through the module, step by step.",
        "video_button": "Watch on YouTube",
        "video_lang": {"en": "", "ro": " (in Romanian)"},
        "rating_paid_title": "Happy with this module?",
        "rating_paid_body": "A rating on this page helps other Odoo users find it and tells our developers "
        "what works. Thank you!",
    },
    "ro": {
        "tab_overview": "Prezentare",
        "tab_presentation": "Slide-uri",
        "tab_configure": "Configurare",
        "tab_usage": "Utilizare",
        "tab_versions": "Istoric versiuni",
        "tab_romana": "Română",
        "stat_modules": "Module publicate pe Odoo Apps",
        "stat_partner": SILVER_LABEL % "Implementare &#537;i suport",
        "scope_title": "Ce acoper&#259; pre&#539;ul",
        "scope_licence": "<strong>Doar licen&#539;a modulului.</strong> Asisten&#539;a, instalarea, "
        "configurarea, migrarea datelor &#537;i instruirea nu sunt incluse &#537;i se "
        "contracteaz&#259; separat &mdash; cu excep&#539;ia clien&#539;ilor cu suport Terrabit, "
        "la care sunt incluse &#238;n abonament.",
        "scope_used": "<strong>Modulele nu stau pe raft.</strong> Le construim &#537;i le "
        "&#238;ntre&#539;inem pentru propriile noastre implement&#259;ri Odoo &mdash; ruleaz&#259; "
        "&#238;n produc&#539;ie la clien&#539;ii no&#537;tri, de aceea &#539;in pasul cu fiecare "
        "serie Odoo &#537;i cu structurile publicate de ANAF.",
        "scope_fit": "<strong>Localizarea rom&#226;neasc&#259; cere potrivire pe firm&#259;.</strong> "
        "Planul de conturi, pozi&#539;iile fiscale, jurnalele &#537;i practica de raportare difer&#259; "
        "de la o firm&#259; la alta, deci o instalare func&#539;ional&#259; e un exerci&#539;iu de "
        "configurare, nu doar o instalare de modul.",
        "support_title": "Ave&#539;i nevoie de ajutor la implementare?",
        "support_body": "Ave&#539;i &#238;ntreb&#259;ri despre modul? Scrie&#539;i-ne &mdash; v&#259; r&#259;spund "
        "programatorii care &#238;l dezvolt&#259;.",
        "feature_title": "V&#259; lipse&#537;te o func&#539;ionalitate?",
        "feature_body": "Spune&#539;i-ne &#238;ntr-un comentariu pe aceast&#259; pagin&#259;, &#238;nainte de "
        "achizi&#539;ie. Dac&#259; e util&#259; &#537;i altor utilizatori, "
        "o putem ad&#259;uga &#238;n modul; dac&#259; e specific&#259; firmei voastre, v&#259; facem o ofert&#259; "
        "de adaptare.",
        "feature_cta": "L&#259;sa&#539;i un comentariu &darr;",
        "support_cta": "Suport Terrabit &rarr;",
        "story_body": "Cele peste 800 de aplica&#539;ii ale noastre de pe Odoo Apps Store sunt "
        "folosite &#238;n implement&#259;ri Odoo din Europa, America, Asia &#537;i Africa &mdash; de "
        "companii pe care nu le-am cunoscut niciodat&#259;. Acesta e avantajul modulelor care pur &#537;i "
        "simplu func&#539;ioneaz&#259;.",
        "cross_title": "Alte aplica&#539;ii Terrabit",
        "cross_body": "Alte module de la acela&#537;i editor, construite s&#259; lucreze &#238;mpreun&#259;.",
        "cross_all": "Toate aplica&#539;iile &rarr;",
        "deps_title": "Ce include prețul",
        "deps_intro_own": "Odoo Apps adaugă în aceeași comandă modulele plătite de care are nevoie acesta, deci "
        "prețul din partea de sus a paginii e totalul pentru toate.",
        "deps_intro_free": "Modulul e gratuit. Prețul din partea de sus a paginii e al modulelor plătite de care "
        "are nevoie, pe care Odoo Apps le adaugă în aceeași comandă.",
        "deps_auto": "Se instalează singur când modulele de mai jos sunt prezente, deci nu se taxează separat.",
        "deps_free_price": "Gratuit",
        "deps_own_row": "Acest modul",
        "deps_total_row": "Preț pe Odoo Apps",
        "badge_hosting": "Odoo.sh &bull; Instalare local&#259; (on-premise)",
        "badge_eu": "Uniunea European&#259;",
        "badge_hosting_online": "Odoo Online &bull; Odoo.sh &bull; Instalare local&#259; (on-premise)",
        "quality_test": "1 test automat",
        "quality_tests": "%(n)s teste automate",
        "quality_coverage": "acoperire cod %(p)s%%",
        "subscription_title": "Inclus &#238;n abonamentul de suport Terrabit",
        "subscription_body": "Dac&#259; Terrabit este partenerul vostru de implementare Odoo, abonamentul de suport "
        "include dreptul de folosin&#539;&#259; pentru acest modul &#537;i pentru toate celelalte module Terrabit, "
        "f&#259;r&#259; o achizi&#539;ie separat&#259;. Modulele sunt actualizate la fiecare versiune nou&#259; de "
        "Odoo &#537;i sus&#539;inute de programatorii care le construiesc.",
        "rating_cta": "L&#259;sa&#539;i o evaluare &darr;",
        "rating_free_title": "V-a ajutat acest modul?",
        "rating_free_body": "E gratuit, construit &#537;i &#238;ntre&#539;inut de programatorii Terrabit. Dac&#259; v-a economisit timp, "
        "o evaluare pe aceast&#259; pagin&#259; e cel mai bun mod de a ne mul&#539;umi &mdash; &#537;i &#238;i ajut&#259; pe al&#539;i utilizatori Odoo s&#259; &#238;l g&#259;seasc&#259;. "
        "V&#259; mul&#539;umim pentru sprijin!",
        "demo_alt": "Demonstra&#539;ie animat&#259; a modulului",
        "video_title": "Vede&#539;i prezentarea",
        "video_body": "Un film scurt care prezint&#259; modulul, pas cu pas.",
        "video_button": "Vede&#539;i pe YouTube",
        "video_lang": {"en": " (&#238;n englez&#259;)", "ro": ""},
        "rating_paid_title": "Sunte&#539;i mul&#539;umit de acest modul?",
        "rating_paid_body": "O evaluare pe aceast&#259; pagin&#259; &#238;i ajut&#259; pe al&#539;i utilizatori Odoo s&#259; &#238;l g&#259;seasc&#259; &#537;i le arat&#259; "
        "programatorilor no&#537;tri ce func&#539;ioneaz&#259; bine. V&#259; mul&#539;umim!",
    },
}

# Fragmentele readme → taburi (ordinea = ordinea taburilor)
TABS = [
    ("overview", ("DESCRIPTION.md", "CONTEXT.md")),
    ("presentation", ("PRESENTATION.md",)),
    ("configure", ("INSTALL.md", "CONFIGURE.md")),
    ("usage", ("USAGE.md",)),
    # Traducerea în română (Cozmin și Dorin, 07.10.2026): doar pentru modulele cu aplicabilitate
    # în România, în fișiere separate *.ro.md, afișate într-un tab propriu. Textul în engleză
    # rămâne curat și primul, cum cere Apps Store.
    ("romana", ("DESCRIPTION.ro.md", "CONFIGURE.ro.md", "USAGE.ro.md")),
    ("versions", ("HISTORY.md",)),
]

# ----------------------------------------------------------------------------- #
# Fragmente HTML — LAYOUT/TEMĂ prin clase Bootstrap; brand-ul verde prin
# `background-color` inline (singurul care supraviețuiește sanitizarea).
# ----------------------------------------------------------------------------- #

# Culoarea de corp: store-ul Odoo Apps randează descrierea pe fundal alb, iar culoarea
# implicită moștenită acolo iese gri-deschis și ilizibilă la font-weight normal.
# Fixăm explicit corpul pe gri-închis (BODY) și textul secundar pe MUTED — ambele
# alese să rămână lizibile pe fundal deschis, nu pe dark (store-ul e doar light).
BODY = TB["body"]
MUTED = TB["muted"]

# `font-weight:400` e obligatoriu: store-ul pune descrierea într-un `.oe_styling_v8`
# care forțează `font-weight:300`. Moștenit, textul mic (cross-sell, stats, note) iese
# subțire și pare gri-decolorat, chiar dacă `color` inline e corect.
# Fundal propriu, explicit alb: în backendul Odoo (Apps > modul) descrierea e randată
# în interiorul temei curente. Pe tema dark, fundalul moștenit e închis, iar culorile
# de text de aici sunt fixate pe închis => text invizibil. Pagina își duce deci propriul
# fundal alb și își resetează variabilele Bootstrap moștenite (body/border/card/nav),
# ca să arate identic pe apps.odoo.com și în backend, light sau dark.
THEME_RESET = (
    "background-color:#ffffff;"
    f"--bs-body-color:{BODY};--bs-body-bg:#ffffff;--bs-emphasis-color:{BODY};"
    "--bs-border-color:#dee2e6;"
    "--bs-card-bg:#ffffff;--bs-card-color:" + BODY + ";--bs-card-border-color:#dee2e6;"
    f"--bs-link-color:{TB['primary']};--bs-link-hover-color:{TB['dark']};"
    f"--bs-nav-link-color:{BODY};--bs-nav-pills-link-active-bg:{TB['primary']};"
    "--bs-nav-pills-link-active-color:#ffffff;"
    "--bs-code-color:#b4266b;--bs-heading-color:" + BODY + ";"
)

WRAP_OPEN = (
    f'<div class="mx-auto px-3 py-3 rounded-4" style="max-width:1100px;font-family:{FONT};'
    f'color:{BODY};font-weight:400;{THEME_RESET}">'
)

# Antet pe un rând (varianta 5, aleasă 12.10.2026): iconița | nume, summary și insigne |
# panoul de calitate (teste + bara de acoperire). Rândul e `flex-wrap`: pe ecran îngust
# panoul coboară sub text. Fără media queries (sanitizer-ul taie <style>), deci panoul are
# fundal propriu în loc de bordură laterală, care ar rămâne agățată după wrap.
# Spațiile vin din margin, nu din `gap`: sanitizer-ul scoate `gap` și `flex-basis` din style
# (iconița se lipea de titlu). Lățimea de pornire a textului e `width` (= baza flex la
# flex-basis:auto); marginea dreaptă a textului dispare natural când panoul coboară.
# Fundalul: gradient verde Terrabit cu două halouri (ca hero-urile Odoo) peste
# `background-color` plin; unde gradientul nu se aplică, rămâne verdele plin de până acum.
HERO_BG = (
    "background-color:%(primary)s;"
    "background-image:radial-gradient(circle at 92%% 8%%, rgba(87,185,82,0.45), rgba(87,185,82,0) 38%%),"
    "radial-gradient(circle at 4%% 100%%, rgba(255,255,255,0.12), rgba(255,255,255,0) 32%%),"
    "linear-gradient(135deg, #007a49 0%%, #005c38 55%%, #00432a 100%%);"
)
HERO = """%(marker)s
<div class="rounded-4 shadow px-4 py-4 mt-2 mb-4" style="%(hero_bg)scolor:#ffffff;">
  <div class="d-flex flex-wrap align-items-center">
    %(icon)s
    <div class="flex-grow-1 my-2" style="width:320px;min-width:0;margin-right:24px;">
      <h1 class="fw-bold mb-2" style="color:#ffffff;font-size:36px;line-height:1.1;letter-spacing:-0.5px;border:none;">%(name)s</h1>
      %(summary)s
      <div>
        %(badges)s
      </div>
    </div>
    %(quality)s
  </div>
</div>
"""

HERO_ICON = (
    '<span class="d-inline-block rounded-4 p-2 flex-shrink-0 my-2" style="background-color:#ffffff;margin-right:24px;">'
    '<img src="icon.png" alt="%(name)s" style="width:80px;height:80px;border:none;"/></span>'
)

SUMMARY = '<p class="mb-3" style="font-size:18px;color:#cdeccf;line-height:1.45;">%s</p>'

# Insignele din antet, aliniate la stânga (me-2/mb-2, nu m-1). Conturul pe verdele
# primary ține albul lizibil (~6.4:1); versiunea Odoo e singura plină, alb cu text verde.
BADGE = (
    '<span class="d-inline-block rounded-pill fw-semibold me-2 mb-2"'
    ' style="border:1px solid #8fd1ad;color:#ffffff;padding:6px 14px;font-size:12px;">%(t)s</span>'
)
BADGE_ACCENT = (
    '<span class="d-inline-block rounded-pill fw-bold me-2 mb-2"'
    ' style="background-color:#ffffff;border:1px solid #ffffff;color:%(primary)s;padding:6px 14px;font-size:12px;">%(t)s</span>'
)
# Licența e informație secundară pentru cumpărător: contur punctat, ultima în rând.
BADGE_LICENSE = (
    '<span class="d-inline-block rounded-pill fw-semibold me-2 mb-2"'
    ' style="border:1px dashed #8fd1ad;color:#ffffff;padding:6px 14px;font-size:12px;">%(t)s</span>'
)

# Panoul de calitate din dreapta antetului: numărul de teste și, de la COVERAGE_MIN în sus,
# bara de acoperire. Bara e din două <div> cu `background-color` (singurul fundal care trece
# de sanitizer); lățimea plinului = procentul de acoperire.
QUALITY = """<div class="flex-shrink-0 rounded-3 px-3 py-3 my-2" style="width:240px;background-color:%(dark)s;">
      <div class="fw-semibold" style="font-size:15px;color:#ffffff;">&#10003; %(tests)s</div>
      %(coverage)s
    </div>"""
QUALITY_COVERAGE = """<div class="rounded-pill mt-2" style="height:8px;background-color:#2a6b4d;overflow:hidden;">
        <div class="rounded-pill" style="height:8px;width:%(p)s%%;background-color:%(accent)s;"></div>
      </div>
      <div class="mt-1" style="font-size:13px;color:#cdeccf;">%(label)s</div>"""

# Nav-pills: fără JS propriu — data-bs-toggle e activat de bootstrap.bundle.js al store-ului.
# pilula activă în verde Terrabit prin variabila CSS Bootstrap (inline, deci trece de
# sanitizer în emulator; dacă store-ul o taie totuși, fallback = albastrul BS implicit)
NAV_OPEN = (
    '<ul class="nav nav-pills justify-content-center mb-4 pb-3 border-bottom"'
    f' style="--bs-nav-pills-link-active-bg:{TB["primary"]};">'
)
NAV_ITEM = """  <li class="nav-item mx-1 mb-2">
    <a class="nav-link%(active)s fw-semibold rounded-pill border" id="tb-tab-%(key)s"
       data-bs-toggle="pill" data-bs-target="#tb-panel-%(key)s" href="#tb-panel-%(key)s"
       style="padding:10px 22px;">%(title)s</a>
  </li>"""
NAV_CLOSE = "</ul>"

# Panou: NU folosi clasa `text-body` — pe apps.odoo.com ea e definită ca
# `color: rgba(var(--body-color-rgb), 1) !important`, iar `--body-color` al store-ului
# e gri (#374151); fiind `!important`, bate și `color` inline de pe wrapper, deci
# textul iese gri, nu negru. Punem culoarea și greutatea inline pe panou
# (store-ul moștenește `--body-font-weight: 300`, care subțiază textul).
PANEL = """<div class="tab-pane fade%(active)s py-2" id="tb-panel-%(key)s" style="font-size:16px;line-height:1.65;color:%(body_color)s;font-weight:400;">
%(heading)s
%(body)s
</div>"""

# Stats + bloc suport: BRAND solid verde închis (theme-independent).
STATS = """
<div class="row text-center mt-4 mb-1 g-3">
  %(cards)s
</div>
"""
STAT_CARD = """<div class="col-md-%(col)s">
    <div class="border rounded-3 px-4 py-2 h-100">
      %(figure)s
      <div class="mt-2" style="font-size:0.9rem;color:%(muted)s;">%(small)s</div>
    </div>
  </div>"""
STAT_TEXT = """<div class="fw-bold" style="font-size:2.2rem;color:%(primary)s;line-height:1;">%(big)s</div>"""
# Cifra animată servită de terrabit.ro: Odoo Apps elimină iframe-urile și scripturile din
# pagină, dar păstrează imaginile externe (verificat pe deltatech_test_apps_description).
# SVG-ul numără de la 0 ca banda de cifre a site-ului și arată numărul curent de module,
# rotunjit la sute, din numărătoarea zilnică a site-ului: paginile nu se mai regenerează când
# cifra crește. `alt` păstrează cifra din STAT_ITEMS când imaginea nu se încarcă.
STAT_IMAGE = (
    '<img src="%(image)s" width="140" height="44" alt="%(big)s" loading="lazy"'
    ' style="display:block;margin:-4px auto;border:none;"/>'
)
APPS_COUNT_SVG = "https://www.terrabit.ro/theme_terrabit/apps-count.svg"
# Nivelul de parteneriat: logo-ul Odoo din brand assets (https://www.odoo.com/page/brand-assets),
# servit de CDN-ul Odoo, neschimbat (culorile oficiale, spațiu liber în jur, peste 20 px înălțime).
# SVG-ul are viewBox 919×495, cu desenul pe 621×196 la mijloc: la 160×86 desenul are 108×34 px, iar
# marginile negative (-25 px) lasă o cutie de 36 px, ca cifra animată din cardul vecin, deci textele
# de sub cele două carduri pornesc de la aceeași linie. Flexul centrează imaginea și când cardul e
# mai îngust decât ea (pe telefon).
ODOO_LOGO_SVG = "https://odoocdn.com/openerp_website/static/src/img/assets/svg/odoo_logo.svg"
STAT_LOGO = (
    '<div class="d-flex justify-content-center" style="margin:-25px 0;">'
    '<img src="%(image)s" width="160" height="86" alt="%(big)s" loading="lazy"'
    ' style="display:block;flex-shrink:0;border:none;"/></div>'
)
# Date factuale despre autor (numărul de module publicate și întreținute pe Apps, nivelul
# de parteneriat), nu promoții sau reclame în sensul vendor guidelines.
# (cifra sau textul alternativ, cheia etichetei, imaginea care o înlocuiește sau None, șablonul imaginii)
STAT_ITEMS = [
    ("800+", "stat_modules", APPS_COUNT_SVG, STAT_IMAGE),
    ("Odoo", "stat_partner", ODOO_LOGO_SVG, STAT_LOGO),
]

# Delimitarea comercială: ce acoperă prețul de pe Apps Store și ce nu. Blocul stă
# ÎNAINTE de CTA-ul de suport, ca cititorul să afle limita înainte de invitație.
# Ton informativ, nu defensiv — nu e disclaimer legal, licența OPL-1 rămâne sursa.
# Textul vorbește despre localizarea RO și ANAF, deci apare doar cu --scope-note
# (l10n_ro_ent); celelalte suite nu îl primesc.
SCOPE_NOTE = """
<section class="rounded-4 p-4 mt-4 mb-3 border">
  <h2 class="fw-bold mb-3" style="font-size:20px;border:none;color:%(body)s;">%(scope_title)s</h2>
  <ul class="mb-0 ps-4" style="color:%(body)s;line-height:1.7;font-size:15px;">
    <li>%(scope_licence)s</li>
    <li>%(scope_used)s</li>
    <li>%(scope_fit)s</li>
  </ul>
</section>
"""

# Abonamentul de suport Terrabit: companiile care au Terrabit ca partener de implementare Odoo
# (implementate de noi sau preluate de la alt implementator) au acces la portofoliul de module
# fără o achiziție separată. Textul spune „dreptul de folosință” (Cozmin, 04.12.2026): Terrabit nu dă
# modulul, ci dreptul de a-l folosi; „nu plătesc” ar fi contrazis prețul de pe pagină. Apare doar pe
# modulele cu preț, la final, înaintea notei de acoperire și a CTA-ului de suport. Bordura
# stângă groasă și titlul mare o separă vizual de caseta de rating (același verde pal).
SUBSCRIPTION = """
<div class="rounded-4 px-4 py-3 mt-4 mb-3" style="background-color:#ffffff;color:%(body)s;border:2px solid %(primary)s;border-left-width:10px;">
  <h2 class="fw-bold mb-2" style="color:%(primary)s;font-size:22px;letter-spacing:-0.2px;border:none;">&#10003; %(subscription_title)s</h2>
  <p class="mb-0" style="font-size:16px;line-height:1.55;">%(subscription_body)s</p>
</div>
"""

# Cererea de funcționalitate: pe modulele cu preț, imediat după taburi, unde cititorul tocmai a
# văzut ce face modulul. Casetă mică, pe un rând, fără iconiță, cu link la comentariile paginii
# Apps (#loempia-comments, ancora secțiunii „Please log in to comment”); adaptarea
# apare doar aici, nu și în cardul de suport.
FEATURE_REQUEST = """
<div class="d-md-flex align-items-center rounded-4 px-4 py-3 mt-4 mb-3 border" style="color:%(body)s;">
  <div class="flex-grow-1 me-md-3" style="font-size:16px;line-height:1.55;">
    <span class="fw-bold" style="color:%(primary)s;">%(feature_title)s</span> %(feature_body)s
  </div>
  <a href="#loempia-comments" class="d-inline-block mt-2 mt-md-0 flex-shrink-0 fw-bold text-decoration-none"
     style="color:%(primary)s;white-space:nowrap;">%(feature_cta)s</a>
</div>
"""

# Butonul: alb cu text verde închis (Cozmin, 04.12.2026: contrast mai bun decât pe verde pal);
# verdele accent cu text închis se pierdea vizual.
SUPPORT = """
<div class="d-md-flex align-items-center rounded-4 px-4 py-4 mt-4 mb-3" style="background-color:%(dark)s;color:#ffffff;">
  <div class="flex-grow-1 me-md-4">
    <h2 class="fw-bold mb-2" style="color:#ffffff;font-size:26px;letter-spacing:-0.3px;border:none;">%(support_title)s</h2>
    <p class="mb-2" style="color:#bfe3cc;line-height:1.6;font-size:16px;">
       %(story_body)s</p>
    <p class="mb-3 mb-md-0" style="color:#bfe3cc;line-height:1.6;font-size:16px;">
       %(support_body)s</p>
  </div>
  <a href="%(contact_url)s" target="_blank" rel="noopener"
     class="d-inline-block flex-shrink-0 fw-bold text-decoration-none rounded-3"
     style="background-color:#ffffff;color:%(dark)s;padding:14px 32px;font-size:15px;white-space:nowrap;">%(support_cta)s</a>
</div>
"""

# Cerere de rating, imediat sub hero. Vendor guidelines interzic doar alterarea
# artificială a clasamentului (stimulente, cumpărări proprii) — o rugăminte simplă, fără
# nimic la schimb, e în regulă. Textul diferă după cum modulul e gratuit sau plătit.
RATING = """
<div class="rounded-4 px-4 py-3 mb-4 d-flex flex-wrap align-items-center justify-content-between" style="background-color:#DEF1DD;color:%(body)s;gap:12px 24px;">
  <div class="text-start" style="font-size:16px;line-height:1.55;flex:1 1 420px;">
    <span style="font-size:22px;line-height:1;color:%(primary)s;vertical-align:-2px;">&#9733;</span>
    <span class="fw-bold" style="color:%(primary)s;">%(title)s</span> %(text)s
  </div>
  <a href="#loempia-comments" class="d-inline-block fw-bold text-decoration-none"
     style="background-color:#FBB945;color:#4A3000;padding:8px 20px;border-radius:999px;white-space:nowrap;box-shadow:0 2px 6px rgba(138,84,16,0.2);">&#9733; %(cta)s</a>
</div>
"""

CROSS_SELL_OPEN = """
<section class="rounded-4 p-4 mb-3 border">
  <h2 class="text-center fw-bold mb-1" style="color:%(body)s;font-size:24px;border:none;">%(cross_title)s</h2>
  <p class="text-center mb-4" style="color:%(muted)s;">%(cross_body)s
    <a href="https://apps.odoo.com/apps/browse?author=%(apps_author)s" target="_blank" rel="noopener"
       class="fw-semibold" style="color:%(primary)s;">%(cross_all)s</a></p>
  <div class="row g-3">
"""
CROSS_SELL_CARD = """    <div class="col-md-3 col-sm-6">
      <a href="https://apps.odoo.com/apps/modules/%(series)s/%(tech)s" target="_blank" rel="noopener"
         class="card h-100 text-decoration-none border" style="color:%(body)s;">
        <div class="card-body p-3">
          <div class="d-flex align-items-center mb-2">
            <span class="d-inline-block position-relative me-2 flex-shrink-0" style="width:40px;height:40px;">
              <span class="d-inline-block text-center fw-bold rounded"
                    style="width:40px;height:40px;line-height:40px;font-size:14px;color:#ffffff;background-color:%(primary)s;">%(initials)s</span>
              <img src="https://apps.odoocdn.com/apps/assets/%(series)s/%(tech)s/icon.png" alt="" loading="lazy"
                   class="position-absolute top-0 start-0 rounded" style="width:40px;height:40px;border:none;background-color:#ffffff;"/>
            </span>
            <span>
              <span class="d-block fw-semibold" style="font-size:16px;line-height:1.25;">%(name)s</span>
              <span class="d-block" style="font-size:13px;color:%(muted)s;">%(category)s</span>
            </span>
          </div>
          <p class="mb-0" style="font-size:15px;line-height:1.45;color:%(muted)s;">%(summary)s</p>
        </div>
      </a>
    </div>
"""
CROSS_SELL_CLOSE = "  </div>\n</section>\n"

# Prețul real al unui modul care atrage după el alte module cu preț din aceeași suită: pe Apps Store
# dependențele plătite intră automat în coș, deci cumpărătorul vede un total mai mare decât prețul
# modulului. Lista are iconiță, nume (link spre Apps), descriere și preț; apare doar dacă există
# cel puțin o dependență plătită, și pe module gratuite (punți auto_install). Stă deasupra taburilor,
# sub cererea de rating, ca prețul total să se vadă din primul ecran, nu după tot conținutul taburilor.
DEPS_OPEN = """
<section class="rounded-4 p-4 mt-0 mb-4 border">
  <h2 class="fw-bold mb-2" style="font-size:20px;border:none;color:%(body)s;">%(deps_title)s</h2>
  <p class="mb-3" style="color:%(body)s;line-height:1.6;font-size:15px;">%(intro)s</p>
"""
DEPS_ROW = """  <a href="https://apps.odoo.com/apps/modules/%(series)s/%(tech)s" target="_blank" rel="noopener"
     class="d-flex align-items-center text-decoration-none border rounded-3 p-3 mb-2" style="color:%(body)s;">
    <span class="d-inline-block position-relative me-3 flex-shrink-0" style="width:40px;height:40px;">
      <span class="d-inline-block text-center fw-bold rounded"
            style="width:40px;height:40px;line-height:40px;font-size:14px;color:#ffffff;background-color:%(primary)s;">%(initials)s</span>
      <img src="https://apps.odoocdn.com/apps/assets/%(series)s/%(tech)s/icon.png" alt="" loading="lazy"
           class="position-absolute top-0 start-0 rounded" style="width:40px;height:40px;border:none;background-color:#ffffff;"/>
    </span>
    <span class="flex-grow-1 me-3">
      <span class="d-block fw-semibold" style="font-size:16px;line-height:1.25;color:%(primary)s;">%(name)s</span>
      <span class="d-block" style="font-size:14px;line-height:1.4;color:%(muted)s;">%(summary)s</span>
    </span>
    <span class="fw-bold flex-shrink-0 text-end" style="font-size:16px;white-space:nowrap;">%(price)s</span>
  </a>
"""
# Primul rând: modulul însuși (fără link, e pagina curentă), cu eticheta „This module”, ca rândurile
# să se adune vizual la totalul de jos. La modulele gratuite prețul apare ca „free”.
DEPS_OWN_ROW = """  <div class="d-flex align-items-center border rounded-3 p-3 mb-2" style="color:%(body)s;background-color:#F6F8F7;">
    <span class="d-inline-block position-relative me-3 flex-shrink-0" style="width:40px;height:40px;">
      <span class="d-inline-block text-center fw-bold rounded"
            style="width:40px;height:40px;line-height:40px;font-size:14px;color:#ffffff;background-color:%(primary)s;">%(initials)s</span>
      <img src="https://apps.odoocdn.com/apps/assets/%(series)s/%(tech)s/icon.png" alt="" loading="lazy"
           class="position-absolute top-0 start-0 rounded" style="width:40px;height:40px;border:none;background-color:#ffffff;"/>
    </span>
    <span class="flex-grow-1 me-3">
      <span class="d-block text-uppercase fw-semibold" style="font-size:12px;letter-spacing:.06em;color:%(muted)s;">%(deps_own_row)s</span>
      <span class="d-block fw-semibold" style="font-size:16px;line-height:1.25;">%(name)s</span>
    </span>
    <span class="fw-bold flex-shrink-0 text-end" style="font-size:16px;white-space:nowrap;">%(price)s</span>
  </div>
"""
DEPS_TOTAL = """  <div class="d-flex justify-content-between px-3 pt-2" style="color:%(body)s;font-size:16px;">
    <span class="fw-semibold">%(deps_total_row)s</span><span class="fw-bold">%(total)s</span>
  </div>
"""
DEPS_CLOSE = "</section>\n"

# --- carduri de funcții (grilă Bootstrap responsivă), moștenite din tb_skin_index v5 --- #
# Casete compacte (Cozmin, 06.10.2026): 8px sus/jos și 16px lateral în casetă, 8px între casete,
# lista imbricată lipită de titlu; aceleași setări pentru toate grilele (Key Features, Benefits...).
UL_GRID = "list-unstyled row row-cols-1 row-cols-md-2 g-2 mt-1 mb-4"
CARD = "border rounded-3 px-3 py-2 h-100"
# Fiecare card primește o iconiță Font Awesome pe cerc mov Odoo, cu glifă albă (varianta I,
# Cozmin, 04.12.2026), aleasă după cuvintele din textul cardului (FEATURE_ICONS, vezi
# feature_icon); fără potrivire, bifa. Spațiul până la text e inline: pe Apps `me-2` nu se
# aplică și textul se lipea de iconiță.
CARD_ICON = "flex-shrink-0 text-center d-inline-block"
CARD_ICON_STYLE = (
    "background-color:#714B67;color:#ffffff;width:34px;height:34px;line-height:34px;font-size:16px;"
    "border-radius:50%;margin-right:12px;"
)
FEATURE_ICON_DEFAULT = "check"
FEATURE_ICONS = [
    # reguli specifice, înaintea celor generale: drepturi, arhivă, conformitate, export/import
    (r"\b(users? must|must be assigned|access rights|permission)", "lock"),
    (r"\b(kept in|archive|arhiv)", "archive"),
    (r"\b(requirement|complian|legisla|cerint|romanian (fiscal|legal|accounting)|locali[sz]ation\b|localizare)",
     "balance-scale"),
    (r"\b(stoc|stock)\b", "cubes"),
    (r"\b(export)", "upload"),
    (r"\b(import)", "download"),
    (r"\b(e-?factura|e-?invoic|ubl|cius|spv|anaf|e-?transport|saf-?t|d39\d|d300|d112)", "university"),
    (r"\b(vat|tva|tax|tax[ae]|fiscal)", "percent"),
    (r"\b(invoice|invoic|factur|bill)", "file-text-o"),
    (r"\b(employee|angajat|hr|salar|payroll|timesheet|pontaj)", "id-badge"),
    (r"\b(manufactur|product(ion)?\s+order|mrp|bom|product[ia]e|work ?order)", "industry"),
    (r"\b(payment|pay|plat|incas|cash|bank|banc)", "credit-card"),
    (r"\b(price|pricing|pret|discount|reducer|cost|margin|marj)", "tag"),
    (r"\b(stock|inventor|warehouse|depozit|gestiun|lot|serial|quant)", "cubes"),
    (r"\b(deliver|livrar|shipping|courier|curier|awb|transport|picking|transfer)", "truck"),
    (r"\b(purchase|achizit|vendor|supplier|furnizor)", "shopping-cart"),
    (r"\b(sales?\b|vanzar|orders?\b|comand|quotation|ofert)", "shopping-bag"),
    (r"\b(product|produs|variant|article|articol)", "cube"),
    (r"\b(customer|client|partner|partener|contact)", "users"),
    (r"\b(website|e-?commerce|shop|magazin|portal)", "globe"),
    (r"\b(report|raport|dashboard|analys|analiz|statistic|kpi|chart)", "bar-chart"),
    (r"\b(print|tipar|pdf|qweb|label|etichet)", "print"),
    (r"\b(excel|xlsx|csv|xml|json)", "exchange"),
    (r"\b(api|sync|sincron|connector|conector|integrat|webhook|marketplace)", "plug"),
    (r"\b(email|e-mail|mail|message|mesaj|notif|sms|whatsapp)", "envelope-o"),
    (r"\b(schedul|cron|automat|planific|recurr)", "clock-o"),
    (r"\b(date|calendar|deadline|termen|period)", "calendar"),
    (r"\b(secur|access|permission|rights?\b|drept|lock|password)", "lock"),
    (r"\b(company|compan|multi-company|firm)", "building-o"),
    (r"\b(account|contab|journal|jurnal|ledger|balance|bilan)", "book"),
    (r"\b(image|imagin|photo|picture|foto)", "picture-o"),
    (r"\b(document|attach|atasament|file|fisier)", "paperclip"),
    (r"\b(search|cauta|filter|filtr)", "search"),
    (r"\b(config|setting|setar|option|parametr)", "sliders"),
    (r"\b(log|history|istoric|audit|track|urmar)", "history"),
    (r"\b(fleet|flota|vehicle|vehicul|utilaj|car)\b", "car"),
    (r"\b(project|proiect|task|sarcin)", "tasks"),
    (r"\b(test|quality|calitat|check|verific|validat)", "check-square-o"),
    (r"\b(fast|speed|performan|rapid|optimi)", "bolt"),
]


# O alternativă la iconița vecinului contează doar dacă apare la începutul textului.
FEATURE_ICON_ALT_WINDOW = 60


def ranked_icons(html_text):
    """Iconițele potrivite cu textul unui card, ca (poziție, iconiță), de la cea mai devreme.

    Entitățile HTML (diacriticele din tabul Română) se decodează înainte de potrivire."""
    text = _norm(html_mod.unescape(html_text))
    hits = []
    for order, (pattern, icon) in enumerate(FEATURE_ICONS):
        m = re.search(pattern, text)
        if m:
            hits.append((m.start(), order, icon))
    return [(start, icon) for start, _order, icon in sorted(hits)]


def feature_icon(html_text, recent=()):
    """Iconița Font Awesome potrivită cu textul unui card (fără tag-uri, fără diacritice).

    Câștigă cuvântul-cheie care apare cel mai devreme în text — subiectul cardului stă de
    obicei la început („Additional vehicle data: ... serial number” → mașină, nu stoc); la
    egalitate, ordinea din FEATURE_ICONS. `recent` sunt iconițele vecinilor din grilă (cel din
    stânga și cel de deasupra): dacă textul are o altă potrivire în primele
    FEATURE_ICON_ALT_WINDOW caractere, o ia pe aceea, ca două carduri alăturate să nu arate la fel."""
    options = ranked_icons(html_text)
    if not options:
        return FEATURE_ICON_DEFAULT
    first = options[0][1]
    for start, icon in options:
        if icon not in recent and (start <= FEATURE_ICON_ALT_WINDOW or icon == first):
            return icon
    return first


def _card_icon(icon):
    return f'<span class="{CARD_ICON}" style="{CARD_ICON_STYLE}">{_fa(icon, "")}</span>'
SUB_UL = "ps-3 mt-1 mb-0"
SUB_LI = "small"


# ----------------------------------------------------------------------------- #
# Citire surse
# ----------------------------------------------------------------------------- #


def read_manifest(addon_dir):
    for fn in ("__manifest__.py", "__openerp__.py"):
        path = os.path.join(addon_dir, fn)
        if os.path.exists(path):
            with open(path, encoding="utf8") as f:
                return ast.literal_eval(f.read())
    return {}


def read_fragment(addon_dir, filename):
    path = os.path.join(addon_dir, "readme", filename)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf8") as f:
        return f.read().strip()


def _norm(text):
    table = str.maketrans("ăâîșşțţ", "aaisstt")
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).translate(table).lower().strip()


GENERIC_LEAD_HEADINGS = {"description", "overview", "descriere"}


def strip_title_heading(md_text, name):
    """Scoate heading-ul de deschidere din DESCRIPTION.md dacă repetă numele modulului
    (apare deja în hero) sau e generic („Description"/„Overview" — redundant sub titlul
    tabului Overview). Acoperă și forma setext (text subliniat cu --- / ===)."""
    m = re.match(r"\s*#{1,3}\s+(.+?)\s*\n", md_text) or re.match(r"\s*(\S[^\n]*?)\s*\n[-=]{3,}\s*\n", md_text)
    if m:
        text = _norm(m.group(1))
        if text == _norm(name) or text in GENERIC_LEAD_HEADINGS:
            return md_text[m.end() :].lstrip("\n")
    return md_text


def cap_history(md_text, max_versions=MAX_HISTORY_VERSIONS):
    """Păstrează doar primele `max_versions` secțiuni de versiune (## X.Y.Z...)."""
    headings = [m.start() for m in re.finditer(r"(?m)^##\s", md_text)]
    if len(headings) <= max_versions:
        return md_text
    kept = md_text[: headings[max_versions]].rstrip()
    return kept + "\n\n*Older releases are listed in the module's HISTORY file.*\n"


def _dependency_closure(name, addons_root, seen=None):
    """Modulul și dependențele lui din aceeași suită (tranzitiv, în ordine DFS)."""
    seen = seen if seen is not None else []
    if name in seen or not read_manifest(os.path.join(addons_root, name)):
        return seen
    seen.append(name)
    for dep in read_manifest(os.path.join(addons_root, name)).get("depends") or []:
        _dependency_closure(dep, addons_root, seen)
    return seen


def read_framework_features(addon_dir):
    """Fragmentele FRAMEWORK_FEATURES.md ale modulelor de care depinde acest modul
    (direct sau tranzitiv, ex. deltatech_marketplace_sale_stage -> ...sale ->
    ...marketplace), sau ale lui însuși."""
    addon_dir = os.path.normpath(addon_dir)
    addons_root = os.path.dirname(addon_dir) or "."
    chunks = []
    for name in _dependency_closure(os.path.basename(addon_dir), addons_root):
        chunk = read_fragment(os.path.join(addons_root, name), FRAMEWORK_FRAGMENT)
        if chunk:
            chunks.append(chunk)
    return "\n\n".join(chunks)


# ----------------------------------------------------------------------------- #
# Stilizare HTML randat din Markdown
# ----------------------------------------------------------------------------- #


# Bara verde din stânga titlurilor mici: longhand-uri, pentru că store-ul taie `border-left`
# prescurtat (bara nu apărea pe pagina publicată).
ACCENT_BAR = (
    "border:none;border-left-width:4px;border-left-style:solid;"
    f"border-left-color:{TB['accent']};padding-left:16px;"
)


def marker_title(inner):
    """Ultimul cuvânt al unui titlu simplu, pus pe markerul verde al store-ului."""
    if "<" in inner or not inner.strip():
        return inner
    head, _sep, last = inner.strip().rpartition(" ")
    marked = f'<span style="{MARKER_STYLE}">{last}</span>'
    return f"{head} {marked}" if head else marked


def section_title(inner, tag="h2", extra_class="mt-5 mb-3"):
    """Titlu de secțiune în stil Odoo: Caveat, verde, cu marker sub ultimul cuvânt."""
    style = (
        f"border:none;font-family:{TITLE_FONT};font-weight:700;color:{TB['primary']};"
        "font-size:36px;line-height:1.1;letter-spacing:0;"
    )
    return f'<{tag} class="{extra_class}" style="{style}">{marker_title(inner)}</{tag}>'


def style_headings(rendered):
    """h1/h2 → titluri de secțiune (Caveat + marker); h3/h4 → bară-accent verde."""
    sizes = {"h3": 19, "h4": 17}

    def repl(m):
        tag, inner = m.group(1).lower(), m.group(2)
        if tag in ("h1", "h2"):
            return section_title(inner, "h2")
        style = f"{ACCENT_BAR}font-size:{sizes[tag]}px;letter-spacing:-0.3px;line-height:1.2;"
        return f'<{tag} class="fw-bold mt-4 mb-3" style="{style}">{inner}</{tag}>'

    return re.sub(r"<(h[1-4])\b[^>]*>(.*?)</\1>", repl, rendered, flags=re.I | re.S)


def style_code(rendered):
    """Chip pentru <code> inline + bloc <pre> cu bordură theme-aware."""
    mono = "font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;"
    # blocurile <pre><code> întâi (ca să nu primească și chip-ul inline)
    rendered = re.sub(
        r"<pre\b[^>]*>",
        f'<pre class="border rounded-3 p-3 my-3" style="{mono}font-size:13px;overflow-x:auto;">',
        rendered,
    )
    parts = re.split(r"(<pre\b.*?</pre>)", rendered, flags=re.S)
    for i, part in enumerate(parts):
        if part.startswith("<pre"):
            continue
        parts[i] = re.sub(
            r"<code\b[^>]*>",
            f'<code class="border rounded px-2" style="{mono}font-size:13px;">',
            part,
        )
    return "".join(parts)


def style_tables(rendered):
    """Tabelele Markdown primesc clasele Bootstrap (theme-aware)."""
    return re.sub(r"<table\b[^>]*>", '<table class="table table-bordered" style="font-size:14px;">', rendered)


def style_lead_paragraph(rendered):
    """Primul paragraf al Overview-ului → lead mai mare (culoare moștenită)."""
    return re.sub(
        r"<p>",
        '<p class="mb-4" style="font-size:16px;line-height:1.65;max-width:780px;">',
        rendered,
        count=1,
    )


def _ul_end(rendered, start):
    depth = 0
    for m in re.finditer(r"<ul\b|</ul>", rendered[start:]):
        depth += 1 if m.group(0) != "</ul>" else -1
        if depth == 0:
            return start + m.end()
    return None


def _split_top_li(inner):
    items, depth, li_open = [], 0, None
    for m in re.finditer(r"<ul\b[^>]*>|</ul>|<li\b[^>]*>|</li>", inner):
        t = m.group(0)
        if t.startswith("<ul"):
            depth += 1
        elif t == "</ul>":
            depth -= 1
        elif t.startswith("<li") and depth == 0 and li_open is None:
            li_open = m.start()
        elif t == "</li>" and depth == 0 and li_open is not None:
            items.append((li_open, m.end()))
            li_open = None
    return items


def _style_sublists(content):
    content = re.sub(r"<ul\b[^>]*>", f'<ul class="{SUB_UL}">', content)
    content = re.sub(r"<li\b[^>]*>", f'<li class="{SUB_LI}">', content)
    return content


def _render_cards(inner, top):
    parts = []
    used = []
    for s, e in top:
        cm = re.match(r"<li\b[^>]*>(.*)</li>\s*$", inner[s:e], re.S)
        raw = cm.group(1) if cm else inner[s:e]
        # item „definiție": începe cu <strong>lead</strong>: detaliu
        dm = re.match(r"\s*<strong>(.*?)</strong>\s*:?\s*(.*)$", raw, re.S)
        if dm:
            lead = dm.group(1).strip()
            rest = _style_sublists(dm.group(2).strip())
            used.append(feature_icon(lead, recent=used[-2:]))
            parts.append(
                f'<li class="col"><div class="{CARD} d-flex align-items-start">{_card_icon(used[-1])}'
                f'<div><span class="fw-bold">{lead}</span><div>{rest}</div></div></div></li>'
            )
        else:
            content = _style_sublists(raw)
            used.append(feature_icon(content, recent=used[-2:]))
            parts.append(
                f'<li class="col"><div class="{CARD} d-flex align-items-start">{_card_icon(used[-1])}'
                f"<div>{content}</div></div></li>"
            )
    return "".join(parts)


def style_feature_lists(rendered):
    """Listele de nivel superior cu ≥3 itemi devin carduri Bootstrap (bifă verde /
    card-definiție pentru itemii cu lead bold). Listele scurte rămân plate."""
    repls = []
    pos = 0
    while True:
        m = re.search(r"<ul>", rendered[pos:])
        if not m:
            break
        start = pos + m.start()
        end = _ul_end(rendered, start)
        if end is None:
            break
        inner = rendered[start + len("<ul>") : end - len("</ul>")]
        top = _split_top_li(inner)
        if len(top) >= 3:
            repls.append((start, end, f'<ul class="{UL_GRID}">{_render_cards(inner, top)}</ul>'))
        pos = end
    for s, e, nb in reversed(repls):
        rendered = rendered[:s] + nb + rendered[e:]
    return rendered


def normalize_list_indent(md_text):
    """Readme-urile sunt scrise pentru GitHub (sub-liste la 2 spații), dar python-markdown
    cere 4 — altfel sub-punctele devin itemi de nivel superior (și carduri separate)."""
    return re.sub(r"(?m)^ {2,3}(?=(?:[-*+]|\d+\.) )", "    ", md_text)


# Triunghiul ⚠️ rămâne doar la titlurile care spun ce NU face modulul (Cozmin, 04.12.2026);
# la celelalte titluri bold („Scope and Limitations”, „Limite”) devine busola 🧭, mai neutră.
WARNING_HEADING_RE = re.compile(r"(<p><strong>)\s*\u26a0\ufe0f?\s*(.*?)(</strong></p>)", re.S)
WARNING_KEEP_RE = re.compile(r"\b(not|nu|don'?t|doesn'?t|cannot|won'?t)\b", re.I)
SCOPE_EMOJI = "\U0001f9ed"
# „What the module does” / „Ce face”: ✨ mic și galben se vedea greu; bifa verde ✅ face pereche
# clară cu ⚠️ de la „does NOT do” (Cozmin, 04.12.2026, varianta A).
DOES_HEADING_RE = re.compile(r"(<p><strong>)\s*\u2728\ufe0f?\s*(.*?)(</strong></p>)", re.S)
DOES_TITLE_RE = re.compile(r"\b(what the module does|what it does|ce face)\b")
DOES_EMOJI = "\u2705"


def soften_warning_headings(rendered):
    def warn(m):
        if WARNING_KEEP_RE.search(_norm(m.group(2))):
            return m.group(0)
        return f"{m.group(1)}{SCOPE_EMOJI} {m.group(2)}{m.group(3)}"

    def does(m):
        text = _norm(m.group(2))
        if not DOES_TITLE_RE.search(text) or WARNING_KEEP_RE.search(text):
            return m.group(0)
        return f"{m.group(1)}{DOES_EMOJI} {m.group(2)}{m.group(3)}"

    return DOES_HEADING_RE.sub(does, WARNING_HEADING_RE.sub(warn, rendered))


def render_markdown(md_text):
    return soften_warning_headings(markdown.markdown(normalize_list_indent(md_text), extensions=MD_EXTENSIONS))


# ----------------------------------------------------------------------------- #
# Construcția paginii
# ----------------------------------------------------------------------------- #


_TEST_STATS_CACHE = {}


def read_test_stats(addon_dir):
    """Intrarea modulului din test_stats.json al suitei (directorul părinte al modulului)."""
    path = os.path.join(os.path.dirname(os.path.abspath(addon_dir)), TEST_STATS)
    if path not in _TEST_STATS_CACHE:
        try:
            with open(path, encoding="utf8") as f:
                _TEST_STATS_CACHE[path] = json.load(f).get("addons", {})
        except (OSError, ValueError):
            _TEST_STATS_CACHE[path] = {}
    return _TEST_STATS_CACHE[path].get(os.path.basename(os.path.abspath(addon_dir)), {})


def build_quality(stats, lang="en"):
    """Panoul „✓ 26 automated tests” + bara „88% code coverage”; gol la modulele fără teste.

    Acoperirea (din Codecov) apare doar de la COVERAGE_MIN în sus; sub prag, panoul arată
    doar numărul de teste."""
    tests = stats.get("tests") or 0
    if not tests:
        return ""
    strings = I18N[lang]
    text = strings["quality_test"] if tests == 1 else strings["quality_tests"] % {"n": tests}
    coverage = stats.get("coverage")
    bar = ""
    if coverage is not None and coverage >= COVERAGE_MIN:
        p = int(coverage)
        bar = QUALITY_COVERAGE % dict(TB, p=p, label=strings["quality_coverage"] % {"p": p})
    return QUALITY % dict(TB, tests=text, coverage=bar)


def is_data_only(addon_dir):
    """Modul importabil pe Odoo Online (Apps > Import Module).

    Marcajul canonic e `"online": true` în `static/description/banner.json`: modulele Online
    păstrează un `__init__.py` gol (manifestoo le respinge altfel), pe care Import Module îl
    ignoră. Fără marcaj, rămâne regula veche: modul fără `__init__.py`.
    """
    banner = os.path.join(addon_dir, "static", "description", "banner.json")
    if os.path.isfile(banner):
        try:
            with open(banner, encoding="utf-8") as handle:
                if json.load(handle).get("online") is True:
                    return True
        except (OSError, ValueError, AttributeError):
            pass
    return not os.path.isfile(os.path.join(addon_dir, "__init__.py"))


def _fa(icon, style="margin-right:6px;"):
    """Iconiță Font Awesome 4 (încărcat de store și de backendul Odoo)."""
    return f'<span class="fa fa-{icon}" style="{style}" aria-hidden="true"></span>'


# Steagul european, reproducerea oficială în culori (EU-emblem_RGB.svg de pe
# european-union.europa.eu/principles-countries-history/symbols/european-flag_en): cele 12 stele.
EU_FLAG_STARS = (
    "141.53 46.86 147.51 42.5 153.5 46.86 151.22 39.8 157.3 35.44 149.8 35.44 147.51 28.29 145.22 35.44 137.73 35.44 143.8 39.8 141.53 46.86",
    "110.56 55.19 116.54 50.82 122.52 55.19 120.25 48.12 126.32 43.76 118.83 43.76 116.54 36.6 114.25 43.76 106.76 43.76 112.83 48.12 110.56 55.19",
    "93.88 59.31 91.59 66.47 84.1 66.47 90.18 70.83 87.9 77.9 93.88 73.53 99.87 77.9 97.59 70.83 103.66 66.47 96.18 66.47 93.88 59.31",
    "85.57 104.46 91.55 108.83 89.28 101.76 95.35 97.4 87.86 97.4 85.57 90.24 83.28 97.41 75.78 97.4 81.86 101.76 79.59 108.83 85.57 104.46",
    "96.18 128.42 93.88 121.26 91.59 128.43 84.1 128.42 90.18 132.79 87.9 139.85 93.88 135.47 99.87 139.85 97.59 132.79 103.66 128.42 96.18 128.42",
    "118.88 151.12 116.59 143.97 114.3 151.13 106.8 151.12 112.88 155.49 110.61 162.55 116.59 158.19 122.57 162.55 120.3 155.49 126.37 151.12 118.88 151.12",
    "149.81 159.35 147.52 152.19 145.23 159.36 137.73 159.35 143.81 163.72 141.53 170.78 147.52 166.41 153.5 170.78 151.22 163.72 157.3 159.35 149.81 159.35",
    "180.74 151.12 178.45 143.97 176.15 151.13 168.67 151.12 174.74 155.49 172.46 162.55 178.45 158.19 184.43 162.55 182.15 155.49 188.23 151.12 180.74 151.12",
    "203.45 128.42 201.15 121.26 198.86 128.43 191.37 128.42 197.45 132.79 195.17 139.85 201.15 135.47 207.14 139.85 204.86 132.79 210.93 128.42 203.45 128.42",
    "219.16 97.31 211.67 97.31 209.37 90.15 207.08 97.32 199.59 97.31 205.67 101.68 203.39 108.74 209.37 104.36 215.36 108.74 213.08 101.68 219.16 97.31",
    "195.17 77.8 201.15 73.44 207.14 77.8 204.86 70.74 210.93 66.38 203.45 66.38 201.15 59.22 198.86 66.39 191.37 66.38 197.45 70.74 195.17 77.8",
    "178.53 36.61 176.25 43.77 168.75 43.76 174.82 48.13 172.55 55.19 178.54 50.82 184.52 55.19 182.25 48.13 188.32 43.76 180.82 43.76 178.53 36.61",
)


def _eu_stars(style="margin-right:6px;"):
    """Steagul european ca SVG inline (nu depinde de fonturi), reproducerea oficială în culori."""
    stars = "".join(f'<polygon points="{pts}"/>' for pts in EU_FLAG_STARS)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 294.95 200.41" width="24" height="16" '
        f'role="img" aria-label="EU" style="vertical-align:-3px;{style}"><rect width="294.95" height="200.41" '
        f'fill="#fff"/><rect x="5.67" y="5.67" width="283.6" height="189.07" fill="#039"/>'
        f'<g fill="#fc0">{stars}</g></svg>'
    )


# Limbile din antet: aceeași regulă ca rândul de limbi din banner (skill-ul banner-modul), ca
# pagina și miniatura să spună același lucru. O limbă contează de la LANG_MIN_PCT tradus
# (fără `fuzzy`); insigna apare doar peste EN + RO, adică de la LANG_MIN_COUNT limbi.
LANG_ORDER = ["en", "ro", "de", "fr", "it", "es", "nl", "pl", "pt", "bg", "hu", "cs"]
LANG_MIN_PCT = 90.0
LANG_MIN_COUNT = 3
PO_ENTRY_RE = re.compile(
    r'^(#,[^\n]*\n)?(?:msgctxt [^\n]*\n(?:"[^\n]*"\n)*)?msgid ((?:"[^\n]*"\n)+)msgstr ((?:"[^\n]*"\n?)+)', re.M
)


def po_coverage(po_path):
    """Procentul de intrări traduse (fără antet și fără `fuzzy`) dintr-un fișier .po."""

    def unq(block):
        return "".join(re.findall(r'"(.*)"', block))

    with open(po_path, encoding="utf8", errors="ignore") as f:
        text = f.read() + "\n"
    total = done = 0
    for flags, msgid, msgstr in PO_ENTRY_RE.findall(text):
        if not unq(msgid):
            continue
        total += 1
        done += bool(unq(msgstr)) and "fuzzy" not in (flags or "")
    return 100.0 * done / total if total else 0.0


def shipped_languages(addon_dir):
    """Engleza (sursa) + fiecare i18n/<limbă>.po tradus cel puțin LANG_MIN_PCT, în ordinea LANG_ORDER."""
    langs = {"en"}
    i18n = os.path.join(addon_dir, "i18n")
    if os.path.isdir(i18n):
        for fn in os.listdir(i18n):
            if fn.endswith(".po") and po_coverage(os.path.join(i18n, fn)) >= LANG_MIN_PCT:
                langs.add(fn[:-3].split("_")[0].lower())
    return sorted(langs, key=lambda c: (LANG_ORDER.index(c) if c in LANG_ORDER else len(LANG_ORDER), c))


def is_eu(addon_dir):
    """`"eu": true` din banner.json: modulul aplică o regulă UE sau merge în mai multe țări
    europene (aceeași cheie ca steagul UE din banner). Citit indiferent de limba bannerului."""
    path = os.path.join(addon_dir, "static", "description", "banner.json")
    try:
        with open(path, encoding="utf8") as f:
            return json.load(f).get("eu") is True
    except (OSError, ValueError, AttributeError):
        return False


def build_badges(manifest, lang="en", data_only=False, languages=None, eu=False):
    items = []
    ver = str(manifest.get("version", ""))
    m = re.match(r"(\d+\.\d+)", ver)
    if m:
        items.append((BADGE_ACCENT, _fa("check-circle") + f"Odoo {m.group(1)}"))
    category = manifest.get("category")
    if category:
        items.append((BADGE, _fa("folder-open-o") + html_mod.escape(str(category))))
    if eu:
        items.append((BADGE, _eu_stars() + I18N[lang]["badge_eu"]))
    if languages and len(languages) >= LANG_MIN_COUNT:
        codes = " &middot; ".join(html_mod.escape(c.upper()) for c in languages)
        items.append((BADGE, _fa("language") + codes))
    # modulele terțe cu cod Python nu rulează pe Odoo Online (Apps FAQ): găzduirea e
    # Odoo.sh și on-premise. Excepție: modulele Online (`"online": true` în banner.json sau
    # fără `__init__.py`), care se încarcă pe Odoo Online prin Apps > Import Module (`base_import_module`).
    key = "badge_hosting_online" if data_only else "badge_hosting"
    items.append((BADGE, _fa("cloud") + I18N[lang][key]))
    license_ = manifest.get("license")
    if license_:
        items.append((BADGE_LICENSE, _fa("balance-scale") + html_mod.escape(str(license_))))
    return "\n        ".join(tmpl % dict(TB, t=t) for tmpl, t in items)


def read_banner(addon_dir, lang="en"):
    """Titlul și summary-ul din static/description/banner.json (sursa miniaturii din lista
    Apps), doar dacă banner-ul e în limba paginii; altfel {}."""
    path = os.path.join(addon_dir, "static", "description", "banner.json")
    try:
        with open(path, encoding="utf8") as f:
            banner = json.load(f)
    except (OSError, ValueError):
        return {}
    if banner.get("lang", "en") != lang:
        return {}
    return banner


def build_hero(addon_dir, manifest, lang="en"):
    # Titlul și summary-ul vin întâi din banner.json, ca antetul paginii să spună același
    # lucru ca miniatura pe care clientul tocmai a dat click (ex. „Alternative Product
    # Codes”, nu `name` = „Products Alternative” din manifest). Fără banner, manifestul.
    banner = read_banner(addon_dir, lang)
    name = html_mod.escape(banner.get("title") or manifest.get("name") or os.path.basename(os.path.abspath(addon_dir)))
    summary = html_mod.escape((banner.get("summary") or manifest.get("summary") or "").strip())
    icon = ""
    if os.path.exists(os.path.join(addon_dir, "static", "description", "icon.png")):
        icon = HERO_ICON % {"name": name}
    return HERO % dict(
        TB,
        hero_bg=HERO_BG % TB,
        marker=TB_MARKER,
        icon=icon,
        name=name,
        summary=(SUMMARY % summary) if summary else "",
        badges=build_badges(
            manifest,
            lang,
            data_only=is_data_only(addon_dir),
            languages=shipped_languages(addon_dir),
            eu=is_eu(addon_dir),
        ),
        quality=build_quality(read_test_stats(addon_dir), lang),
    )


# GIF-ul demo al modulului (generat de `capture_gif` din deltatech_doc_screenshots), primul în
# tabul Overview, imediat sub titlul lui, înaintea textului descrierii. Cale relativă la
# index.html; Apps Store o rescrie spre CDN ca pe celelalte imagini din static/description/.
DEMO = """
<div class="rounded-4 border shadow-sm p-2 mb-4" style="background-color:#f4f8f4;">
  <img class="img-fluid d-block mx-auto rounded-3" style="max-width:100%%;height:auto;" src="%(src)s" alt="%(alt)s" loading="lazy"/>
</div>
"""

#: GIF-ul demo per limba paginii, în ordinea preferinței; pagina EN nu ia varianta RO
#: (subtitrările ar fi în română), pagina RO ia varianta EN dacă lipsește cea RO
DEMO_GIF = {"en": ("en/demo.gif",), "ro": ("demo.gif", "en/demo.gif")}


def demo_gif(addon_dir, lang="en"):
    """Calea (relativă la index.html) a GIF-ului demo pentru limba paginii, sau None."""
    desc_dir = os.path.join(addon_dir, "static", "description")
    for rel in DEMO_GIF.get(lang, DEMO_GIF["en"]):
        if os.path.isfile(os.path.join(desc_dir, *rel.split("/"))):
            return rel
    return None


def build_demo(addon_dir, lang="en"):
    src = demo_gif(addon_dir, lang)
    if not src:
        return ""
    return DEMO % {"src": src, "alt": I18N[lang]["demo_alt"]}


# Filmul de prezentare de pe YouTube (`"youtube"` din banner.json), la finalul tabului Overview,
# după descriere: pe Apps, clientul citește întâi ce face modulul, apoi vede filmul. Miniatură + buton cu link, nu <iframe>: sanitizerul Apps Store nu
# garantează iframe-ul, iar o imagine cu link trece sigur. Miniatura 16:9 (maxresdefault) vine de la i.ytimg.com; filmele noastre sunt 1280×720, deci există.
VIDEO = """
<div class="rounded-4 border shadow-sm p-3 mb-4" style="background-color:#f4f8f4;">
  <div class="row align-items-center g-3">
    <div class="col-md-6">
      <a href="%(url)s" target="_blank" rel="noopener"><img class="img-fluid d-block rounded-3" style="max-width:100%%;height:auto;" src="https://i.ytimg.com/vi/%(id)s/maxresdefault.jpg" alt="%(title)s" loading="lazy"/></a>
    </div>
    <div class="col-md-6">
      <h3 class="h5 mb-2" style="color:%(body)s;">%(icon)s%(title)s%(lang_note)s</h3>
      <p class="mb-3" style="color:%(muted)s;">%(text)s</p>
      <a class="btn btn-lg" style="background-color:#ff0000;color:#ffffff;" href="%(url)s" target="_blank" rel="noopener">%(button_icon)s%(button)s</a>
    </div>
  </div>
</div>
"""

_YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def youtube_video(addon_dir, lang="en"):
    """(id, limba) filmului din banner.json pentru limba paginii, sau None.

    `"youtube": "ID"` e filmul în engleză; `"youtube": {"en": "ID", "ro": "ID"}` pe limbi.
    Pagina ia filmul în limba ei, altfel pe cel din altă limbă (cu nota limbii în titlu):
    la un film vorbit, spre deosebire de GIF-ul subtitrat, nota e suficientă."""
    path = os.path.join(addon_dir, "static", "description", "banner.json")
    try:
        with open(path, encoding="utf8") as f:
            value = json.load(f).get("youtube")
    except (OSError, ValueError, AttributeError):
        return None
    videos = {"en": value} if isinstance(value, str) else value if isinstance(value, dict) else {}
    videos = {k: v for k, v in videos.items() if isinstance(v, str) and _YOUTUBE_ID.match(v)}
    for key in [lang] + sorted(k for k in videos if k != lang):
        if key in videos:
            return videos[key], key
    return None


def build_video(addon_dir, lang="en"):
    found = youtube_video(addon_dir, lang)
    if not found:
        return ""
    vid, vlang = found
    strings = I18N[lang]
    return VIDEO % dict(
        TB,
        id=vid,
        url="https://www.youtube.com/watch?v=%s" % vid,
        icon=_fa("play-circle"),
        title=strings["video_title"],
        lang_note=strings["video_lang"].get(vlang, ""),
        text=strings["video_body"],
        button_icon=_fa("youtube-play"),
        button=strings["video_button"],
    )


def build_tab_sources(addon_dir, manifest, allow_ro=False, lang="en"):
    """Întoarce [(key, title, markdown)] doar pentru taburile cu fragment existent."""
    name = manifest.get("name") or ""
    tabs = []
    strings = I18N[lang]
    for key, files in TABS:
        title = strings[f"tab_{key}"]
        chunks = [read_fragment(addon_dir, fn) for fn in files]
        if key == "romana":
            # un singur tab în română, cu câte un subtitlu pentru fiecare fișier existent
            heads = ("Prezentare", "Configurare", "Utilizare")
            chunks = [f"### {h}\n\n{c}" if c else c for h, c in zip(heads, chunks, strict=False)]
        if key == "overview":
            chunks.append(read_framework_features(addon_dir))
        md_text = "\n\n".join(c for c in chunks if c)
        if not md_text:
            continue
        if key == "overview":
            md_text = strip_title_heading(md_text, name)
        if key == "versions":
            # pagina e implicit în EN — un HISTORY.md scris în română (diacritice) nu
            # urcă; excepție suitele cu prezentare intenționat RO (--allow-ro, ex.
            # l10n_ro_ent, unde publicul Apps Store e românesc)
            if not allow_ro and re.search(r"[ăâîșşțţĂÂÎȘŞȚŢ]", md_text):
                continue
            md_text = cap_history(md_text)
        tabs.append((key, title, md_text))
    return tabs


def style_images(rendered):
    """Imaginile (slide-urile din tabul Presentation) pe toată lățimea, cu ramă."""
    return re.sub(
        r"<img ",
        '<img class="img-fluid rounded-3 border shadow-sm d-block mx-auto" style="width:100%;height:auto;" ',
        rendered,
    )


def style_inline_images(rendered):
    """Capturile din celelalte taburi (Utilizare etc.): responsive, fără să depășească textul.

    Fără stil, Apps Store le afișează la dimensiunea intrinsecă, peste coloana de text.
    `max-width:100%` le păstrează la dimensiunea lor cât încap și le micșorează odată cu fereastra.
    """
    return re.sub(
        r"<img (?![^>]*\bstyle=)",
        '<img class="img-fluid d-block" style="max-width:100%;height:auto;" ',
        rendered,
    )


# Captură singură într-un paragraf → card numerotat cu legenda din textul alternativ
# (ca „Feature Deep Dive” de pe paginile bune din store). Capturile din mijlocul textului
# rămân pe style_inline_images.
FIGURE = """<div class="border rounded-4 shadow-sm my-4" style="background-color:#ffffff;">
  <div class="p-2 rounded-top-4" style="background-color:#f4f8f4;">
    <img class="img-fluid d-block mx-auto rounded-3" style="max-width:100%%;height:auto;" %(attrs)s/>
  </div>
  <div class="d-flex align-items-center px-3 py-2 border-top">
    <span class="flex-shrink-0 text-center fw-bold rounded-circle d-inline-block me-2"
          style="background-color:%(primary)s;color:#ffffff;width:26px;height:26px;line-height:26px;font-size:13px;">%(n)s</span>
    <span style="font-size:14px;line-height:1.4;color:%(muted)s;">%(caption)s</span>
  </div>
</div>"""


def style_gallery(rendered):
    """Capturile singure în paragraf devin carduri numerotate, în ordinea din tab."""
    counter = iter(range(1, 1000))

    def repl(m):
        attrs = m.group(1).strip().rstrip("/").strip()
        alt = re.search(r'\balt="([^"]*)"', attrs)
        caption = alt.group(1) if alt else ""
        return FIGURE % dict(TB, attrs=attrs, n=next(counter), caption=caption)

    return re.sub(r"<p>\s*<img\b([^>]*)>\s*</p>", repl, rendered)


def fix_image_paths(rendered):
    """Căile imaginilor relative la index.html, nu la rădăcina modulului.

    readme/*.md scrie `static/description/x.png`, corect pentru README.rst de pe GitHub.
    index.html stă chiar în static/description/, iar Apps Store rescrie spre CDN doar
    numele simple de fișier — cu prefixul, imaginea dă 404 pe pagina publicată.
    """
    return re.sub(r'(<img\b[^>]*?\bsrc=")(?:\.\./|\./)?static/description/', r"\1", rendered)


def build_panel_body(key, md_text):
    rendered = render_markdown(md_text)
    rendered = fix_image_paths(rendered)
    rendered = style_tables(rendered)
    rendered = style_code(rendered)
    if key == "presentation":
        rendered = style_images(rendered)
    else:
        rendered = style_gallery(rendered)
        rendered = style_inline_images(rendered)
    if key in ("overview", "romana"):
        rendered = style_feature_lists(rendered)
        rendered = style_lead_paragraph(rendered)
    rendered = style_headings(rendered)
    return rendered


TAB_ICONS = {
    "overview": "star",
    "presentation": "television",
    "configure": "cogs",
    "usage": "book",
    "romana": "language",
    "versions": "history",
}

# Eticheta mică de deasupra panoului („eyebrow”): numele tabului, cu iconiță, pe verde pal.
EYEBROW = (
    '<div class="mb-2"><span class="d-inline-block rounded-pill fw-bold text-uppercase"'
    f' style="background-color:{PALE};color:{TB["primary"]};padding:5px 14px;font-size:12px;'
    'letter-spacing:0.14em;">%(icon)s%(title)s</span></div>'
)


def build_tabs(tabs, demo="", video="", footers=None):
    """Taburile paginii; ``demo`` (blocul GIF-ului) intră primul în Overview, sub titlul lui,
    iar ``video`` (filmul YouTube) la finalul Overview, după descriere. ``footers`` ({cheie tab:
    html}, opțional) e blocul de jos al paginii, pus la finalul fiecărui tab în limba lui."""
    if not tabs:
        return ""
    panes = []
    for i, (key, title, md_text) in enumerate(tabs):
        heading = EYEBROW % {"icon": _fa(TAB_ICONS.get(key, "star")), "title": title}
        if key == "romana":
            # tabul se numește deja „Română”: titlul ar repeta numele tabului, iar
            # subtitlurile Prezentare / Configurare / Utilizare țin loc de titlu
            heading = ""
        body = build_panel_body(key, md_text)
        if key == "overview":
            body = demo + body + video
        if footers:
            body = body + "\n" + footers.get(key, footers["default"])
        panes.append(
            PANEL
            % {
                "active": " show active" if i == 0 else "",
                "key": key,
                "heading": heading,
                "body_color": BODY,
                "body": body,
            }
        )
    if len(tabs) == 1:
        return panes[0]
    nav = [NAV_OPEN]
    for i, (key, title, _md) in enumerate(tabs):
        icon = _fa(TAB_ICONS.get(key, "star"))
        nav.append(NAV_ITEM % {"active": " active" if i == 0 else "", "key": key, "title": icon + title})
    nav.append(NAV_CLOSE)
    return "\n".join(nav) + '\n<div class="tab-content">\n' + "\n".join(panes) + "\n</div>"


def _initials(name):
    words = re.findall(r"[A-Za-z0-9]+", name)
    words = [w for w in words if w.lower() not in ("deltatech", "terrabit")] or words
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return (words[0][:2] if words else "TB").upper()


def _truncate(text, limit=120):
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0] + "…"


def load_cross_sell_list(path):
    """Lista externă de module-surori (`--cross-sell-from`): [{tech, name, category, summary}, …].

    Acceptă și un obiect cu cheia `modules`. Intrările fără `tech` se ignoră.
    """
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    items = data.get("modules", []) if isinstance(data, dict) else data
    entries = []
    for it in items:
        tech = str(it.get("tech") or "").strip()
        if not tech:
            continue
        entries.append(
            (
                tech,
                {
                    "name": it.get("name") or tech,
                    "category": it.get("category") or "",
                    "summary": it.get("summary") or "",
                },
            )
        )
    return entries


def collect_siblings(addon_dir, external=()):
    """Modulele-surori: din aceeași suită și, dacă există, din lista externă.

    Aceeași categorie întâi, apoi restul, alfabetic. Modulul curent nu apare niciodată.
    """
    root = os.path.dirname(os.path.abspath(addon_dir)) or "."
    self_tech = os.path.basename(os.path.abspath(addon_dir))
    self_cat = str(read_manifest(addon_dir).get("category") or "")
    same_cat, others = [], []
    seen = {self_tech}
    for entry in sorted(os.listdir(root)):
        d = os.path.join(root, entry)
        if entry in seen or not os.path.isdir(d):
            continue
        manifest = read_manifest(d)
        if not manifest or manifest.get("installable") is False:
            continue
        seen.add(entry)
        item = (entry, manifest)
        (same_cat if str(manifest.get("category") or "") == self_cat else others).append(item)
    for tech, info in sorted(external, key=lambda x: x[0]):
        if tech in seen:
            continue
        seen.add(tech)
        (same_cat if info["category"] == self_cat else others).append((tech, info))
    return same_cat + others


def build_cross_sell(addon_dir, manifest, count=CROSS_SELL_COUNT, lang="en", external=()):
    ver = str(manifest.get("version", ""))
    m = re.match(r"(\d+\.\d+)", ver)
    series = m.group(1) if m else "19.0"
    cards = []
    for tech, sib in collect_siblings(addon_dir, external)[:count]:
        cards.append(
            CROSS_SELL_CARD
            % {
                **TB,
                "series": series,
                "tech": tech,
                "initials": _initials(sib.get("name") or tech),
                "name": html_mod.escape(sib.get("name") or tech),
                "category": html_mod.escape(str(sib.get("category") or "")),
                "summary": html_mod.escape(_truncate(sib.get("summary") or sib.get("name") or tech)),
            }
        )
    if not cards:
        return ""
    return (CROSS_SELL_OPEN % dict(TB, **I18N[lang])) + "".join(cards) + CROSS_SELL_CLOSE


def _series(manifest):
    m = re.match(r"(\d+\.\d+)", str(manifest.get("version", "")))
    return m.group(1) if m else "19.0"


def _money(amount, manifest):
    currency = str(manifest.get("currency") or "EUR")
    return f"{amount:g} &euro;" if currency == "EUR" else f"{amount:g} {html_mod.escape(currency)}"


def _git(*args, cwd):
    try:
        res = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return res.stdout.strip() if res.returncode == 0 else None


def _main_checkout(path):
    """Checkout-ul principal al repo-ului din care face parte `path` (și dintr-un `git worktree`).

    `git rev-parse --git-common-dir` dă directorul git comun; primul rând din `git worktree list`
    rulat pe el e checkout-ul principal (merge și la suite submodul, cu git-ul în `.git/modules/...`).
    None în afara unui repo git sau fără git.
    """
    common = _git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=path)
    if not common:
        return None
    listing = _git("--git-dir", common, "worktree", "list", "--porcelain", cwd=path) or ""
    for line in listing.splitlines():
        if line.startswith("worktree "):
            return os.path.abspath(line[len("worktree ") :])
    return os.path.dirname(common) if os.path.basename(common) == ".git" else None


def _sibling_suites(root):
    """Directoarele suitelor-frate ale suitei `root` (alte repo-uri Terrabit din același părinte).

    Când `root` e un `git worktree` (ex. `~/Odoo/worktrees/<suită>-<ramură>`), frații se caută lângă
    checkout-ul principal al suitei, nu printre worktree-urile vecine, care pot fi pe alte ramuri (#32).
    """
    root = os.path.abspath(root)
    main = _main_checkout(root)
    base = main if main and os.path.isdir(main) else root
    parent = os.path.dirname(base)
    skip = {root, base}
    return [
        os.path.join(parent, d)
        for d in sorted(os.listdir(parent))
        if os.path.join(parent, d) not in skip and os.path.isdir(os.path.join(parent, d))
    ]


def _odoo_series(manifest):
    """Seria Odoo din `version` (`19.0.1.0.0` → `19.0`); None dacă versiunea n-o are."""
    m = re.match(r"(\d+\.0)\.\d", str(manifest.get("version", "")))
    return m.group(1) if m else None


def _paid_closure(manifest, roots, found=None, series=None):
    """Dependențele din `manifest` (tranzitiv, DFS), căutate în `roots` (suita proprie prima, apoi frații).
    Întoarce {nume tehnic: manifest}; ce nu e găsit (Odoo core, OCA) nu intră. Cu `series`, manifestele
    din altă serie Odoo (ex. un frate pe 18.0 lângă un modul pe 19.0) se ignoră (#32)."""
    found = found if found is not None else {}
    for dep in manifest.get("depends") or []:
        if dep in found:
            continue
        dep_man = next(
            (
                m
                for m in (read_manifest(os.path.join(r, dep)) for r in roots)
                if m and (not series or _odoo_series(m) in (None, series))
            ),
            None,
        )
        if dep_man:
            found[dep] = dep_man
            _paid_closure(dep_man, roots, found, series)
    return found


def paid_dependencies(addon_dir):
    """Dependențele plătite (tranzitiv) din suita modulului și din celelalte suite Terrabit
    (repo-uri-frate), ca (nume tehnic, manifest). Pe Apps Store intră în coș toate."""
    addon_dir = os.path.abspath(addon_dir)
    root = os.path.dirname(addon_dir)
    roots = [root] + _sibling_suites(root)
    manifest = read_manifest(addon_dir)
    found = _paid_closure(manifest, roots, series=_odoo_series(manifest))
    return [(tech, man) for tech, man in found.items() if man.get("price")]


def build_dependencies(addon_dir, manifest, lang="en"):
    deps = paid_dependencies(addon_dir)
    if not deps:
        return ""
    strings = dict(TB, **I18N[lang])
    own = manifest.get("price") or 0
    total = own + sum(man["price"] for _tech, man in deps)
    values = {"own": _money(own, manifest), "total": _money(total, manifest)}
    intro = (strings["deps_intro_own"] if own else strings["deps_intro_free"]) % values
    if manifest.get("auto_install") and not own:
        intro += " " + strings["deps_auto"]
    own_tech = os.path.basename(os.path.abspath(addon_dir))
    rows = [
        DEPS_OWN_ROW
        % dict(
            strings,
            series=_series(manifest),
            tech=own_tech,
            initials=_initials(manifest.get("name") or own_tech),
            name=html_mod.escape(manifest.get("name") or own_tech),
            price=_money(own, manifest) if own else strings["deps_free_price"],
        )
    ]
    for tech, man in deps:
        rows.append(
            DEPS_ROW
            % dict(
                strings,
                series=_series(man),
                tech=tech,
                initials=_initials(man.get("name") or tech),
                name=html_mod.escape(man.get("name") or tech),
                summary=html_mod.escape(_truncate(man.get("summary") or man.get("name") or tech)),
                price=_money(man["price"], man),
            )
        )
    return (
        (DEPS_OPEN % dict(strings, intro=intro))
        + "".join(rows)
        + (DEPS_TOTAL % dict(strings, total=_money(total, manifest)))
        + DEPS_CLOSE
    )


def build_rating(manifest, lang="en"):
    strings = I18N[lang]
    kind = "paid" if manifest.get("price") else "free"
    return RATING % dict(
        TB, title=strings[f"rating_{kind}_title"], text=strings[f"rating_{kind}_body"], cta=strings["rating_cta"]
    )


def build_stats(lang="en"):
    if not STAT_ITEMS:
        return ""
    strings = I18N[lang]
    col = max(3, 12 // max(1, len(STAT_ITEMS)))
    cards = []
    for big, key, image, template in STAT_ITEMS:
        figure = (template % {"image": image, "big": big}) if image else (STAT_TEXT % dict(TB, big=big))
        cards.append(STAT_CARD % dict(TB, figure=figure, small=strings[key], col=col))
    cards = "\n  ".join(cards)
    return STATS % {"cards": cards}


def build_footer(manifest, lang="en", scope_note=False):
    """Blocul de sub descriere: cerere de funcționalitate, statistici, abonament, acoperirea prețului, suport."""
    strings = dict(TB, **I18N[lang])
    parts = [
        (FEATURE_REQUEST % strings) if manifest.get("price") else "",
        build_stats(lang),
        (SUBSCRIPTION % strings) if manifest.get("price") else "",
        (SCOPE_NOTE % strings) if scope_note else "",
        SUPPORT % strings,
    ]
    return "\n".join(p for p in parts if p)


def gen_index(addon_dir, cross_sell=True, allow_ro=False, lang="en", scope_note=False, external=()):
    manifest = read_manifest(addon_dir)
    tabs = build_tab_sources(addon_dir, manifest, allow_ro=allow_ro, lang=lang)
    footer = build_footer(manifest, lang, scope_note)
    # Apps Store nu are comutator de limbă: la modulele cu tab Română, blocul de jos intră în fiecare
    # tab, în română în tabul Română și în limba paginii în rest (Cozmin, 04.12.2026). Fără tab Română,
    # rămâne o singură dată, sub taburi.
    footers = None
    if len(tabs) > 1 and any(key == "romana" for key, _t, _m in tabs):
        footers = {"default": footer, "romana": build_footer(manifest, "ro", scope_note)}
    parts = [
        WRAP_OPEN,
        build_hero(addon_dir, manifest, lang),
        build_rating(manifest, lang),
        build_dependencies(addon_dir, manifest, lang),
        build_tabs(tabs, demo=build_demo(addon_dir, lang), video=build_video(addon_dir, lang), footers=footers),
        "" if footers else footer,
        build_cross_sell(addon_dir, manifest, lang=lang, external=external) if cross_sell else "",
        "</div>\n",
    ]
    return "\n".join(p for p in parts if p)


# ----------------------------------------------------------------------------- #
# CLI
# ----------------------------------------------------------------------------- #


def ascii_safe(text):
    """Transformă orice caracter non-ASCII în entitate HTML numerică.

    Store-ul Odoo Apps despachetează fragmentul și îl re-servește fără să respecte
    charset-ul nostru, așa că un em-dash sau o diacritică scrise ca UTF-8 brut ajung
    citite ca latin-1 și afișate mojibake (â€"). Entitățile numerice sunt imune.
    """
    return "".join(c if ord(c) < 128 else f"&#{ord(c)};" for c in text)


def may_overwrite(index_path):
    if not os.path.exists(index_path):
        return True
    with open(index_path, encoding="utf8") as f:
        existing = f.read()
    return any(marker in existing for marker in KNOWN_MARKERS)


def process(addon_dir, cross_sell=True, force=False, allow_ro=False, lang="en", scope_note=False, external=()):
    if not read_manifest(addon_dir):
        return False
    if not read_fragment(addon_dir, "DESCRIPTION.md"):
        _logger.info("[tb-gen] SKIP %s: fără readme/DESCRIPTION.md", addon_dir)
        return False
    desc_dir = os.path.join(addon_dir, "static", "description")
    index_path = os.path.join(desc_dir, "index.html")
    if not force and not may_overwrite(index_path):
        _logger.info("[tb-gen] SKIP %s: index.html manual (folosește --force)", index_path)
        return False
    # generează ÎNAINTE de a deschide fișierul — o eroare la generare nu trebuie
    # să lase un index.html trunchiat
    content = ascii_safe(
        gen_index(
            addon_dir, cross_sell=cross_sell, allow_ro=allow_ro, lang=lang, scope_note=scope_note, external=external
        )
    )
    os.makedirs(desc_dir, exist_ok=True)
    with open(index_path, "w", encoding="utf8") as f:
        f.write(content)
    _logger.info("[tb-gen] %s", index_path)
    return True


def find_addons(addons_dir):
    for entry in sorted(os.listdir(addons_dir)):
        d = os.path.join(addons_dir, entry)
        if os.path.isdir(d) and (
            os.path.exists(os.path.join(d, "__manifest__.py")) or os.path.exists(os.path.join(d, "__openerp__.py"))
        ):
            yield d


def main():
    ap = argparse.ArgumentParser(description="Generator index.html Apps Store (stil Terrabit) din readme/*.md")
    ap.add_argument("--addon-dir", action="append", default=[], help="un singur modul")
    ap.add_argument("--addons-dir", help="director cu mai multe module")
    ap.add_argument("--no-cross-sell", action="store_true", help="fără secțiunea de module-surori")
    ap.add_argument(
        "--cross-sell-from",
        metavar="FIȘIER.json",
        help="listă externă de module-surori [{tech, name, category, summary}], pentru repo-uri cu un singur modul",
    )
    ap.add_argument("--force", action="store_true", help="suprascrie și index.html scrise manual")
    ap.add_argument(
        "--allow-ro", action="store_true", help="suită cu prezentare în RO (nu omite HISTORY cu diacritice)"
    )
    ap.add_argument(
        "--lang",
        choices=sorted(I18N),
        default="en",
        help="limba textelor generate (taburi, stats, note, CTA); `ro` implică --allow-ro",
    )
    ap.add_argument(
        "--scope-note",
        action="store_true",
        help="adaugă nota „ce acoperă prețul” (text scris pentru localizarea RO, l10n_ro_ent)",
    )
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)

    external = load_cross_sell_list(args.cross_sell_from) if args.cross_sell_from else []
    targets = list(args.addon_dir)
    if args.addons_dir:
        targets += list(find_addons(args.addons_dir))
    if not targets:
        targets = list(find_addons("."))

    count = sum(
        1
        for d in targets
        if process(
            d,
            cross_sell=not args.no_cross_sell,
            force=args.force,
            # o pagină în RO include implicit HISTORY-ul scris în română: filtrul de
            # diacritice există ca să nu urce text RO pe o pagină EN, nu invers.
            allow_ro=args.allow_ro or args.lang == "ro",
            lang=args.lang,
            scope_note=args.scope_note,
            external=external,
        )
    )
    _logger.info("[tb-gen] gata: %s module generate.", count)


if __name__ == "__main__":
    main()
