#!/usr/bin/env python
"""Teste pentru tb_gen_index.py: eticheta de găzduire din antetul paginii Apps Store.

Rulează din rădăcina repo-ului de hook-uri:

    python3 -m unittest tests/test_tb_gen_index.py
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from terrabit_pre_commit_hooks import tb_gen_index  # noqa: E402

MANIFEST = {"version": "19.0.1.0.0", "category": "Tools", "license": "OPL-1"}


class TestHostingBadge(unittest.TestCase):
    def _addon(self, with_init):
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp))
        with open(os.path.join(tmp, "__manifest__.py"), "w", encoding="utf-8") as handle:
            handle.write(repr(MANIFEST))
        if with_init:
            open(os.path.join(tmp, "__init__.py"), "w", encoding="utf-8").close()
        return tmp

    def test_python_addon_is_not_online(self):
        addon = self._addon(with_init=True)
        self.assertFalse(tb_gen_index.is_data_only(addon))
        badges = tb_gen_index.build_badges(MANIFEST, "en", data_only=tb_gen_index.is_data_only(addon))
        self.assertIn("Odoo.sh &bull; On-premise", badges)
        self.assertNotIn("Odoo Online", badges)

    def test_data_only_addon_is_online(self):
        addon = self._addon(with_init=False)
        self.assertTrue(tb_gen_index.is_data_only(addon))
        for lang in ("en", "ro"):
            badges = tb_gen_index.build_badges(MANIFEST, lang, data_only=True)
            self.assertIn("Odoo Online &bull; Odoo.sh", badges)

    def _banner(self, addon, content):
        desc = os.path.join(addon, "static", "description")
        os.makedirs(desc)
        with open(os.path.join(desc, "banner.json"), "w", encoding="utf-8") as handle:
            handle.write(content)

    def test_online_marker_with_empty_init_is_online(self):
        addon = self._addon(with_init=True)
        self._banner(addon, '{"title": "X", "online": true}')
        self.assertTrue(tb_gen_index.is_data_only(addon))

    def test_banner_without_online_marker_keeps_init_rule(self):
        addon = self._addon(with_init=True)
        self._banner(addon, '{"title": "X"}')
        self.assertFalse(tb_gen_index.is_data_only(addon))

    def test_invalid_banner_json_keeps_init_rule(self):
        addon = self._addon(with_init=True)
        self._banner(addon, "{not json")
        self.assertFalse(tb_gen_index.is_data_only(addon))


class TestLanguageAndEuBadges(unittest.TestCase):
    """Insignele de limbi și UE din antet (aceleași reguli ca bannerul, 10.11.2026)."""

    def _addon(self, po_files=None, banner=None):
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp))
        os.makedirs(os.path.join(tmp, "i18n"))
        for lang, (done, total) in (po_files or {}).items():
            body = 'msgid ""\nmsgstr ""\n"Language: %s\\n"\n\n' % lang
            for i in range(total):
                body += 'msgid "Term %d"\nmsgstr "%s"\n\n' % (i, "T%d" % i if i < done else "")
            with open(os.path.join(tmp, "i18n", lang + ".po"), "w", encoding="utf-8") as handle:
                handle.write(body)
        if banner is not None:
            os.makedirs(os.path.join(tmp, "static", "description"))
            with open(os.path.join(tmp, "static", "description", "banner.json"), "w", encoding="utf-8") as handle:
                handle.write(banner)
        return tmp

    def test_only_languages_over_threshold(self):
        addon = self._addon({"ro": (10, 10), "de": (9, 10), "fr": (8, 10)})
        self.assertEqual(tb_gen_index.shipped_languages(addon), ["en", "ro", "de"])

    def test_fuzzy_does_not_count(self):
        addon = self._addon()
        with open(os.path.join(addon, "i18n", "it.po"), "w", encoding="utf-8") as handle:
            handle.write('msgid ""\nmsgstr ""\n\n#, fuzzy\nmsgid "A"\nmsgstr "B"\n\nmsgid "C"\nmsgstr "D"\n')
        self.assertEqual(tb_gen_index.po_coverage(os.path.join(addon, "i18n", "it.po")), 50.0)

    def test_language_badge_needs_three_languages(self):
        two = tb_gen_index.build_badges(MANIFEST, "en", languages=["en", "ro"])
        self.assertNotIn("fa-language", two)
        three = tb_gen_index.build_badges(MANIFEST, "en", languages=["en", "ro", "de"])
        self.assertIn("EN &middot; RO &middot; DE", three)

    def test_eu_badge_from_banner_json(self):
        self.assertTrue(tb_gen_index.is_eu(self._addon(banner='{"eu": true, "lang": "en"}')))
        self.assertFalse(tb_gen_index.is_eu(self._addon(banner='{"title": "X"}')))
        self.assertFalse(tb_gen_index.is_eu(self._addon()))
        self.assertIn("European Union", tb_gen_index.build_badges(MANIFEST, "en", eu=True))
        self.assertIn("Uniunea European&#259;", tb_gen_index.build_badges(MANIFEST, "ro", eu=True))
        self.assertNotIn("fa-globe", tb_gen_index.build_badges(MANIFEST, "en", eu=True))
        self.assertEqual(tb_gen_index.build_badges(MANIFEST, "en", eu=True).count("<polygon"), 12)
        self.assertIn('width="24" height="16"', tb_gen_index.build_badges(MANIFEST, "en", eu=True))
        self.assertNotIn("<svg", tb_gen_index.build_badges(MANIFEST, "en"))


class TestStoreDesign(unittest.TestCase):
    """Elementele preluate de pe paginile bune din store (09.11.2026)."""

    def test_feature_icon_earliest_keyword_wins(self):
        self.assertEqual(tb_gen_index.feature_icon("Additional vehicle data: serial number"), "car")
        self.assertEqual(tb_gen_index.feature_icon("Generate the <strong>e-Factura</strong> XML"), "university")
        self.assertEqual(tb_gen_index.feature_icon("Steps: ordered activities"), "check")

    def test_feature_icon_export_import_archive_lock(self):
        fi = tb_gen_index.feature_icon
        self.assertEqual(fi("Allows exporting data from Odoo to be imported into SAGA"), "upload")
        self.assertEqual(fi("Allows importing data from SAGA"), "download")
        self.assertEqual(fi("Every export is kept in SAGA Exports: the ZIP archive"), "upload")
        self.assertEqual(fi("For Odoo Community, users must be assigned to the group"), "lock")
        self.assertEqual(fi("Supports both XML and DBF formats"), "exchange")

    def test_feature_icon_avoids_neighbours(self):
        fi = tb_gen_index.feature_icon
        self.assertEqual(fi("Every export is kept in SAGA Exports: the ZIP archive", recent=["upload"]), "archive")
        # fără alternativă în primele caractere, păstrează iconița, chiar dacă o are vecinul
        self.assertEqual(fi("Taxes " + "x" * 80 + " invoice", recent=["percent"]), "percent")

    def test_feature_icon_decodes_romanian_entities(self):
        self.assertEqual(tb_gen_index.feature_icon("Respect&#259; cerin&#539;ele legale"), "balance-scale")

    def test_cards_use_odoo_purple_with_inline_gap(self):
        html = tb_gen_index.style_feature_lists(tb_gen_index.render_markdown("- Export A\n- Import B\n- Kept in C archive\n"))
        self.assertIn("background-color:#714B67;color:#ffffff", html)
        self.assertIn("margin-right:12px", html)
        self.assertNotIn("me-2", html)
        self.assertEqual(html.count("fa-upload"), 1)

    def test_warning_kept_only_on_does_not_headings(self):
        out = tb_gen_index.render_markdown(
            "**\u26a0\ufe0f Scope and Limitations**\n\n**\u26a0\ufe0f What the module does NOT do:**\n"
        )
        self.assertIn("\U0001f9ed Scope and Limitations", out)
        self.assertIn("\u26a0\ufe0f What the module does NOT do:", out)
        self.assertNotIn("\u26a0\ufe0f Scope", out)

    def test_does_heading_gets_green_check(self):
        out = tb_gen_index.render_markdown(
            "**\u2728 What the module does:**\n\n**\u2728 Ce face modulul:**\n\n**\u2728 Key Features**\n"
        )
        self.assertIn("\u2705 What the module does:", out)
        self.assertIn("\u2705 Ce face modulul:", out)
        self.assertIn("\u2728 Key Features", out)

    def test_subscription_and_support_button(self):
        en = tb_gen_index.I18N["en"]
        self.assertIn("Terrabit is your Odoo implementation partner", en["subscription_body"])
        self.assertIn("right to use", en["subscription_body"])
        self.assertIn("dreptul de folosin", tb_gen_index.I18N["ro"]["subscription_body"])
        self.assertNotIn("don't pay", en["subscription_title"])
        self.assertIn("background-color:#ffffff;color:%(dark)s", tb_gen_index.SUPPORT)

    def test_footer_in_each_tab_when_romanian_tab_exists(self):
        manifest = {"price": 10, "version": "20.0.1.0.0"}
        tabs = [("overview", "Overview", "Text"), ("romana", "Rom\u00e2n\u0103", "Text RO")]
        footers = {
            "default": tb_gen_index.build_footer(manifest, "en"),
            "romana": tb_gen_index.build_footer(manifest, "ro"),
        }
        html = tb_gen_index.build_tabs(tabs, footers=footers)
        overview, romana = html.split('id="tb-panel-romana"')
        self.assertIn("Included in the Terrabit support subscription", overview)
        self.assertNotIn("Inclus", overview)
        self.assertIn("Inclus &#238;n abonamentul de suport Terrabit", romana)
        self.assertIn("Suport Terrabit", romana)
        self.assertNotIn("Included in the Terrabit", romana)

    def test_marker_only_on_plain_titles(self):
        plain = tb_gen_index.marker_title("Key Features")
        self.assertTrue(plain.startswith("Key <span"))
        self.assertIn(tb_gen_index.MARKER_URL, plain)
        self.assertEqual(tb_gen_index.marker_title("Use <code>x</code>"), "Use <code>x</code>")

    def test_headings(self):
        out = tb_gen_index.style_headings("<h2>Key Features</h2><h3>Details</h3>")
        self.assertIn("Caveat", out)
        self.assertIn("border-left-width:4px", out)
        self.assertNotIn("border-left:", out)

    def test_gallery_numbers_lone_images(self):
        html = '<p><img alt="First" src="a.png" /></p><p>Text <img alt="x" src="i.png"/></p><p><img alt="Second" src="b.png"/></p>'
        out = tb_gen_index.style_gallery(html)
        self.assertIn(">1</span>", out)
        self.assertIn(">2</span>", out)
        self.assertIn("First", out)
        self.assertIn('<p>Text <img alt="x" src="i.png"/></p>', out)

    def test_hero_gradient_keeps_solid_fallback(self):
        bg = tb_gen_index.HERO_BG % tb_gen_index.TB
        self.assertTrue(bg.startswith("background-color:#006F42;background-image:"))
        self.assertNotIn("%%", bg)


class TestCrossSellList(unittest.TestCase):
    """`--cross-sell-from`: module-surori din alte repo-uri (repo-uri cu un singur modul)."""

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.self_dir = os.path.join(self.root, "l10n_de_zip")
        os.makedirs(self.self_dir)
        with open(os.path.join(self.self_dir, "__manifest__.py"), "w", encoding="utf-8") as fh:
            fh.write(repr({"name": "Germany", "version": "19.0.1.0.0", "category": "Localization"}))
        self.list_path = os.path.join(self.root, "list.json")
        with open(self.list_path, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "modules": [
                        {"tech": "l10n_de_zip", "name": "self", "category": "Localization"},
                        {"tech": "l10n_pl_zip", "name": "Poland", "category": "Localization", "summary": "PL"},
                        {"tech": "l10n_fr_zip", "name": "France", "category": "Localization", "summary": "FR"},
                        {"name": "fara tech"},
                    ]
                },
                fh,
            )

    def test_external_list_skips_self_and_empty_tech(self):
        ext = tb_gen_index.load_cross_sell_list(self.list_path)
        techs = [t for t, _ in tb_gen_index.collect_siblings(self.self_dir, ext)]
        self.assertEqual(techs, ["l10n_fr_zip", "l10n_pl_zip"])

    def test_cross_sell_only_with_list(self):
        manifest = tb_gen_index.read_manifest(self.self_dir)
        self.assertEqual(tb_gen_index.build_cross_sell(self.self_dir, manifest), "")
        ext = tb_gen_index.load_cross_sell_list(self.list_path)
        self.assertIn("l10n_pl_zip", tb_gen_index.build_cross_sell(self.self_dir, manifest, external=ext))


class TestDependenciesPosition(unittest.TestCase):
    """„What the price includes” stă deasupra taburilor, sub cererea de rating (1.12.2)."""

    def _suite(self, main_price=220):
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp))
        suite = os.path.join(tmp, "suite")
        for name, manifest in (
            ("tb_base", dict(MANIFEST, name="Base", price=10, currency="EUR")),
            ("tb_main", dict(MANIFEST, name="Main", price=main_price, currency="EUR", depends=["tb_base"])),
        ):
            os.makedirs(os.path.join(suite, name, "readme"))
            with open(os.path.join(suite, name, "__manifest__.py"), "w", encoding="utf-8") as handle:
                handle.write(repr(manifest))
            for fragment in ("DESCRIPTION.md", "USAGE.md"):
                with open(os.path.join(suite, name, "readme", fragment), "w", encoding="utf-8") as handle:
                    handle.write("Text.\n")
        return os.path.join(suite, "tb_main")

    def test_dependencies_above_tabs(self):
        html = tb_gen_index.gen_index(self._suite(), cross_sell=False)
        deps = html.index("What the price includes")
        self.assertLess(html.index("Happy with this module?"), deps)
        self.assertLess(deps, html.index('<ul class="nav nav-pills'))

    def test_module_is_first_row(self):
        """Modulul însuși e primul rând, ca rândurile să se adune la total (1.12.3)."""
        html = tb_gen_index.gen_index(self._suite(), cross_sell=False)
        own = html.index("This module")
        self.assertLess(own, html.index(">Base<"))
        self.assertIn("220 &euro;", html[own : html.index(">Base<")])
        self.assertIn("230 &euro;", html[html.index("Price on Odoo Apps") :])

    def test_free_module_row(self):
        html = tb_gen_index.gen_index(self._suite(main_price=0), cross_sell=False)
        own = html.index("This module")
        self.assertIn("Free", html[own : html.index(">Base<")])


class TestSiblingSuitesWorktree(unittest.TestCase):
    """Dependențele plătite nu se iau din worktree-uri vecine pe alte ramuri (#32)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp))

    def _module(self, path, **values):
        os.makedirs(path)
        with open(os.path.join(path, "__manifest__.py"), "w", encoding="utf-8") as handle:
            handle.write(repr(dict(MANIFEST, currency="EUR", **values)))

    def _git(self, *args, cwd):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=cwd,
            check=True,
            capture_output=True,
        )

    def _prices(self, addon_dir):
        return {tech: (man["price"], man["version"]) for tech, man in tb_gen_index.paid_dependencies(addon_dir)}

    def test_other_series_sibling_ignored(self):
        """Un frate pe 18.0, sortat înaintea celui pe 19.0, nu mai dă prețul și linkul."""
        parent = os.path.join(self.tmp, "worktrees")
        main = os.path.join(parent, "marketplace-19.0-fix", "tb_emag")
        self._module(main, name="eMAG", price=200, depends=["tb_delivery", "tb_brand"])
        self._module(
            os.path.join(parent, "delivery-18.0-banner-refresh", "tb_delivery"),
            name="Delivery",
            price=50,
            version="18.0.1.0.0",
        )
        self._module(os.path.join(parent, "delivery-19.0", "tb_delivery"), name="Delivery", price=100)
        self._module(
            os.path.join(parent, "brand-18.0-old", "tb_brand"), name="Brand", price=30, version="18.0.1.0.0"
        )
        self._module(os.path.join(parent, "brand-19.0", "tb_brand"), name="Brand", price=40)
        self.assertEqual(
            self._prices(main),
            {"tb_delivery": (100, "19.0.1.0.0"), "tb_brand": (40, "19.0.1.0.0")},
        )
        html = tb_gen_index.build_dependencies(main, tb_gen_index.read_manifest(main))
        self.assertIn("/apps/modules/19.0/tb_delivery", html)
        self.assertNotIn("/18.0/", html)

    def test_worktree_uses_main_checkout_siblings(self):
        """Din `~/Odoo/worktrees/<suită>-<ramură>`, frații se caută lângă checkout-ul principal."""
        addons = os.path.join(self.tmp, "odoo-addons")
        suite = os.path.join(addons, "marketplace")
        self._module(os.path.join(suite, "tb_emag"), name="eMAG", price=200, depends=["tb_delivery"])
        self._git("init", "-q", cwd=suite)
        self._git("add", "-A", cwd=suite)
        self._git("commit", "-q", "-m", "init", cwd=suite)
        self._module(os.path.join(addons, "delivery", "tb_delivery"), name="Delivery", price=100)
        worktrees = os.path.join(self.tmp, "worktrees")
        os.makedirs(worktrees)
        # un worktree vechi, aceeași serie, sortat înaintea suitei: nu trebuie să conteze
        self._module(os.path.join(worktrees, "a-delivery-19.0-stale", "tb_delivery"), name="Delivery", price=70)
        wt = os.path.join(worktrees, "marketplace-19.0-fix")
        self._git("worktree", "add", "-q", wt, cwd=suite)
        self.assertEqual(self._prices(os.path.join(wt, "tb_emag")), {"tb_delivery": (100, "19.0.1.0.0")})


