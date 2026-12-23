from support import LocalServer


def device(key, kind, ip):
    return {"id": key, "kind": kind, "name": key, "os": "Linux", "address": ip + "/24", "segment": "Ops",
            "services": ["Files"], "isolated": False, "hardened": False, "policy": "Allow", "x": 200, "y": 200}


def template():
    return {"name": "Lab", "topology": {
        "nodes": [device("A", "Workstation", "10.1.0.1"), device("B", "Firewall", "10.1.0.2"),
                  device("C", "Server", "10.2.0.1")], "edges": [{"a": "A", "b": "B"}, {"a": "B", "b": "C"}]}}


class LabTest(LocalServer):
    def test_independent_copies_and_stale_edit(self):
        sample = template()
        a, b = [self.api("labs", "POST", sample, 201)["id"] for _ in range(2)]
        sample.update(revision=1, name="Updated")
        self.api("labs/" + a, "PUT", sample)
        self.api("labs/" + a, "PUT", sample, 409)
        self.assertEqual(self.api("labs/" + b)["name"], "Lab")
        self.assertEqual(len(self.api()["labs"]), 2)

    def test_invalid_topologies(self):
        for changes in [{"address": "10.1.0.2/24"}, {"id": "C"}, {"x": -100}, {"address": "bad"},
                        {"services": ["unknown"]}, {"address": "10.1.0.4/42"}]:
            item = template()
            item["topology"]["nodes"][0].update(changes)
            self.api("labs", "POST", item, 422)
        for edge in [{"a": "A", "b": "A"}, {"a": "B", "b": "A"}, {"a": "A", "b": "absent"}]:
            item = template()
            item["topology"]["edges"].append(edge)
            self.api("labs", "POST", item, 422)
