import ast
import pathlib
import re
import urllib.parse
import unittest

SOURCE = pathlib.Path(__file__).resolve().parent.parent / 'main_fastapi.py'


def _load(*names, **namespace):
    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    nodes = [node for node in tree.body
             if (isinstance(node, ast.FunctionDef) and node.name in names)
             or (isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', None) in names)]
    namespace['re'] = re
    namespace['urllib'] = urllib
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), 'exec'), namespace)
    return namespace


class ForeignTitleTranslationTest(unittest.TestCase):
    def setUp(self):
        ns = _load('is_ticker_only_title', '_TICKER_ONLY_TITLE', 'is_excluded_global_link', 'DEFAULT_GLOBAL_URL_EXCLUDE', 'should_translate_title', 'translate_foreign_title', 'apply_global_title_replacements',
                   'GLOBAL_TITLE_REPLACEMENTS', 'GLOBAL_TITLE_KEEP_ENGLISH',
                   ENGLISH_TITLE_TRANSLATE_DOMAINS=['financialjuice.com'],
                   translate_title_to_korean=lambda text: f'[ko]{text}')
        self.should = ns['should_translate_title']
        self.translate = ns['translate_foreign_title']
        self.is_ticker = ns['is_ticker_only_title']
        self.replace = ns['apply_global_title_replacements']
        default = ns['DEFAULT_GLOBAL_URL_EXCLUDE']
        self.is_excluded_link = lambda link, keywords=default: ns['is_excluded_global_link'](link, keywords)

    def test_reuters_sports_links_are_excluded(self):
        self.assertTrue(self.is_excluded_link(
            'https://www.reuters.com/sports/soccer/arteta-backs-man-utd-beat-drop-ahead-arsenal-clash-2026-12-18/'))
        self.assertTrue(self.is_excluded_link('https://reuters.com/sports/'))
        self.assertFalse(self.is_excluded_link('https://www.reuters.com/markets/us/stocks-rally-2026-12-18/'))
        self.assertFalse(self.is_excluded_link('https://www.reuters.com/business/sportswear-maker-nike-2026-12-18/'))
        self.assertFalse(self.is_excluded_link('https://www.bloomberg.com/news/articles/sports-deal'))

    def test_resolved_reuters_stock_page_is_excluded_by_companies(self):
        # 구글 뉴스 링크를 원문으로 바꾼 뒤의 주소로 판별한다.
        self.assertTrue(self.is_excluded_link(
            'https://www.reuters.com/markets/companies/RACC.OQ/stock-story/', ['sports', 'companies']))

    def test_url_exclude_keyword_kinds(self):
        link = 'https://www.cnbc.com/2026/12/18/live-updates/espn.html'
        self.assertTrue(self.is_excluded_link(link, ['LIVE-UPDATES']))      # 경로 한 칸 일치
        self.assertTrue(self.is_excluded_link(link, ['espn.html']))         # '.' 포함 → 부분 문자열
        self.assertTrue(self.is_excluded_link(link, ['/cnbc\\.com/2026/']))  # 정규식
        self.assertFalse(self.is_excluded_link(link, ['live', '', '/[/']))  # 부분 단어·빈값·잘못된 정규식

    def test_trump_accounts_stays_english(self):
        original = 'Treasury opens Trump accounts for newborns'
        self.assertEqual(self.replace('재무부, 신생아 위한 트럼프 계좌 개설', original), '재무부, 신생아 위한 Trump accounts 개설')
        self.assertEqual(self.replace('재무부, Trump accounts 개설', original), '재무부, Trump accounts 개설')
        # 원문에 Trump accounts가 없으면 '트럼프 계정'(SNS 등)은 그대로 둔다.
        self.assertEqual(self.replace('트럼프 계정 정지', 'Trump account suspended on X'.replace('Trump account', 'Trump\'s account')),
                         '트럼프 계정 정지')

    def test_nvidia_becomes_korean(self):
        self.assertEqual(self.replace('Nvidia 주가 급등, NVIDIA 시총 1위'), '엔비디아 주가 급등, 엔비디아 시총 1위')
        self.assertEqual(self.replace('Nvidia의 신형 칩'), '엔비디아의 신형 칩')
        self.assertEqual(self.replace('NvidiaX 투자'), 'NvidiaX 투자')

    def test_tesla_becomes_korean(self):
        self.assertEqual(self.replace('Tesla의 로보택시, TESLA 주가'), '테슬라의 로보택시, 테슬라 주가')
        self.assertEqual(self.replace('Teslas 판매'), 'Teslas 판매')

    def test_google_and_meta_become_korean(self):
        self.assertEqual(self.replace('Google의 AI, GOOGLE 검색'), '구글의 AI, 구글 검색')
        self.assertEqual(self.replace('Meta, 스마트 안경 출시'), '메타, 스마트 안경 출시')
        # 다른 영어 단어의 일부는 바꾸지 않는다.
        self.assertEqual(self.replace('Metals 가격, Googled'), 'Metals 가격, Googled')

    def test_micron_becomes_korean(self):
        self.assertEqual(self.replace('Micron의 HBM, MICRON 실적'), '마이크론의 HBM, 마이크론 실적')
        self.assertEqual(self.replace('Microns 단위'), 'Microns 단위')

    def test_elon_musk_is_unified(self):
        self.assertEqual(self.replace('Elon Musk의 xAI, 일론 머스크 발언'), '일론머스크의 xAI, 일론머스크 발언')

    def test_ticker_only_titles_are_detected(self):
        for title in ('EKIp.ED - Reuters', 'MNDRS.IS - Reuters', 'AAPL.O - Reuters', '005930.KS', 'BRK-B.N - Reuters'):
            self.assertTrue(self.is_ticker(title), title)
        for title in ('Oil prices jump - Reuters', 'U.S. stocks rally - Reuters', '마이크론 실적 - Reuters',
                      'Fed holds rates', 'U.S. - Reuters'):
            self.assertFalse(self.is_ticker(title), title)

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