class TestDemoGif(unittest.TestCase):
    """GIF-ul demo (`capture_gif`) apare primul în tabul Overview, sub titlul lui (1.14.0)."""

    def _addon(self, gifs=()):
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp))
        os.makedirs(os.path.join(tmp, "readme"))
        with open(os.path.join(tmp, "__manifest__.py"), "w", encoding="utf-8") as handle:
            handle.write(repr(dict(MANIFEST, name="Demo", price=20, currency="EUR")))
        with open(os.path.join(tmp, "readme", "DESCRIPTION.md"), "w", encoding="utf-8") as handle:
            handle.write("Description text.\n")
        with open(os.path.join(tmp, "readme", "USAGE.md"), "w", encoding="utf-8") as handle:
            handle.write("Usage text.\n")
        for rel in gifs:
            path = os.path.join(tmp, "static", "description", *rel.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "wb").close()
        return tmp

    def test_gif_first_in_overview(self):
        html = tb_gen_index.gen_index(self._addon(["en/demo.gif"]), cross_sell=False)
        gif = html.index('src="en/demo.gif"')
        self.assertLess(html.index("Happy with this module?"), gif)
        self.assertLess(html.index('id="tb-panel-overview"'), gif)
        self.assertLess(gif, html.index("Description text."))
        self.assertLess(gif, html.index('id="tb-panel-usage"'))
        self.assertEqual(html.count("demo.gif"), 1)

    def test_no_gif_no_block(self):
        html = tb_gen_index.gen_index(self._addon(), cross_sell=False)
        self.assertNotIn("demo.gif", html)

    def test_english_page_ignores_romanian_gif(self):
        html = tb_gen_index.gen_index(self._addon(["demo.gif"]), cross_sell=False)
        self.assertNotIn("demo.gif", html)

    def test_romanian_page_prefers_romanian_gif(self):
        addon = self._addon(["demo.gif", "en/demo.gif"])
        self.assertEqual(tb_gen_index.demo_gif(addon, "ro"), "demo.gif")
        self.assertEqual(tb_gen_index.demo_gif(self._addon(["en/demo.gif"]), "ro"), "en/demo.gif")


