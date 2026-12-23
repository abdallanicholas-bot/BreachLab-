from datetime import UTC, datetime
from unittest.mock import patch

from breachlab.exercises import simulate
from breachlab.labs import Edge, Topology
from support import LocalServer
from test_labs import template


class ExercisesTest(LocalServer):
    def test_controls_and_bypass(self):
        graph = Topology.model_validate(template()["topology"])
        graph.nodes[2].services.append('Identity')
        start = datetime.now(UTC)
        with patch("socket.socket", side_effect=AssertionError("network access")), patch(
                "subprocess.Popen", side_effect=AssertionError("execution")):
            for scenario in ("Identity", "Containment", "Segmentation"):
                self.assertFalse(simulate(graph, scenario, start)["completed"])
            baseline = simulate(graph, "Segmentation", start)["events"][0]
            self.assertIn("Files, Identity", baseline["description"])
            graph.nodes[2].hardened = True
            self.assertTrue(simulate(graph, "Identity", start)["completed"])
            graph.nodes[0].isolated = True
            self.assertTrue(simulate(graph, "Containment", start)["completed"])
            graph.nodes[0].isolated = False
            graph.nodes[1].policy = "Block crossing"
            segmented = simulate(graph, "Segmentation", start)
            self.assertTrue(segmented["completed"])
            self.assertIn("Hidden by policy", segmented["events"][0]["description"])
            graph.edges.append(Edge(a="A", b="C"))
            self.assertFalse(simulate(graph, "Segmentation", start)["completed"])

    def test_revision_history(self):
        key = self.api("labs", "POST", template(), 201)["id"]
        path = "labs/" + key + "/runs"
        self.api(path, "POST", {"revision": 2, "scenario": "Identity"}, 409)
        self.api(path, "POST", {"revision": 1, "scenario": "Other"}, 422)
        self.api(path, "POST", {"revision": 1, "scenario": "Containment"}, 201)
        self.assertTrue(self.api(path)["runs"][0]["result"]["events"][0]["simulated"])
