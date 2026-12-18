import unittest
from doodle_hybrid.history import Permission, project


class Projection(unittest.TestCase):
    def setUp(self):
        self.row = dict(app_id="demo", app="Reader", title="Window", tab_label="Book",
                        id="id", activity="foreground", start_s=100, source="selected_label")

    def test_default_deny(self):
        self.assertFalse(list(project([self.row], lambda _: Permission())))

    def test_downgraded(self):
        for policy, expected in [(Permission(local=True), "Reader"),
                                 (Permission(local=True, title=True), "Window"),
                                 (Permission(local=True, title=True, selection=True), "Book")]:
            result = list(project([self.row], lambda _: policy))[0]
            self.assertEqual(result.label, expected)
            self.assertFalse(result.cloud_allowed)

    def test_idle(self):
        self.row["activity"] = "idle"
        self.assertFalse(list(project([self.row], lambda _: Permission(local=True))))