class TestYoutubeVideo(unittest.TestCase):
    """Filmul YouTube din banner.json apare la finalul Overview, după GIF și descriere."""

    def _addon(self, youtube=None, gif=False):
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(tmp))
        os.makedirs(os.path.join(tmp, "readme"))
        os.makedirs(os.path.join(tmp, "static", "description", "en"))
        with open(os.path.join(tmp, "__manifest__.py"), "w", encoding="utf-8") as handle:
            handle.write(repr(dict(MANIFEST, name="Demo", price=20, currency="EUR")))
        with open(os.path.join(tmp, "readme", "DESCRIPTION.md"), "w", encoding="utf-8") as handle:
            handle.write("Description text.\n")
        with open(os.path.join(tmp, "readme", "USAGE.md"), "w", encoding="utf-8") as handle:
            handle.write("Usage text.\n")
        banner = {"title": "Demo"}
        if youtube is not None:
            banner["youtube"] = youtube
        with open(os.path.join(tmp, "static", "description", "banner.json"), "w", encoding="utf-8") as handle:
            json.dump(banner, handle)
        if gif:
            open(os.path.join(tmp, "static", "description", "en", "demo.gif"), "wb").close()
        return tmp

    def test_video_after_gif_and_description(self):
        html = tb_gen_index.gen_index(self._addon("NkhKVSwUUHw", gif=True), cross_sell=False)
        video = html.index("https://www.youtube.com/watch?v=NkhKVSwUUHw")
        self.assertLess(html.index('src="en/demo.gif"'), video)
        self.assertLess(html.index("Description text."), video)
        self.assertLess(video, html.index('id="tb-panel-usage"'))
        self.assertIn("i.ytimg.com/vi/NkhKVSwUUHw/maxresdefault.jpg", html)
        self.assertNotIn("<iframe", html)
        self.assertNotIn("(in Romanian)", html)

    def test_other_language_video_is_labelled(self):
        html = tb_gen_index.gen_index(self._addon({"ro": "NkhKVSwUUHw"}), cross_sell=False)
        self.assertIn("Watch the presentation (in Romanian)", html)

    def test_page_language_preferred(self):
        addon = self._addon({"ro": "AAAAAAAAAAA", "en": "BBBBBBBBBBB"})
        self.assertEqual(tb_gen_index.youtube_video(addon, "en"), ("BBBBBBBBBBB", "en"))
        self.assertEqual(tb_gen_index.youtube_video(addon, "ro"), ("AAAAAAAAAAA", "ro"))

    def test_no_or_invalid_id_no_block(self):
        for value in (None, "", "not a video id", {"en": "x<script>"}):
            html = tb_gen_index.gen_index(self._addon(value), cross_sell=False)
            self.assertNotIn("youtube.com", html)


if __name__ == "__main__":
    unittest.main()


class TestStatsCard(unittest.TestCase):
    """Numărul de module din cardul de statistici vine ca imagine animată de pe terrabit.ro."""

    def test_modules_figure_is_the_terrabit_svg(self):
        html = tb_gen_index.build_stats("en")
        self.assertIn('<img src="https://www.terrabit.ro/theme_terrabit/apps-count.svg"', html)
        self.assertIn('alt="800+"', html)
        self.assertNotIn(">800+<", html)
        self.assertIn("Modules published on Odoo Apps", html)

    def test_partner_level_is_the_odoo_logo(self):
        html = tb_gen_index.build_stats("ro")
        self.assertIn('src="https://odoocdn.com/openerp_website/static/src/img/assets/svg/odoo_logo.svg"', html)
        self.assertIn(">Silver Partner</span>Implementare &#537;i suport", html)
        self.assertNotIn(">Silver</div>", html)
        self.assertIn("Module publicate pe Odoo Apps", html)
        self.assertIn(">Silver Partner</span>Implementation &amp; Support", tb_gen_index.build_stats("en"))
