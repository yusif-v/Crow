import unittest
import server


class ServerAskTest(unittest.TestCase):
    def test_tool_list_has_ten(self):
        self.assertEqual(len(server.TOOL_NAMES), 12)

    def test_tool_list_includes_crow_ask(self):
        self.assertIn("crow_ask", server.TOOL_NAMES)


if __name__ == "__main__":
    unittest.main()
