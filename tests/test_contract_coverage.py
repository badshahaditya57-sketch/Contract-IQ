"""Positive and contrast examples for ownership and exceptions to caps."""
from unittest import TestCase

from app import scan


class Coverage(TestCase):
    def test_ownership_wording(self):
        for clause in [
            "The client will own the final artwork upon payment.",
            "Copyright in all illustrations vests in the customer.",
            "The designer assigns all right, title, and interest in the logos.",
            "The client shall be the sole owner of the software.",
            "The final artwork shall be owned solely by the client.",
            "All rights in the design belong to the client.",
            "If the copyright does not vest in Client, Designer hereby assigns it to Client.",
        ]:
            with self.subTest(clause=clause):
                self.assertIn("IP assignment", [x["title"] for x in scan(clause)["findings"]])

    def test_cap_exceptions(self):
        for clause in [
            "This cap does not apply to breaches of confidentiality.",
            "Except in cases of fraud, liability is capped at the fees paid.",
            "The cap on damages covers ordinary disputes but not claims for fraud.",
            "Liability for wilful misconduct is not subject to the cap.",
            "The aggregate liability is capped at fees paid, except for gross negligence.",
            "Subject to clauses 9.1 and 9.2, total liability is limited to fees received.",
        ]:
            with self.subTest(clause=clause):
                self.assertIn("Uncapped liability", [x["title"] for x in scan(clause)["findings"]])

    def test_non_transfers_and_ordinary_limits(self):
        for clause in [
            "The client licenses the software for six months.",
            "The supplier is not required to assign any IP to the company.",
            "This draft is not considered a work made for hire.",
            "The author does not hereby assign intellectual property.",
            "The designer retains the logo and the client has a licence.",
            "Supplier may transfer funds for software support.",
            "The agreement binds the successors and assigns of both companies.",
            "The parties shall jointly own inventions.",
            "Liability is capped at the total fee paid.",
            "The cap applies to all claims including negligence and fraud.",
            "Neither party is liable for indirect or consequential damages.",
            "Claims must be made within a year. Liability is limited to annual fees.",
            "The spending cap does not apply to travel costs.",
            "Neither party accepts unlimited payment terms.",
        ]:
            with self.subTest(clause=clause):
                self.assertFalse({"IP assignment", "Uncapped liability"} &
                                 {x["title"] for x in scan(clause)["findings"]})

    def test_pdf_evidence_boundary(self):
        clause = "The final artwork shall be\nowned solely by the client."
        result = scan("Cover\n" + clause, source_pages=[(1, "Cover"), (2, clause)])
        evidence = next(x["evidence"] for x in result["findings"] if x["title"] == "IP assignment")
        self.assertEqual(evidence, [{"segment": 2, "page": 2, "quote": clause.replace("\n", " ")}])
        pages = [(1, "The final artwork shall be"), (2, "owned solely by the client.")]
        self.assertEqual(scan(clause, source_pages=pages)["findings"], [])
