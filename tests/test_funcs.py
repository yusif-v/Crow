import unittest
import funcs


class FuncsTest(unittest.TestCase):
    def test_registry_has_nine(self):
        self.assertEqual(len(funcs.FUNCTION_REGISTRY), 11)

    def test_registry_names_match_core(self):
        import core
        for entry in funcs.FUNCTION_REGISTRY:
            self.assertTrue(hasattr(core, entry["name"]), entry["name"])

    def test_validate_ok(self):
        fn, args = funcs.validate_and_coerce("list_hosts", {"limit": "10"})
        self.assertEqual(fn, "list_hosts")
        self.assertEqual(args["limit"], 10)

    def test_validate_unknown_raises(self):
        with self.assertRaises(ValueError):
            funcs.validate_and_coerce("delete_everything", {})

    def test_validate_bad_type_raises(self):
        with self.assertRaises(ValueError):
            funcs.validate_and_coerce("list_hosts", {"limit": "abc"})


if __name__ == "__main__":
    unittest.main()
