import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import disclosure_contract_alert as contract

FIXTURES = Path(__file__).parent / 'fixtures' / 'contract'
BODY = (FIXTURES / 'hufs_body.html').read_text(encoding='utf-8')
CORRECTED = (FIXTURES / 'hj_corrected_body.html').read_text(encoding='utf-8')
ITEM = {'title': '(유가)후성 - 단일판매ㆍ공급계약체결',
        'link': 'https://dart.fss.or.kr/api/link.jsp?rcpNo=20261111800752'}


class SupplyContractTest(unittest.TestCase):
    def test_detects_contract_titles_but_not_termination(self):
        self.assertTrue(contract.is_supply_contract(ITEM['title']))
        self.assertTrue(contract.is_supply_contract('(유가)HD현대 - [기재정정]단일판매ㆍ공급계약체결(자회사의주요경영사항)'))
        self.assertTrue(contract.is_supply_contract('(코)A - 단일판매·공급계약 체결'))
        self.assertFalse(contract.is_supply_contract('(코)A - 단일판매ㆍ공급계약해지'))

    def test_parses_contract_fields(self):
        self.assertEqual(contract.parse_supply_contract(BODY), {
            'content': '화학 제품 공급 계약', 'amount': Decimal('71194900000'), 'sales_ratio': '15.10', 'counterparty': '글로벌 화학 회사',
            'start': '2027-01-01', 'end': '2031-12-31', 'withheld_until': '2031-12-31'})

    def test_corrected_filing_uses_amount_after_correction(self):
        parsed = contract.parse_supply_contract(CORRECTED)
        self.assertEqual(parsed['amount'], Decimal('89866138541'))
        self.assertEqual(parsed['counterparty'], '한국전력공사')
        self.assertEqual(parsed['content'], '500kV 신가평변환소 토건공사')

    def test_contract_content_line_comes_first(self):
        body = (FIXTURES / 'lycom_body.html').read_text(encoding='utf-8')
        self.assertEqual(contract.format_supply_contract(contract.parse_supply_contract(body)).splitlines()[0],
                         '* 판매ㆍ공급 : 데이터센터간 통신(DCI, Data Center Interconnect)에 사용되는 광증폭기')

    def test_parses_form_with_contract_content_row(self):
        # 첫 행이 '1. 판매ㆍ공급계약 내용'이고 '3. 계약상대방' 행에 바로 회사명이 오는 양식(에스티아이 2026-12-07).
        body = (FIXTURES / 'sti_body.html').read_text(encoding='utf-8')
        self.assertEqual(contract.parse_supply_contract(body), {
            'content': '반도체 제조장비 공급', 'amount': Decimal('96488840000'), 'sales_ratio': '29.4', 'counterparty': '삼성전자',
            'start': '2026-12-03', 'end': '2027-04-05', 'withheld_until': '-'})

    def test_message_order_matches_requested_format(self):
        # 빅텍 2026-12-08 (자율공시) 알림 요청 형식
        body = (FIXTURES / 'victek_body.html').read_text(encoding='utf-8')
        self.assertEqual(contract.format_supply_contract(contract.parse_supply_contract(body)),
                         '* 판매ㆍ공급 : 수출용 K2 전차 열상유닛\n* 매출액대비 : 9.03%\n* 계약금액 : 75.0억\n'
                         '* 계약상대 : 한화시스템 주식회사\n* 계약기간 : 2026-12-08~2029-02-15')

    def test_withheld_amount_still_sends_other_fields(self):
        # 팬엔터테인먼트 2026-12-08: 계약금액 공시유보(경영상 비밀유지)
        body = (FIXTURES / 'pan_body.html').read_text(encoding='utf-8')
        self.assertEqual(contract.format_supply_contract(contract.parse_supply_contract(body)),
                         '* 판매ㆍ공급 : SBS드라마 &lt;대시&gt; 제작공급\n* 매출액대비 : -\n'
                         '* 계약금액 : 비공개(유보기한 2031-12-07)\n* 계약상대 : 스튜디오에스\n'
                         '* 계약기간 : 2026-12-08~2027-07-31')

    def test_formats_amount_in_eok(self):
        self.assertEqual(contract.format_supply_contract(contract.parse_supply_contract(BODY)),
                         '* 판매ㆍ공급 : 화학 제품 공급 계약\n* 매출액대비 : 15.10%\n* 계약금액 : 712억\n'
                         '* 계약상대 : 글로벌 화학 회사\n* 계약기간 : 2027-01-01~2031-12-31')
        self.assertEqual(contract._eok(Decimal('626700000000')), '6,267억')
        self.assertEqual(contract._eok(Decimal('530000000')), '5.3억')
        small = {'amount': Decimal('1'), 'sales_ratio': '-', 'counterparty': 'A&B', 'start': '-', 'end': None}
        self.assertEqual(contract.format_supply_contract(small).splitlines()[1:],
                         ['* 매출액대비 : -', '* 계약금액 : 0.0억', '* 계약상대 : A&amp;B', '* 계약기간 : -~-'])

    def test_missing_form_or_fetch_failure_falls_back(self):
        with self.assertRaises(ValueError):
            contract.parse_supply_contract('<table><tr><td>정정일자</td><td>2026-11-10</td></tr></table>')
        with patch.object(contract, 'fetch_dart_document', return_value=('', BODY)):
            self.assertTrue(contract.fetch_supply_contract_summary(ITEM).startswith('* 판매ㆍ공급 : 화학 제품 공급 계약\n* 매출액대비 : 15.10%\n* 계약금액 : 712억'))
        with patch.object(contract, 'fetch_dart_document', side_effect=OSError('down')):
            self.assertIsNone(contract.fetch_supply_contract_summary(ITEM))
        self.assertIsNone(contract.fetch_supply_contract_summary({**ITEM, 'title': '(유가)A - 분기보고서'}))


if __name__ == '__main__':
    unittest.main()
