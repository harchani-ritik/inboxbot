import json
import unittest
from dataclasses import replace

from inboxbot.config import load_settings
from inboxbot.pipeline import run
from inboxbot.policies import parse_policies
from inboxbot.responder import SCHEDULED, ReplyFacts, check_draft

# What a person decided for each of the 24 sample emails: (action, team).
EXPECTED = {
    "m01": ("route", "DISPATCH"),          # visit is today; export can't say if the technician is late
    "m02": ("route", "REFUNDS"),
    "m03": ("route", "ESCALATIONS"),       # consumer forum threat
    "m04": ("route", "DISPATCH"),          # no technician assigned
    "m05": ("draft_reply", None),
    "m06": ("route", "ACCOUNTS"),          # supplier invoice
    "m07": ("route", "DISPATCH"),
    "m08": ("route", "SUPPORT_TEAM"),      # Aadhaar number
    "m09": ("draft_reply", None),
    "m10": ("draft_reply", None),          # waiting for a part
    "m11": ("route", "SAFETY"),            # burning smell
    "m12": ("draft_reply", None),
    "m13": ("route", "SERVICE_DESK"),      # cancellation
    "m14": ("draft_reply", None),          # SR-4011: ask for the right number
    "m15": ("route", "DISPATCH"),
    "m16": ("ignore", None),               # sales pitch
    "m17": ("draft_reply", None),
    "m18": ("route", "REFUNDS"),
    "m19": ("draft_reply", None),
    "m20": ("route", "FRAUD_PREVENTION"),  # cash demand, even though it quotes a ticket
    "m21": ("route", "SUPPORT_TEAM"),      # ticket not in the export
    "m22": ("draft_reply", None),
    "m23": ("route", "SERVICE_DESK"),
    "m24": ("draft_reply", None),          # Hinglish
}


def rules_only_settings():
    return replace(load_settings(), use_model=False)


class PipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = run(rules_only_settings())
        cls.by_id = {email["id"]: email for email in cls.results["emails"]}

    def test_every_email_gets_the_expected_decision(self):
        actual = {e["id"]: (e["action"], e["team"]) for e in self.results["emails"]}
        self.assertEqual(actual, EXPECTED)

    def test_drafts_state_the_facts_from_the_ticket_export(self):
        self.assertIn("Saturday, 12 December", self.by_id["m17"]["reply"])
        self.assertIn("2 PM – 5 PM", self.by_id["m17"]["reply"])
        self.assertIn("Namaste", self.by_id["m24"]["reply"])
        self.assertNotIn("SR-40112", self.by_id["m14"]["reply"])  # never another customer's ticket

    def test_personal_data_never_reaches_the_output(self):
        output = json.dumps(self.results)
        self.assertNotIn("4521 8890 1234", output)
        self.assertNotIn("90000 11223", output)

    def test_custom_policy_routes_before_ticket_lookup(self):
        policies = parse_policies(
            [{"name": "VIP", "keywords": ["SR-40087"], "action": "route", "team": "ESCALATIONS"}]
        )
        results = run(rules_only_settings(), policies=policies)
        m05 = next(e for e in results["emails"] if e["id"] == "m05")
        self.assertEqual((m05["action"], m05["team"]), ("route", "ESCALATIONS"))


class DraftCheckTest(unittest.TestCase):
    facts = ReplyFacts(
        kind=SCHEDULED, ticket="SR-40144", language="english", product="Split AC",
        visit_day="Saturday, 12 December", slot_start="2 PM", slot_end="5 PM",
    )

    def test_accepts_a_draft_with_the_right_facts(self):
        draft = "Your visit for SR-40144 is on Saturday, 12 December between 2 PM and 5 PM."
        self.assertIsNone(check_draft(draft, self.facts))

    def test_rejects_a_model_draft_with_a_wrong_date_or_ticket(self):
        self.assertIsNotNone(check_draft("SR-40144 is on Sunday, 13 December, 2 PM to 5 PM.", self.facts))
        self.assertIsNotNone(check_draft("SR-40144 and SR-40112 are on Saturday, 12 December, 2 PM to 5 PM.", self.facts))


if __name__ == "__main__":
    unittest.main()
