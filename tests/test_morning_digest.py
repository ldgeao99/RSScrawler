import os
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch

import morning_digest as digest

NOW = datetime(2026, 12, 21, 6, 30, tzinfo=digest.KST)


def _item(title, hour, day=20, link=None):
    ts = datetime(2026, 12, day, hour, 0, tzinfo=digest.KST).timestamp()
    return {'title': title, 'timestamp': ts, 'link': link or f'https://n.example/{title}'}


class MorningDigestTest(unittest.TestCase):
    def test_window_is_previous_0630_to_today_0630(self):
        start, end = digest.digest_window(NOW)
        self.assertEqual((start.day, start.hour, start.minute, end.day, end.hour), (20, 6, 30, 21, 6))

    def test_selects_keyword_items_in_window_oldest_first_without_duplicates(self):
        items = [
            _item('[美증시 특징주] 엔비디아 급등', 22),
            _item('[美증시 특징주] 테슬라 하락', 7),
            _item('[美증시 특징주] 테슬라 하락', 8),           # 같은 제목, 다른 링크
            _item('[美증시 특징주] 지난주 기사', 5),            # 기간 밖(06:30 이전)
            _item('코스피 마감', 15),                            # 키워드 없음
            _item('[美증시 특징주] 오늘 새벽', 6, day=21),       # 06:00 → 포함
        ]
        start, end = digest.digest_window(NOW)
        titles = [it['title'] for it in digest.select_digest_items(items, start, end)]
        self.assertEqual(titles, ['[美증시 특징주] 테슬라 하락', '[美증시 특징주] 엔비디아 급등', '[美증시 특징주] 오늘 새벽'])

    def test_message_format_and_split(self):
        items = [{'title': '[美증시 특징주] A&B 급등', 'link': 'https://n.example/1'},
                 {'title': '[美증시 특징주] C 하락', 'link': 'https://n.example/2'}]
        self.assertEqual(digest.format_digest_messages(items, NOW), [
            '🟢🇺🇸 <b>美증시 특징주 모음</b> (12/21 06:30)\n\n'
            '1. [美증시 특징주] A&amp;B 급등\nhttps://n.example/1\n\n'
            '2. [美증시 특징주] C 하락\nhttps://n.example/2'])
        many = [{'title': '[美증시 특징주] ' + 'x' * 200, 'link': 'https://n.example/'} for _ in range(40)]
        messages = digest.format_digest_messages(many, NOW)
        self.assertGreater(len(messages), 1)
        self.assertTrue(all(len(m) <= digest.TELEGRAM_LIMIT for m in messages))
        self.assertEqual(digest.format_digest_messages([], NOW), [])

    def test_run_sends_once_and_uses_yesterday_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, 'news_back_up'))
            backup = os.path.join(tmp, 'news_back_up', 'news_list_stream_backup_261220.json')
            with open(backup, 'w', encoding='utf-8') as f:
                import json
                json.dump([_item('[美증시 특징주] 백업 기사', 23)], f)
            sent = []
            with patch.object(digest, 'BACKUP_DIR', os.path.join(tmp, 'news_back_up')), \
                    patch.object(digest, 'STATE_FILE', os.path.join(tmp, 'state.json')):
                count = digest.run_digest(NOW, lambda: [_item('[美증시 특징주] 라이브 기사', 2, day=21)], sent.append)
                self.assertTrue(digest._already_sent(NOW))
            self.assertEqual(count, 1)
            self.assertIn('1. [美증시 특징주] 백업 기사', sent[0])
            self.assertIn('2. [美증시 특징주] 라이브 기사', sent[0])


if __name__ == '__main__':
    unittest.main()
