# Istoric

## 1.23.1

- `tb-gen-index`: dependențele plătite din suitele-frate nu se mai iau din worktree-uri vecine pe alte ramuri
  (#32). Rulat dintr-un `git worktree` (`~/Odoo/worktrees/<suită>-<ramură>`), generatorul lua ca frați toate
  folderele de acolo, în ordine alfabetică, și folosea prima potrivire: pe bitshop_marketplace 19.0,
  `deltatech_delivery` apărea cu link 18.0 și 50 € (din `bitshop_delivery-18.0-banner-refresh`), iar
  `deltatech_product_brand` lipsea. Acum frații se caută lângă checkout-ul principal al suitei
  (`git rev-parse --git-common-dir`), iar manifestele din altă serie Odoo decât modulul se ignoră.
  Lista de cross-sell nu era afectată: citește doar suita proprie.

## 1.23.0

- Hook nou `check-history-index`: pică dacă prima versiune din `readme/HISTORY.md` diferă de prima din tabul
  Versions al `static/description/index.html`. `tb-gen-index` rulează doar la cerere, așa că intrările noi din
  HISTORY.md ajungeau în commit fără pagina regenerată, iar Odoo Apps arăta istoricul vechi (pe 19.0, 113 module
  în 12 suite). Recunoaște ambele șabloane ale tabului (data în `<span>` sau direct în titlu); paginile fără tab
  Versions, scrise de mână, sunt sărite. Mesajul spune cum se regenerează pagina.

## 1.22.1

- `tb-gen-index`: pilula de găzduire din antet arată „Odoo Online • Odoo.sh • On-premise” și la modulele cu
  `"online": true` în `static/description/banner.json`. Modulele Online păstrează un `__init__.py` gol, iar
  `is_data_only` verifica doar lipsa lui, deci pagina lor arăta „Odoo.sh • On-premise”, deși bannerul spunea
  „Odoo Online”. Fără marcaj, regula veche (fără `__init__.py`) rămâne.

## 1.22.0

- `tb-gen-index`: la modulele cu tab Română, blocul de sub descriere (cererea de funcționalitate, statisticile,
  caseta de abonament, nota de acoperire și caseta de suport) intră la finalul fiecărui tab: în română în tabul
  Română, în limba paginii în celelalte. Pagina Apps nu are comutator de limbă, așa că tabul Română e acum
  integral în română (decizia lui Cozmin). Lista „More apps by Terrabit” rămâne o singură dată, sub taburi.
  Modulele fără tab Română rămân neschimbate.
- `build_footer(manifest, lang, scope_note)`: blocul de jos, separat din `gen_index`; `build_tabs` primește
  `footers` ({cheie tab: html}).
- Caseta de abonament: abonamentul include „the right to use” („dreptul de folosință”) pentru modulele
  Terrabit, „with no separate purchase” („fără o achiziție separată”), în loc de „gives you this module”:
  Terrabit nu dă modulul, ci dreptul de a-l folosi.

## 1.21.0

- `tb-gen-index`: iconițele din carduri stau pe un cerc mov Odoo (`#714B67`) cu glifă albă, de 34 px, în loc
  de pătratul verde pal; spațiul de 12 px până la text e scris inline, pentru că pe Apps `me-2` nu se aplica
  și textul se lipea de iconiță (varianta I, decizia lui Cozmin).
- `FEATURE_ICONS`: reguli noi, puse primele: export ↑ (`upload`), import ↓ (`download`), arhivă (`archive`),
  drepturi de acces (`lock`), conformitate și localizare (`balance-scale`), stoc (`cubes`); `exchange` rămâne
  doar pentru formate de fișier (XML, CSV, Excel, JSON).
- `feature_icon(text, recent)`: într-o grilă, un card nu ia iconița vecinului din stânga sau de deasupra dacă
  textul are altă potrivire în primele 60 de caractere. Textul se decodează (`html.unescape`) înainte de
  potrivire, ca diacriticele din tabul Română să fie recunoscute.
- Titlurile bold din descriere: ⚠️ rămâne doar la cele care spun ce NU face modulul; „Scope and
  Limitations” și „Limite” primesc busola 🧭, iar „What the module does” / „Ce face” primesc ✅ în loc de ✨.
- Caseta de abonament: „Included in the Terrabit support subscription” („Inclus în abonamentul de suport
  Terrabit”), adresată companiilor care au Terrabit ca partener de implementare Odoo, cu „fără cost
  suplimentar” în loc de „nu plătesc”, ca să nu contrazică prețul de pe pagină.
- Butonul „Terrabit support” din caseta de suport e alb cu text verde închis, pentru contrast mai bun.

## 1.20.0

- `tb-gen-index`: în cardul de statistici, nivelul de parteneriat nu mai e cuvântul „Silver”, ci logo-ul
  Odoo din brand assets (`odoo_logo.svg` de pe CDN-ul Odoo, neschimbat), aliniat cu cifra animată din
  cardul vecin; dedesubt, „Silver Partner” pe primul rând (`#5B899E`, culoarea insignei Odoo Silver) și
  „Implementation & Support” („Implementare și suport”). Logo-ul rămâne centrat și pe telefon, când
  cardul e mai îngust decât imaginea (decizia lui Cozmin).
- `STAT_ITEMS` primește a patra valoare: șablonul imaginii (`STAT_IMAGE`, `STAT_LOGO`).
- `tb-gen-index`: butonul din caseta de evaluare devine „★ Leave a rating ↓” („★ Lăsați o evaluare ↓”), în
  loc de „Rate this module ↓” („Evaluați modulul ↓”), ca să nu mai repete „modul” după titlul casetei.

## 1.19.2

- `tb-gen-index`: în caseta de evaluare de sub hero, textul e centrat, iar linkul „Evaluați modulul ↓”
  („Rate this module ↓”) devine o pilulă aurie (`#FBB945`, text `#4A3000`, cu ★), centrată sub text, ca
  să fie văzut de vizitator. La fel pe modulele gratuite și pe cele plătite (decizia lui Cozmin).

## 1.19.1

- `tb-gen-index`: în „Ce include prețul” („What the price includes”) dispare „Plătiți o singură dată”
  („You pay once”): nu prezentăm plata unică drept avantaj, pentru că modulele vin gratuit cu
  abonamentul de suport Terrabit.

## 1.19.0

- `tb-gen-index`: caseta abonamentului devine „Clienții cu suport Terrabit nu plătesc modulele”
  („Terrabit support customers don't pay for the modules”): titlu mare și bordură verde groasă,
  ca să nu se confunde cu cererea de rating; butonul rămâne doar în cardul de suport de dedesubt. Rămâne la final, înaintea notei „Ce acoperă prețul”. Textul
  leagă accesul gratuit la module de abonamentul de suport, nu de implementarea făcută de Terrabit,
  iar rândul „Doar licența modulului” din „Ce acoperă prețul” spune același lucru. Apare tot doar
  pe modulele cu preț.
- `tb-gen-index`: cardul de suport „Aveți nevoie de ajutor la implementare?” are textul aliniat la
  stânga și butonul „Suport Terrabit” în dreapta, pe ecranele late; pe telefon butonul trece sub text.
- `tb-gen-index`: casetă nouă „Vă lipsește o funcționalitate?” („Missing a feature?”), doar pe
  modulele cu preț, imediat după taburi, cu link „Lăsați un comentariu ↓” la comentariile paginii
  Apps (`#loempia-comments`): cererea se trimite înainte de achiziție; dacă e utilă și
  altor utilizatori o putem adăuga în modul, altfel facem ofertă de adaptare. Adaptarea nu mai e
  pomenită și în cardul de suport, care rămâne doar cu întrebările despre modul.
- `tb-gen-index`: cererea de evaluare de sub hero are în dreapta linkul „Evaluați modulul ↓” („Rate this
  module ↓”) către comentariile paginii Apps (`#loempia-comments`), pe modulele gratuite și pe cele plătite.
  În textele românești, „rating” devine „evaluare”.

## 1.18.0

- `tb-gen-index`: în cardul de statistici, numărul de module publicate devine imaginea animată
  `https://www.terrabit.ro/theme_terrabit/apps-count.svg` (140×44, `alt="800+"`, `loading="lazy"`).
  Odoo Apps elimină iframe-urile și scripturile, dar păstrează imaginile externe: verificat pe
  `deltatech_test_apps_description` (dhongu/test-apps-description), unde SVG-ul și GIF-ul de pe
  terrabit.ro apar, iar SVG-ul inline, iframe-ul și scriptul sunt eliminate. Cifra numără de la 0
  ca banda de cifre a site-ului și urmează numărătoarea zilnică a modulelor de pe Apps (rotunjită
  la sute), deci paginile nu se mai regenerează când trece de 900. Cardul „Silver” rămâne text.
  `STAT_ITEMS` primește a treia valoare: imaginea care înlocuiește cifra (sau `None`).

## 1.17.0

- `tb-gen-index` și `tb-gen-docs`: cardul cu numărul de module publicate de Terrabit și textul
  „Our 600+ apps” / „Cele peste 600 de aplicații” devin „800+” / „peste 800”: pe 24 noiembrie 2026
  Apps Store arăta 827 de module Terrabit (747 pe 19.0, 580 pe 20.0). Cifra se schimbă doar la
  o nouă sută depășită, ca `index.html` din suite să nu se rescrie la fiecare modul publicat.
  Paginile se regenerează la următorul `pre-commit run -a` din fiecare suită, după bump-ul de `rev`.

## 1.16.1

- `check-xss-patterns`: marcajul `xss-ok` se recunoaște fără diferență între majuscule și minuscule,
  ca `// Xss-ok: <motiv>` (forma produsă de ESLint `capitalized-comments --fix`) să treacă. Marcajul
  fără motiv rămâne eroare (XSS-OK-00). În JS, forma recomandată e `// Checked, xss-ok: <motiv>`.

## 1.16.0

- Hook nou `check-xss-patterns`: oprește tiparele XSS găsite la auditul după CVE-2026-130029
  (`Markup(f"...")`, `%` / `.format()` / `+` aplicate înainte de `Markup`, `Markup(json.dumps(...))`,
  câmpuri `Html` editabile cu `sanitize=False`, răspunsuri `text/html` fără `Content-Security-Policy`,
  `innerHTML` / `insertAdjacentHTML` / `$(...).html()` / `markup()` pe valori neliterale, iframe cu
  `allow-scripts allow-same-origin`; `t-raw` doar avertisment). Excepție pe linie:
  `# xss-ok: <motiv>` (motivul e obligatoriu).

## 1.15.0

- `tb-gen-index` și `tb-gen-docs`: filmul de prezentare de pe YouTube apare la finalul tabului **Overview**,
  după descriere (clientul citește întâi ce face modulul), ca miniatură cu buton „Watch on YouTube” (fără `<iframe>`). Sursa e cheia
  `"youtube"` din `static/description/banner.json`: `"ID"` (film în engleză) sau `{"en": "ID", "ro": "ID"}`.
  Pagina ia filmul în limba ei, altfel pe cel din altă limbă, cu limba notată în titlu („(in Romanian)”).
- `tb-gen-index` și `tb-gen-docs`: opțiunea `--cross-sell-from <fișier.json>` adaugă module-surori
  din alte repo-uri (lista `[{tech, name, category, summary}]`, sau `{"modules": [...]}`). Modulul
  curent se sare, iar `CROSS_SELL_COUNT` rămâne. Pentru repo-urile `l10n-*` cu un singur modul;
  lista comună e în `cross_sell/l10n_zip.json` (cele șapte `l10n_xx_zip`, fără `l10n-romania`).

## 1.14.1

- `tb-gen-readme` și `tb-gen-docs`: `README.rst` se generează și pentru modulele cu `installable: False`
  (pylint_odoo, C8112 `missing-readme`, cere README.rst la orice addon). Până acum astfel de module
  cereau o intrare în `exclude` la fiecare repo consumator. `index.html` (Apps Store) rămâne doar pentru
  modulele instalabile. Insignele (fișă, teste, licență) și restul README-ului nu depind de `installable`.

## 1.14.0

- `tb-gen-index` și `tb-gen-docs`: GIF-ul demo al modulului (`static/description/en/demo.gif`, făcut
  de `capture_gif` din `deltatech_doc_screenshots`) apare automat primul în tabul **Overview**,
  imediat sub titlul lui și înaintea textului descrierii. Pagina RO ia `demo.gif` (subtitrări în română), altfel
  `en/demo.gif`; pagina EN nu ia niciodată varianta RO. Fără GIF, pagina nu se schimbă.
- `tb-gen-docs` se declanșează și la modificarea unui `demo.gif`.

## 1.13.1

- `tb-gen-index` și `tb-gen-docs`: steagul UE din insigna „European Union” are 24×16 px (era 18×12),
  cu aliniere verticală potrivită textului insignei.

## 1.12.3

- `tb-gen-index` și `tb-gen-docs`: în **What the price includes**, modulul însuși e primul rând
  (eticheta „This module”, prețul lui sau „Free”), urmat de dependențele plătite, astfel încât
  rândurile se adună la totalul „Price on Odoo Apps”. Fraza de deasupra nu mai repetă prețurile.

## 1.12.2

- `tb-gen-index` și `tb-gen-docs`: secțiunea **What the price includes** (prețul cu dependențele
  plătite) stă deasupra taburilor, imediat sub cererea de rating, nu după conținutul lor. Pe
  modulele cu Overview lung ajungea la sfârșitul paginii, iar cumpărătorul vedea prețul total din
  antetul Apps fără explicația lui. Modulele fără dependențe plătite nu se schimbă.

## 1.12.1

- `tb-gen-index` și `tb-gen-docs`: insigna **Uniunea Europeană** din antet folosește steagul european ca SVG inline
  (reproducerea oficială în culori de pe european-union.europa.eu, 12 stele aurii pe albastru), în
  locul iconiței `fa-globe`.

## 1.12.0

- Hook nou `tb-gen-docs`: generează `README.rst` (ca `tb-gen-readme`) și
  `static/description/index.html` (ca `tb-gen-index`) într-o singură trecere pe modul, cu
  aceleași fragmente, manifest, statistici de teste și selecție de module pe `--files`. În
  `.pre-commit-config.yaml` rămâne `tb-test-stats` urmat de `tb-gen-docs`, fără alte
  ordini de ținut minte. Opțiunile README-ului (`--org-name`, `--repo-name`, `--branch`,
  `--no-roadmap`, `--update-digest`) și ale paginii (`--lang`, `--allow-ro`, `--scope-note`,
  `--no-cross-sell`, `--force`) se dau la fel ca la hook-urile separate; `--no-readme` /
  `--no-index` sar peste una dintre ele. Rezultatul e byte cu byte cel al hook-urilor
  separate, care rămân disponibile neschimbate.
- `tb_module_sources.py`: stratul comun (modulele instalabile, selecția pe fișiere, statisticile
  din `scripts/test_stats.json`, org/repo din remote), folosit de `tb-gen-readme` și `tb-gen-docs`.

## 1.11.1

- `tb-gen-readme`: verificarea docutils se face sub lacăt. Rulată din fire paralele, dădea
  erori false („Definition list ends without a blank line”, „skip from level 2 to 4”) pe
  module valide, deci rezultatul depindea de ordinea firelor.
- `tb-gen-readme`: titlurile din `DESCRIPTION.md` (care stă înaintea secțiunilor README-ului)
  nu mai sparg ierarhia: când README-ul nu trece de docutils, devin text îngroșat; titlurile
  cu linie de `===` / `---` dedesubt (setext) sunt recunoscute și normalizate ca cele cu `#`.
  Modulele cu titluri în DESCRIPTION (ex. `deltatech_delivery`, `deltatech_valuation_area`),
  care picau și la generatorul OCA, se generează acum corect.

## 1.11.0

- Hook nou `tb-gen-readme`: generează `README.rst` din fragmentele `readme/*.md` fără
  `oca-gen-addon-readme`, în același format (șablonul Terrabit: badge-uri, autori,
  contribuitori, changelog din `HISTORY.md`, footer), cu insignele „Fișă consultant” și
  „teste automate” incluse direct. Până acum generatorul OCA rescria README.rst și ștergea
  insignele puse de `tb-fisa-badge` / `tb-test-badge`, iar ordinea corectă exista doar într-un
  comentariu din `.pre-commit-config.yaml`. Rulează pe `--files` (doar modulele atinse; un
  `scripts/test_stats.json` schimbat le atinge pe toate) și, cu conversia pandoc în paralel,
  face toată suita bitshop (118 module) în ~4 s, față de ~60 s la generatorul OCA.
  Titlurile RST din fragmente se normalizează când docutils respinge README-ul („skip from
  level 2 to 4”), la fel și imaginile pandoc duplicate (`|image1|`) sau cu `_` la sfârșit de
  cuvânt în textul alternativ. `--no-roadmap` pentru suitele cu șablonul fără ROADMAP
  (bitshop, deltatech), `--update-digest` pentru a reînnoi digestul sursei (implicit se păstrează,
  ca `--keep-source-digest`). Doar pentru suitele Terrabit; suitele OCA rămân pe generatorul OCA.
- `tb_fisa_badge.fisa_badge` și `tb_test_badge.tests_badge` expun specificația insignei,
  refolosită de `tb-gen-readme`; hook-urile `tb-fisa-badge` și `tb-test-badge` rămân neschimbate.

## 1.10.0

- `tb-gen-index`: două insigne noi în antetul paginii Apps Store, cu aceleași reguli ca
  bannerul (skill-ul `banner-modul`): **limbile** livrate („EN · RO · DE · FR · IT · ES”),
  adică engleza plus fiecare `i18n/<limbă>.po` tradus cel puțin 90% (fără `fuzzy`), doar de la
  3 limbi în sus; **Uniunea Europeană** pentru modulele cu `"eu": true` în `banner.json`
  (aplică o regulă UE sau merg în mai multe țări europene).

## 1.9.0

- `tb-gen-index`: pagina Apps Store preia elementele paginilor bune din store
  (ex. eb_bill_integration): antet cu gradient verde (peste fundalul plin, păstrat ca rezervă),
  iconițe Font Awesome pe insignele din antet, pe taburi și pe cardurile de funcții (alese după
  cuvintele din text), titlurile `##` în fontul Caveat cu markerul verde al store-ului, eticheta
  tabului deasupra panoului și capturile singure în paragraf ca galerie numerotată, cu legenda
  din textul alternativ. Bara verde a titlurilor mici folosește `border-left-*`, pentru că
  store-ul taie `border-left` prescurtat.
- `tb_apps_preview.py` filtrează stilurile inline după whitelist-ul real al sanitizer-ului Odoo
  (`_Cleaner._style_whitelist`) și încarcă Font Awesome 4 și Caveat, ca pe store.

## 1.8.1

- `tb-gen-index`: numărul de module din pagina Apps Store (cardul cu cifra și textul despre
  aplicațiile Terrabit) devine „600+”, cât arată acum Apps Store pe 19.0, în loc de „350+”.

## 1.8.0

- `tb-gen-index`: la modulele fără cod Python (fără `__init__.py`), eticheta de găzduire din
  antetul paginii Apps Store devine „Odoo Online • Odoo.sh • On-premise”. Astfel de module se
  încarcă pe Odoo Online ca zip, din Apps > Import Module (`base_import_module`).

## 1.6.0

- `check-module-icon` pică, nu mai doar avertizează, la `icon.png` generic (rotițe dințate).
  Pică și dacă manifestul nu are cheia `images`, dacă lipsește `static/description/banner.json`
  sau dacă `main_screenshot.png` este bannerul comun „Deltatech – Shared base for the Deltatech
  suite”. Bannerul comun e recunoscut după hash-ul variantelor 18.0/19.0/20.0 și după bannerul
  modulului `deltatech` din același repo, pe care hook-ul local `check-module-images` al suitei
  îl copiază la modulele noi. Excepție: modulul `deltatech`. Iconița se desenează cu skill-ul
  `iconita-modul`, bannerul se generează cu `banner-modul`.

## 1.5.0

- `tb-odoo-lint`: regula O20-PY-06 (avertisment, doar pe 20.0) semnalează `base64.b64encode()`
  scris direct într-un câmp care arată a Binary (`image_*`, `*_file`, `*_attachment`, `*pdf*` ...).
  În Odoo 20 un câmp Binary nu mai primește bytes (`TypeError` din `fields_binary.convert_to_cache`);
  se scrie `BinaryBytes(continut)`, un text base64 cu `.decode()` sau, pe ir.attachment, `raw`.
  Pe câmpurile proprii care acceptă bytes (subclase Binary ca `LabelBinary`) se dezactivează pe
  linie cu `tb-lint: disable=O20-PY-06`. Preluată din regula L17 a
  [odoo-agent-pro-kit](https://github.com/infovpcs/odoo-agent-pro-kit) (Apache-2.0).

## 1.4.0

- Hook-ul `tb-odoo-lint`: API Odoo 19/20 eliminate sau redenumite, doar pe fișierele încărcate.
