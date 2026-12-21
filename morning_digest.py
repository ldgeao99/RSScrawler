"""매일 아침 06:30(KST)에 국내 뉴스 중 제목에 '美증시 특징주'가 들어간 기사를 모아 텔레그램 한 통으로 보낸다.

- 모으는 범위: 전날 06:30 ~ 당일 06:30 사이 수집된 국내 실시간 피드 기사.
- 자정 백업으로 라이브 파일이 비워진 뒤 서버가 재시작돼도 전날 기사가 빠지지 않게 전날 백업 파일도 함께 읽는다.
- 06:30에 서버가 꺼져 있었다면 09:00 전까지 서버가 뜰 때 한 번 보낸다. 보낸 날짜는 파일에 기록해 두 번 보내지 않는다.
"""
import asyncio
import html
import json
import logging
import os
from datetime import datetime, time as dtime, timedelta, timezone

logger = logging.getLogger("news_logger")

KST = timezone(timedelta(hours=9))
DIGEST_KEYWORD = "美증시 특징주"
SEND_AT = dtime(6, 30)
CATCH_UP_UNTIL = dtime(9, 0)
STATE_FILE = "morning_digest_state.json"
BACKUP_DIR = "news_back_up"
TELEGRAM_LIMIT = 4000  # 텔레그램 한 통 최대 4096자. 여유를 둔다.


def digest_window(now):
    end = datetime.combine(now.date(), SEND_AT, tzinfo=KST)
    return end - timedelta(days=1), end


def select_digest_items(items, start, end, keyword=DIGEST_KEYWORD):
    """기간 안의 키워드 기사를 오래된 순으로, 링크·제목 중복 없이 돌려준다."""
    picked, seen = [], set()
    for item in sorted(items, key=lambda x: float(x.get("timestamp", 0))):
        title = html.unescape(item.get("title", "")).strip()
        try:
            ts = float(item.get("timestamp", 0))
        except (TypeError, ValueError):
            continue
        if keyword not in title or not (start.timestamp() <= ts < end.timestamp()):
            continue
        key = item.get("link") or title
        if key in seen or title in seen:
            continue
        seen.update({key, title})
        picked.append({**item, "title": title})
    return picked


def format_digest_messages(items, now, shorten_link=lambda link: link):
    """텔레그램 HTML 메시지 목록. 길면 여러 통으로 나눈다."""
    header = f"🟢🇺🇸 <b>美증시 특징주 모음</b> ({now.strftime('%m/%d')} {SEND_AT.strftime('%H:%M')})"
    if not items:
        return []
    blocks = [f"{i}. {html.escape(item['title'])}\n{html.escape(shorten_link(item.get('link', '')))}"
              for i, item in enumerate(items, 1)]
    messages, current = [], header
    for block in blocks:
        if len(current) + len(block) + 2 > TELEGRAM_LIMIT:
            messages.append(current)
            current = block
        else:
            current = f"{current}\n\n{block}"
    messages.append(current)
    return messages


def _load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _backup_items(now):
    yesterday = (now - timedelta(days=1)).strftime("%y%m%d")
    data = _load_json(os.path.join(BACKUP_DIR, f"news_list_stream_backup_{yesterday}.json"), [])
    return data if isinstance(data, list) else []


def _already_sent(now):
    return _load_json(STATE_FILE, {}).get("last_sent_date") == now.date().isoformat()


def _mark_sent(now):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"last_sent_date": now.date().isoformat()}, f)


def run_digest(now, get_stream_items, send_message, shorten_link=lambda link: link):
    """기사를 모아 보낸다. 해당 기사가 없으면 보내지 않는다. 보낸 통 수를 돌려준다."""
    start, end = digest_window(now)
    items = select_digest_items(list(get_stream_items()) + _backup_items(now), start, end)
    messages = format_digest_messages(items, now, shorten_link)
    for text in messages:
        send_message(text)
    _mark_sent(now)
    logger.info("🇺🇸 [美증시 특징주 모음] %d건을 %d통으로 전송했습니다.", len(items), len(messages))
    return len(messages)


async def morning_digest_scheduler(get_stream_items, send_message, shorten_link=lambda link: link):
    logger.info("⏰ 美증시 특징주 아침 모음 스케줄러가 가동되었습니다 (매일 %s KST).", SEND_AT.strftime("%H:%M"))
    while True:
        now = datetime.now(KST)
        if SEND_AT <= now.time() < CATCH_UP_UNTIL and not _already_sent(now):
            try:
                await asyncio.to_thread(run_digest, now, get_stream_items, send_message, shorten_link)
            except Exception as error:
                logger.error("❌ [美증시 특징주 모음] 전송 실패: %s", error)
        today_send = datetime.combine(now.date(), SEND_AT, tzinfo=KST)
        next_run = today_send if now < today_send else today_send + timedelta(days=1)
        # 시계 오차와 긴 대기를 피하려고 최대 10분 단위로 다시 확인한다.
        await asyncio.sleep(max(1.0, min((next_run - datetime.now(KST)).total_seconds(), 600)))
