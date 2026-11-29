import unittest

from graphcanvas.drop import DropAccept, DropReject, classify_drop


class DropTests(unittest.TestCase):
    def test_one_python_file(self):
        result = classify_drop([r"C:\graphs\sample.py"])
        self.assertIsInstance(result, DropAccept)
        assert isinstance(result, DropAccept)
        self.assertEqual(result.path, r"C:\graphs\sample.py")

    def test_extension_ignores_case(self):
        result = classify_drop([r"C:\graphs\sample.PY"])
        self.assertIsInstance(result, DropAccept)
        assert isinstance(result, DropAccept)
        self.assertEqual(result.path, r"C:\graphs\sample.PY")

    def test_non_python_file_is_rejected(self):
        result = classify_drop([r"C:\graphs\notes.txt"])
        self.assertIsInstance(result, DropReject)
        assert isinstance(result, DropReject)
        self.assertIn(".py", result.message)

    def test_two_python_files_are_rejected(self):
        result = classify_drop([r"C:\graphs\a.py", r"C:\graphs\b.py"])
        self.assertIsInstance(result, DropReject)
        assert isinstance(result, DropReject)
        self.assertIn("一次只能打开一个文件", result.message)

    def test_python_file_plus_another_file_is_rejected(self):
        result = classify_drop([r"C:\graphs\a.py", r"C:\graphs\notes.txt"])
        self.assertIsInstance(result, DropReject)
        assert isinstance(result, DropReject)
        self.assertIn("一次只能打开一个文件", result.message)
