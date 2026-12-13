import ast
import pathlib
import re
import unittest

SOURCE = pathlib.Path(__file__).resolve().parent.parent / 'main_fastapi.py'


def _load(*names, **namespace):
    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    nodes = [node for node in tree.body
             if (isinstance(node, ast.FunctionDef) and node.name in names)
             or (isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', None) in names)]
    namespace['re'] = re
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), 'exec'), namespace)
    return namespace


class ForeignTitleTranslationTest(unittest.TestCase):
    def setUp(self):
        ns = _load('should_translate_title', 'translate_foreign_title', 'apply_global_title_replacements',
                   'GLOBAL_TITLE_REPLACEMENTS',
                   ENGLISH_TITLE_TRANSLATE_DOMAINS=['financialjuice.com'],
                   translate_title_to_korean=lambda text: f'[ko]{text}')
        self.should = ns['should_translate_title']
        self.translate = ns['translate_foreign_title']
        self.replace = ns['apply_global_title_replacements']

    def test_jensen_huang_is_unified(self):
        self.assertEqual(self.replace('Jensen Huang의 국회 의사당 출현 이후 유럽 칩 주식이 혼합되었습니다. - WSJ'),
                         '젠슨황의 국회 의사당 출현 이후 유럽 칩 주식이 혼합되었습니다. - WSJ')
        self.assertEqual(self.replace('엔비디아 젠슨 황 CEO'), '엔비디아 젠슨황 CEO')

    def test_new_global_channels_are_translated(self):
        google = 'https://news.google.com/rss/search?q=site:reuters.com+when:12h'
        self.assertTrue(self.should(google, 'Oil prices jump - Reuters', True))
        self.assertTrue(self.should('https://feeds.bloomberg.com/markets/news.rss', 'Stocks rally', True))

    def test_korean_or_domestic_titles_are_not_translated(self):
        self.assertFalse(self.should('https://news.google.com/rss', '삼성전자 급등 - 한국경제', True))
        self.assertFalse(self.should('https://example.com/rss', 'Stocks rally', False))
        self.assertTrue(self.should('https://www.financialjuice.com/feed', 'COOK: demand', False))

    def test_google_news_source_suffix_is_kept(self):
        self.assertEqual(self.translate('Oil prices jump - Reuters', 'https://news.google.com/rss/x'),
                         '[ko]Oil prices jump - Reuters')
        self.assertEqual(self.translate('Stocks rally', 'https://feeds.bloomberg.com/x'), '[ko]Stocks rally')


if __name__ == '__main__':
    unittest.main()
