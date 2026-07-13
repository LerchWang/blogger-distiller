import importlib
import importlib.util
import unittest


class PackageTests(unittest.TestCase):
    def test_package_exposes_version(self) -> None:
        spec = importlib.util.find_spec("blogger_distiller")
        self.assertIsNotNone(spec)
        package = importlib.import_module("blogger_distiller")
        self.assertEqual(package.__version__, "0.1.0")


if __name__ == "__main__":
    unittest.main()
