"""Run with python tests/test_qr_progress.py (requires playwright and openpyxl)."""
import io
import os
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook
from playwright.sync_api import expect, sync_playwright


HTML = Path(__file__).resolve().parents[1] / "index.html"
SITE = "https://questionnaire.test/index.html"


def custom_workbook(statement):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["If the statement is Low, type 1. If the statement is High, type 2."])
    sheet.append([1, statement])
    sheet.append([2, "Second statement"])
    sheet.append([3, "Third statement"])
    stream = io.BytesIO()
    workbook.save(stream)
    return {"name": "Custom.xlsx", "mimeType": "application/octet-stream", "buffer": stream.getvalue()}


def large_workbook(count=344):
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["If the statement is A, type 0. If the statement is B, type 1. If the statement is C, type 2. If the statement is D, type 3."])
    for number in range(1, count + 1):
        sheet.append([number, "Statement %d" % number])
    stream = io.BytesIO()
    workbook.save(stream)
    return {"name": "Large.xlsx", "mimeType": "application/octet-stream", "buffer": stream.getvalue()}


class ProgressTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.driver = sync_playwright().start()
        cls.browser = getattr(cls.driver, os.environ.get("QR_BROWSER", "chromium")).launch()
        cls.addClassCleanup(cls.driver.stop)
        cls.addClassCleanup(cls.browser.close)

    def device(self, url=SITE):
        context = self.browser.new_context(viewport={"width": 375, "height": 812})
        self.addCleanup(context.close)
        def serve_page(route):
            self.assertEqual(route.request.url.split("#")[0], SITE)
            self.assertEqual(route.request.method, "GET")
            route.fulfill(content_type="text/html; charset=utf-8", body=HTML.read_bytes())
        context.route("https://**/*", serve_page)
        page = context.new_page()
        page.goto(url)
        return page

    def backup(self, page, button="#qrDownload"):
        page.locator("#qrSave").click()
        if button == "#qrDownload":
            expect(page.locator("#qrCanvas")).to_be_visible()
        with page.expect_download() as event:
            page.locator(button).click()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / event.value.suggested_filename
        event.value.save_as(path)
        return path

    def test_partial_draft_restores_gaps_zero_and_position(self):
        file = large_workbook()
        source = self.device()
        source.locator("#file").set_input_files(file)
        source.locator("#opts button").nth(0).click()
        expect(source.locator("#pos")).to_have_text("Statement 2 of 344")
        source.locator("#next").click()
        source.keyboard.press("3")
        expect(source.locator("#pos")).to_have_text("Statement 4 of 344")
        png = self.backup(source)
        dest = self.device()
        dest.locator("#startImport").click()
        dest.locator("#qrImage").set_input_files(png)
        expect(dest.locator("#qrMatch")).to_be_visible()
        dest.locator("#qrWorkbook").set_input_files(file)
        expect(dest.locator("#qrNote")).to_contain_text("2 of 344 answered")
        dest.locator("#qrRestore").click()
        dest.reload()
        expect(dest.locator("#pos")).to_have_text("Statement 4 of 344")
        dest.locator("#gap").click()
        expect(dest.locator("#pos")).to_have_text("Statement 2 of 344")
        dest.locator("#showreview").click()
        self.assertTrue(dest.locator("input[name=r1]").nth(0).is_checked())
        self.assertTrue(dest.locator("input[name=r3]").nth(3).is_checked())
        self.assertEqual(dest.locator("#revtable input:checked").count(), 2)

    def test_custom_requires_matching_workbook_and_preserves_existing_draft(self):
        file = custom_workbook("First statement")
        source = self.device()
        source.locator("#file").set_input_files(file)
        expect(source.locator("#pos")).to_have_text("Statement 1 of 3")
        source.keyboard.press("2")
        expect(source.locator("#pos")).to_have_text("Statement 2 of 3")
        png = self.backup(source)
        dest = self.device()
        dest.locator("#file").set_input_files(custom_workbook("Another first statement"))
        dest.locator("#opts button").nth(0).click()
        expect(dest.locator("#ans")).to_have_text("1 answered")
        dest.locator("#workImport").click()
        dest.locator("#qrImage").set_input_files(png)
        expect(dest.locator("#qrMatch")).to_be_visible()
        dest.locator("#qrWorkbook").set_input_files(custom_workbook("Different first statement"))
        expect(dest.locator("#qrStatus")).to_contain_text("does not match")
        dest.keyboard.press("Escape")
        expect(dest.locator("#ans")).to_have_text("1 answered")
        dest.locator("#workImport").click()
        dest.locator("#qrImage").set_input_files(png)
        expect(dest.locator("#qrMatch")).to_be_visible()
        dest.locator("#qrWorkbook").set_input_files(file)
        expect(dest.locator("#qrStatus")).to_contain_text("replace")
        dest.locator("#qrRestore").click()
        expect(dest.locator("#pos")).to_have_text("Statement 2 of 3")
        dest.keyboard.press("1")
        expect(dest.locator("#pos")).to_have_text("Statement 3 of 3")
        dest.keyboard.press("2")
        with dest.expect_download() as event:
            dest.locator("#dlxlsx").click()
        with event.value.path().open("rb") as stream:
            sheet = load_workbook(stream).active
            self.assertEqual([sheet.cell(i,3).value for i in range(2,5)], [2,1,2])

    def test_phone_link_restores_a_sparse_draft_only_after_confirmation(self):
        file = large_workbook()
        source = self.device()
        source.locator("#file").set_input_files(file)
        source.locator("#showreview").click()
        source.locator("input[name=r344]").nth(2).check()
        source.locator("#qrSave").click()
        link = source.locator("#qrCanvas").evaluate(
            "c => QRCodec.decode(c.getContext('2d').getImageData(0, 0, c.width, c.height))"
        )
        self.assertTrue(link.startswith(SITE + "#draft="))
        dest = self.device(link)
        expect(dest.locator("#qrMatch")).to_be_visible()
        dest.locator("#qrWorkbook").set_input_files(file)
        expect(dest.locator("#qrRestore")).to_be_visible()
        self.assertEqual(dest.url, SITE)
        self.assertIsNone(dest.evaluate("localStorage.getItem('questionnaire-helper-v1')"))
        dest.locator("#qrRestore").click()
        dest.locator("#showreview").click()
        self.assertTrue(dest.locator("input[name=r344]").nth(2).is_checked())
        self.assertEqual(dest.locator("#revtable input:checked").count(), 1)


if __name__ == "__main__":
    unittest.main()
