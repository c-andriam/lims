# -*- coding: utf-8 -*-
"""Exercise result-table pagination with the SENAITE image's PDF engine."""
import os
import unittest
from io import open

from weasyprint import HTML


class TestCoaPagination(unittest.TestCase):

    def test_headers_on_each_result_page(self):
        path = os.path.join(os.path.dirname(__file__), "..", "coa", "templates",
                            "coa_body.pt")
        with open(path, encoding="utf-8") as template:
            style = template.read().split('<style type="text/css">', 1)[1]
        # The footer contains TAL substitutions. Only use the static body CSS.
        style = style.split("@page {", 1)[0]
        labels = ["Q16-%03d" % index for index in range(65)]
        rows = "".join("<tr><td>%s</td><td>1.25</td></tr>" % label
                       for label in labels)
        html = """<style>@page { size: A5; margin: 15mm }
            .row { display: flex } %s</style>
            <div class="report"><p>Summary</p>
            <div class="row section-results trimeta-coa-body"><div>
            <h1>Results</h1><table><thead><tr><th>Measure</th><th>Value</th>
            </tr></thead><tbody>%s</tbody></table></div></div></div>"""
        pages = HTML(string=html % (style, rows)).render().pages
        observed = []
        result_pages = 0
        for index, page in enumerate(pages):
            # Box positions expose the actual pagination in WeasyPrint 0.42.
            words = [box.text for box in page._page_box.descendants()
                     if hasattr(box, "text")]
            results = [word for word in words if word in labels]
            if results:
                result_pages += 1
                self.assertIn("Measure", words)
                self.assertIn("Value", words)
                self.assertLess(words.index("Value"), words.index(results[0]))
                observed.extend(results)
        self.assertGreater(result_pages, 1)
        self.assertEqual(observed, labels)

    def test_short_results_use_available_page(self):
        path = os.path.join(os.path.dirname(__file__), "..", "coa",
                            "templates", "coa_body.pt")
        with open(path, encoding="utf-8") as template:
            style = template.read().split(
                '<style type="text/css">', 1
            )[1].split("@page {", 1)[0]

        html = """<style>
            @page { size: A5; margin: 15mm }
            .row { display: flex }
            %s
            </style>
            <div class="report">
              <p>Summary</p>
              <div class="row section-results trimeta-coa-body">
                <div>
                  <h1>Results</h1>
                  <table>
                    <thead>
                      <tr><th>Measure</th><th>Value</th></tr>
                    </thead>
                    <tbody>
                      <tr><td>Vanillin</td><td>2.58</td></tr>
                    </tbody>
                  </table>
                </div>
              </div>
            </div>""" % style

        for used_height, expected_pages in ((20, 1), (620, 2)):
            document = html.replace("<p>Summary</p>",
                                    '<div style="height:%dpx">Summary</div>'
                                    % used_height)
            pages = HTML(string=document).render().pages
            self.assertEqual(len(pages), expected_pages)
            words = [box.text for box in pages[-1]._page_box.descendants()
                     if hasattr(box, "text")]
            for label in ("Results", "Measure", "Value", "Vanillin"):
                self.assertIn(label, words)
            self.assertLess(words.index("Value"), words.index("Vanillin"))
