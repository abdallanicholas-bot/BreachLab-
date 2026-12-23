from support import LocalServer
from test_labs import template


class HandoffTest(LocalServer):
    def test_combined_report(self):
        lab = self.api("labs", "POST", template(), 201)["id"]
        run = self.api("labs/" + lab + "/runs", "POST", {"scenario": "Containment", "revision": 1}, 201)
        path = "runs/" + run["id"] + "/cases/"
        link = self.api(path + "new", "POST")
        case = link["case_id"]
        self.api(path + case, "POST")
        self.assertEqual(self.api("analyses/" + link["mail_id"])["cases"][0]["id"], case)
        report_path = "cases/" + case + "/report"
        report = self.api(report_path)
        self.assertEqual(len(report["evidence"]), 2)
        self.assertEqual(report["labs"][0]["lab_id"], lab)
        self.assertTrue(any(len(i["sources"]) == 2 for i in report["indicators"]))
        self.assertTrue(all(e["lab_id"] for e in report["timeline"]))
        self.assertFalse(any("raw" in item for item in report["evidence"]))
        sections = {"revision": 0, "findings": "Observed", "hypotheses": "Possible",
                    "uncertainty": "Unknown", "conclusion": "Working", "next_steps": "Review"}
        self.api(report_path, "PUT", sections)
        self.api(report_path, "PUT", sections, 409)
        self.assertEqual(self.api(report_path)["sections"]["hypotheses"], "Possible")
