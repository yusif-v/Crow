import unittest
import core


class SmokeTest(unittest.TestCase):
    def test_version_is_021(self):
        self.assertEqual(core.VERSION, "0.2.1")

    def test_ask_exists(self):
        self.assertTrue(callable(core.ask))


if __name__ == "__main__":
    unittest.main()
