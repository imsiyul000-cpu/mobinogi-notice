import os
import requests
from playwright.sync_api import sync_playwright

WEBHOOK_URL = os.environ["DISCORD_WEBHOOK_URL"]
BOARD_URL = "https://nexon.com" # 공지사항 또는 업데이트 URL
LAST_ID_FILE = "last_id.txt"

def get_last_id():
    if os.path.exists(LAST_ID_FILE):
        with open(LAST_ID_FILE, "r") as f:
            return f.read().strip()
    return "0"

def save_last_id(post_id):
    with open(LAST_ID_FILE, "w") as f:
        f.write(str(post_id))

def main():
    last_id = get_last_id()
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BOARD_URL, wait_until="networkidle")
        
        # 공홈 게시글 목록 요소 추출 (실제 HTML 클래스명에 맞춰 조정 필요)
        posts = page.query_selector_all("a[href*='/News/Notice/']")
        
        new_posts = []
        for post in posts:
            href = post.get_attribute("href")
            title = post.inner_text().strip()
            if not href or not title:
                continue
            
            post_id = href.split("/")[-1]
            if post_id.isdigit():
                if int(post_id) > int(last_id):
                    full_url = f"https://nexon.com{href}" if href.startswith("/") else href
                    new_posts.append((int(post_id), title, full_url))
        
        browser.close()

    if new_posts:
        # 오래된 새 글부터 순서대로 전송
        new_posts.sort(key=lambda x: x[0])
        for post_id, title, url in new_posts:
            data = {
                "content": f"📢 **마비노기 모바일 새 공지**\n**{title}**\n{url}"
            }
            requests.post(WEBHOOK_URL, json=data)
        
        save_last_id(new_posts[-1][0])

if __name__ == "__main__":
    main()
