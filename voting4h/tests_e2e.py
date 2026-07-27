"""
Real-browser regression tests for the ballot table's row-click behavior.

Verifies that tapping anywhere in a pet's row (not just its name) checks
that row's own radio button and votes for the right pet, across both
Blink (Chromium/Android) and WebKit (Safari/iOS) with mobile viewports
and touch input. Runs each click with force=True so it lands at raw
coordinates like a real screen tap, instead of Playwright's default
"refuse if something else is on top" actionability check.

Exercises the real "/" voting flow, including the django_thumbmark
client-side fingerprint auto-login redirect (thumbmark.js runs for real
in the browser, so no auth needs to be faked).

Requires Playwright browsers to be installed: `playwright install chromium webkit`.
"""

import unittest

from django.contrib.staticfiles.testing import StaticLiveServerTestCase

from .models import Ballot, Pet, Show

try:
    from playwright.sync_api import sync_playwright

    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False


@unittest.skipUnless(PLAYWRIGHT_AVAILABLE, "playwright is not installed")
class BallotBrowserTests(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.playwright = sync_playwright().start()

    @classmethod
    def tearDownClass(cls):
        cls.playwright.stop()
        super().tearDownClass()

    def setUp(self):
        show = Show.objects.create(name="Test Show", active=True)
        self.pets = [
            Pet.objects.create(
                show=show, name=f"Pet {i}", breed="Mixed", owner=f"Owner {i}"
            )
            for i in range(5)
        ]

    def _assert_row_click_selects_correct_pet(self, browser_type_name):
        device_name = "Pixel 7" if browser_type_name == "chromium" else "iPhone 13"
        browser = getattr(self.playwright, browser_type_name).launch()
        device = self.playwright.devices[device_name]
        context = browser.new_context(**device)
        page = context.new_page()
        try:
            page.goto(f"{self.live_server_url}/")
            # "/" redirects through django_thumbmark's fingerprint
            # auto-login page before landing back on the ballot form.
            page.wait_for_selector("text=People's Choice Pet Award")
            # Wait for the CDN-hosted Bootstrap CSS to finish loading so
            # the table isn't still reflowing (unstyled -> styled column
            # widths) when we compute tap coordinates below.
            page.wait_for_load_state("networkidle")

            # Tap a cell in the middle of the table that is *not* the pet
            # name column, so a row-boundary miscalculation would land on
            # a neighboring row's radio instead of this one.
            target = self.pets[2]
            # force=True bypasses Playwright's "is this obscured?" guard
            # so the tap lands at raw coordinates, same as a real screen
            # tap: whichever element the browser's hit-testing puts on
            # top there receives the event, obstruction or not.
            page.get_by_text(target.owner, exact=True).tap(force=True)

            self.assertTrue(
                page.locator(f"#pet_{target.pk}").is_checked(),
                f"tapping pet {target.pk}'s row did not check its own "
                f"radio button in {browser_type_name}",
            )
            for other in self.pets:
                if other.pk == target.pk:
                    continue
                self.assertFalse(
                    page.locator(f"#pet_{other.pk}").is_checked(),
                    f"tapping pet {target.pk}'s row instead checked pet "
                    f"{other.pk}'s radio button in {browser_type_name}",
                )

            page.get_by_role("button", name="Vote!").click()
            page.wait_for_load_state("networkidle")
        finally:
            context.close()
            browser.close()

        self.assertEqual(Ballot.objects.filter(vote_people_choice=target).count(), 1)

    def test_chromium_row_click_selects_correct_pet(self):
        self._assert_row_click_selects_correct_pet("chromium")

    def test_webkit_row_click_selects_correct_pet(self):
        self._assert_row_click_selects_correct_pet("webkit")
