"""The merchant API (stage 8) and the lab API (step 2 of D-028) keep the shapes documented for the frontend."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import lab_api_examples as lab  # noqa: E402
import merchant_api_examples as examples  # noqa: E402
from api.main import create_app  # noqa: E402

DSN = os.environ.get("REVIEWBOUND_API_CONTRACT_TEST_DATABASE_URL")
LAB_DSN = os.environ.get("REVIEWBOUND_LAB_CONTRACT_TEST_DATABASE_URL")
LAB_DEMO_DSN = os.environ.get("REVIEWBOUND_LAB_DEMO_CONTRACT_TEST_DATABASE_URL")
SAVED = json.loads(examples.OUTPUT.read_text(encoding="utf-8"))


class SavedExamples(unittest.TestCase):
    def test_every_merchant_route_has_an_example(self):
        paths = create_app(None).openapi()["paths"]
        routes = {(method.upper(), template) for template, methods in paths.items() if template.startswith("/merchant")
                  for method in methods}
        shown = set()
        for step in SAVED["steps"]:
            path = step["path"].split("?")[0]
            for method, template in routes:
                pattern = "^" + re.sub(r"\{[^}]+\}", "[^/]+", template) + "$"
                if method == step["method"] and re.match(pattern, path):
                    shown.add((method, template))
        self.assertEqual(routes, shown)

    def test_the_examples_hold_no_real_looking_values(self):
        text = examples.OUTPUT.read_text(encoding="utf-8")
        self.assertIn("Invented Test Mode data", text)
        self.assertNotRegex(text, r"rzp_(live|test)_|(?<![-\d.])\d{13,19}(?![-\d])|@")

    def test_every_error_has_a_code_and_a_detail_only(self):
        for step in SAVED["steps"]:
            if step["status"] >= 400:
                with self.subTest(step=step["name"]):
                    self.assertLessEqual({"code", "detail"}, set(step["response"]))
                    self.assertLessEqual(set(step["response"]), {"code", "detail", "field"})


@unittest.skipUnless(DSN, "set the API contract database")
class LiveShape(unittest.TestCase):
    def test_responses_keep_their_documented_shape(self):
        live = examples.scenario(DSN)
        self.assertEqual([(s["name"], s["status"]) for s in SAVED["steps"]], [(s["name"], s["status"]) for s in live])
        for saved, now in zip(SAVED["steps"], live):
            with self.subTest(step=saved["name"]):
                self.assertEqual(examples.shape(saved["response"]), examples.shape(now["response"]))
        self.assertEqual(SAVED["steps"], live, "the examples are out of date: run scripts/merchant_api_examples.py --write")


class LabExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(None)
        cls.paths = cls.app.openapi()["paths"]
        cls.saved = json.loads(lab.OUTPUT.read_text(encoding="utf-8"))

    def test_every_lab_answer_has_a_typed_schema(self):
        for method, path in sorted(lab.lab_routes(self.app)):
            with self.subTest(route=f"{method} {path}"):
                answer = self.paths[path][method.lower()]["responses"]["200"]["content"]["application/json"]["schema"]
                self.assertIn("$ref", answer)

    def test_every_lab_route_has_a_successful_example(self):
        shown = set()
        for step in self.saved["steps"]:
            path = step["path"].split("?")[0]
            for method, template in lab.lab_routes(self.app):
                pattern = "^" + re.sub(r"\{[^}]+\}", "[^/]+", template) + "$"
                # A fixed path such as /demo/session is matched before one with a parameter.
                if method == step["method"] and step["status"] == 200 and re.match(pattern, path):
                    shown.add((method, template))
        self.assertEqual(lab.lab_routes(self.app), shown)

    def test_no_page_in_the_examples_is_empty(self):
        for step in self.saved["steps"]:
            if step["status"] == 200 and "items" in step["response"]:
                with self.subTest(step=step["name"]):
                    self.assertTrue(step["response"]["items"])

    def test_the_examples_hold_no_dataset_hash_or_measured_result(self):
        text = lab.OUTPUT.read_text(encoding="utf-8")
        self.assertIn("Invented data only", text)
        for private in ("3a5c83ab6b3cc13d", "0d1a1f6a5db266b2", "e093cf2bd4ca0fdb", "115790", "4551"):
            self.assertNotIn(private, text)

    def test_the_outcome_is_only_in_answers_given_after_a_reveal_or_completion(self):
        allowed = ("reveal", "revealed-outcome", "missed-cases")
        for step in self.saved["steps"]:
            if not step["path"].split("?")[0].endswith(allowed):
                with self.subTest(step=step["name"]):
                    self.assertNotRegex(json.dumps(step["response"]), r'"(historical|synthetic)_outcome"')


@unittest.skipUnless(LAB_DSN and LAB_DEMO_DSN, "set the lab contract databases")
class LiveLabShape(unittest.TestCase):
    def test_the_lab_still_answers_as_documented(self):
        live = lab.scenario(LAB_DSN, LAB_DEMO_DSN)
        saved = json.loads(lab.OUTPUT.read_text(encoding="utf-8"))["steps"]
        self.assertEqual([(s["name"], s["status"]) for s in saved], [(s["name"], s["status"]) for s in live])
        for before, now in zip(saved, live):
            with self.subTest(step=before["name"]):
                self.assertEqual(lab.shape(before["response"]), lab.shape(now["response"]))
        self.assertEqual(saved, live, "the examples are out of date: run scripts/lab_api_examples.py --write")
