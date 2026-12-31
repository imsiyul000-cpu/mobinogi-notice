import os
import re
import requests
from playwright.sync_api import sync_playwright

WEBHOOK_URL = os.environ["DISCORD_WEBHOOK_URL"]
LAST_ID_FILE = "last_id.txt"

# 감시할 게시판 목록 (공지사항 + 업데이트)
BOARDS = [
    ("공지사항", "https://mabinogimobile.nexon.com/News/Notice"),
    ("업데이트", "https://mabinogimobile.nexon.com/News/update"),
]

def get_last_ids():
    # 게시판별 마지막 글 번호를 딕셔너리로 관리
    ids = {"공지사항": 0, "업데이트": 0}
    if os.path.exists(LAST_ID_FILE):
        with open(LAST_ID_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if ":" in line:
                    k, v = line.strip().split(":", 1)
                    if v.isdigit():
                        ids[k] = int(v)
    return ids

def save_last_ids(ids):
    with open(LAST_ID_FILE, "w", encoding="utf-8") as f:
        for k, v in ids.items():
            f.write(f"{k}:{v}\n")

def main():
    last_ids = get_last_ids()
    updated = False

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        for category, board_url in BOARDS:
            page.goto(board_url, wait_until="networkidle")
            page.wait_for_timeout(2000) # 동적 로딩 대기

            links = page.query_selector_all("a[href]")
            new_posts = []
            seen_ids = set()

            for link in links:
                href = link.get_attribute("href") or ""
                # /News/Notice/1234567 또는 /News/Update/1234567 형태 매칭
                match = re.search(r"/News/(?:Notice|Update|update)/(\d+)", href)
                if not match:
                    continue

                post_id = int(match.group(1))
                if post_id in seen_ids or post_id <= last_ids.get(category, 0):
                    continue

                # 제목 텍스트 정리 (불필요한 줄바꿈 제거)
                raw_text = link.inner_text().strip()
                lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
                title = " ".join(lines)
                if not title:
                    continue

                seen_ids.add(post_id)
                full_url = f"https://mabinogimobile.nexon.com{href}" if href.startswith("/") else href
                new_posts.append((post_id, title, full_url))

            if new_posts:
                # 오래된 글부터 순서대로 전송
                new_posts.sort(key=lambda x: x[0])
                
                # 처음 실행(last_id가 0)일 때는 도배 방지를 위해 최신 2개만 전송
                if last_ids.get(category, 0) == 0:
                    send_targets = new_posts[-2:]
                else:
                    send_targets = new_posts

                for post_id, title, url in send_targets:
                    data = {
                        "content": f"📢 **[마비노기 모바일 - {category}]**\n**{title}**\n{url}"
                    }
                    requests.post(WEBHOOK_URL, json=data)

                last_ids[category] = new_posts[-1][0]
                updated = True

        browser.close()

    if updated:
        save_last_ids(last_ids)

if __name__ == "__main__":
    main()
