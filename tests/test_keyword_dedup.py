import ast
import pathlib
import unittest

SOURCE = pathlib.Path(__file__).resolve().parent.parent / 'main_fastapi.py'


def _load(*names):
    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), 'exec'), namespace)
    return namespace


class KeywordDedupTest(unittest.TestCase):
    def setUp(self):
        ns = _load('unique_keywords', 'unique_categorized')
        self.unique_keywords = ns['unique_keywords']
        self.unique_categorized = ns['unique_categorized']

    def test_rapid_double_add_is_saved_once(self):
        self.assertEqual(self.unique_keywords(['우선주', '우선주', '스팩', '', '  ', '스팩']), ['우선주', '스팩'])

    def test_categorized_lists_are_deduped(self):
        self.assertEqual(self.unique_categorized({'sector': ['반도체', '반도체'], 'positive': []}),
                         {'sector': ['반도체'], 'positive': []})


if __name__ == '__main__':
    unittest.main()
