#!/usr/bin/env python3
"""
Instaloader Profile Downloader - Human-Like Edition (Fixed HD + Fallback 2025)
- دانلود HD پروفایل اینستاگرام با رفتار انسانی
- Fix: profile_pic_url_hd -> profile_pic_url
- Fallback: Session + CSRF for __a=1
"""

import os
import re
import io
import time
import random
from pathlib import Path
from urllib.parse import quote
import requests
from PIL import Image, ImageOps
import instaloader
from dotenv import load_dotenv  # برای لود .env

# ---------------- تنظیمات ----------------
NORMAL_SIZE = 512
OUTPUT_DIR = Path("pfp_output")
OUTPUT_DIR.mkdir(exist_ok=True)

# پروکسی‌ها (HTTP با USER:PASS) - residential لازمه!
RAW_PROXIES = [
    "216.10.27.159:6837:dcfflmjn:ojemqfox4l6k",  # IP جدیدت
    # اضافه کن اگر داری
]

# User-Agentهای واقعی
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
]

# تاخیرهای انسانی (ثانیه)
MIN_DELAY = 5
MAX_DELAY = 15

# -----------------------------------------

def human_delay(min_sec=MIN_DELAY, max_sec=MAX_DELAY):
    """تاخیر تصادفی انسانی"""
    time.sleep(random.uniform(min_sec, max_sec))

def get_random_ua():
    return random.choice(USER_AGENTS)

def build_proxy_url(raw):
    ip, port, user, pwd = raw.split(":")
    return f"http://{quote(user)}:{quote(pwd)}@{ip}:{port}"

PROXY_URLS = [build_proxy_url(p) for p in RAW_PROXIES]

def extract_username(text: str) -> str:
    text = text.strip()
    m = re.search(r"instagram\.com/([A-Za-z0-9._]+)/?", text)
    if m:
        return m.group(1)
    if text.startswith("@"):
        return text[1:]
    return text

def test_proxy(proxy_url: str) -> bool:
    """تست پروکسی با endpoint profile-related (بهتر)"""
    proxies = {"http": proxy_url, "https": proxy_url}
    headers = {"User-Agent": get_random_ua()}
    try:
        # تست با صفحه public profile
        r = requests.get("https://www.instagram.com/cristiano/", headers=headers, proxies=proxies, timeout=10)
        return r.status_code == 200
    except:
        return False

def download_with_proxy(url: str, proxy_url: str = None, ua: str = None, session: requests.Session = None) -> bytes | None:
    headers = {
        "User-Agent": ua or get_random_ua(),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    }
    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None
    try:
        human_delay(1, 3)
        if session:
            r = session.get(url, headers=headers, proxies=proxies, timeout=15)
        else:
            r = requests.get(url, headers=headers, proxies=proxies, timeout=15)
        if r.status_code == 200:
            return r.content
    except:
        pass
    return None

def make_normal(img_bytes: bytes, size: int = NORMAL_SIZE) -> bytes:
    with Image.open(io.BytesIO(img_bytes)) as im:
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGB")
        im = ImageOps.fit(im, (size, size), method=Image.LANCZOS)
        out = io.BytesIO()
        im.save(out, format="JPEG", quality=90)
        return out.getvalue()

def save_bytes_to_file(b: bytes, path: Path):
    with open(path, "wb") as f:
        f.write(b)

# Fallback بهبودیافته: Session + CSRF (برای 2025)
def get_profile_pic_fallback(username: str, proxy_url: str = None, session: requests.Session = None) -> str | None:
    if not session:
        session = requests.Session()
    url = f"https://www.instagram.com/{username}/?__a=1&__d=dis"
    headers = {
        "User-Agent": get_random_ua(),
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.instagram.com/",
        "X-CSRFToken": session.cookies.get("csrftoken", "missing"),  # CSRF از session
    }
    proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None
    try:
        human_delay(3, 8)
        r = session.get(url, headers=headers, proxies=proxies, timeout=20)
        if r.status_code == 200:
            data = r.json()
            return data["graphql"]["user"]["profile_pic_url_hd"] or data["graphql"]["user"]["profile_pic_url"]
    except Exception as e:
        print(f"❌ Fallback fail: {e}")
        # Fallback نهایی: استفاده از Inflact (رایگان، بدون لاگین)
        inflact_url = f"https://api.inflact.com/profilepic?username={username}"
        try:
            r_inflact = requests.get(inflact_url, timeout=10)
            if r_inflact.status_code == 200:
                data_inflact = r_inflact.json()
                return data_inflact.get("hd_profile_pic_url") or data_inflact.get("profile_pic_url")
        except:
            pass
    return None

# ---------------- اجرای اصلی ----------------
def main():
    load_dotenv()
    INSTAGRAM_LOGIN = os.getenv("IG_USERNAME")
    INSTAGRAM_PASSWORD = os.getenv("IG_PASSWORD")

    inp = input("نام کاربری یا لینک اینستاگرام را وارد کنید: ")
    username = extract_username(inp)
    if not username:
        print("نام کاربری نامعتبر است.")
        return

    print(f"در حال پردازش: {username}")
    human_delay(2, 5)

    # Session برای fallback
    session = requests.Session()
    session.headers.update({"User-Agent": get_random_ua()})

    logged_in = False
    L = None
    if INSTAGRAM_LOGIN and INSTAGRAM_PASSWORD:
        L = instaloader.Instaloader(
            download_comments=False,
            save_metadata=False,
            sleep=True,
            max_connection_attempts=1,
            request_timeout=20,
        )
        try:
            L.login(INSTAGRAM_LOGIN, INSTAGRAM_PASSWORD)
            print("✅ لاگین موفق (انسانی‌تر)")
            logged_in = True
            human_delay(3, 7)
            # کپی cookies به session برای fallback
            for cookie in L.context._session.cookies:
                session.cookies.set(cookie.name, cookie.value)
        except Exception as e:
            print("❌ لاگین ناموفق:", e)
    else:
        print("⚠️ IG_USERNAME و IG_PASSWORD ست نشده. فقط public profiles.")
        logged_in = False

    # پروکسی
    working_proxy = None
    for p in PROXY_URLS:
        print(f"🌐 تست پروکسی: {p}")
        if test_proxy(p):
            working_proxy = p
            print(f"✅ پروکسی سالم: {p}")
            break
        time.sleep(random.uniform(1, 3))
    if working_proxy:
        print("✅ پروکسی فعال شد.")
    else:
        print("⚠️ بدون پروکسی.")

    hd_url = None
    # Instaloader (با fix HD)
    if logged_in and L:
        try:
            human_delay(5, 10)
            profile = instaloader.Profile.from_username(L.context, username)
            if profile.is_private and not logged_in:
                print("این اکانت خصوصی است. نیاز به لاگین.")
                return
            if profile.is_private:
                print("⚠️ اکانت خصوصی. اگر follower نیستی، fail می‌شه.")
            # Fix: استفاده از profile_pic_url (HD)
            hd_url = profile.profile_pic_url
            print("🔗 لینک HD از instaloader:", hd_url)
        except instaloader.exceptions.PrivateProfileNotFollowedException:
            print("❌ اکانت خصوصی و follower نیستی.")
        except Exception as e:
            print("❌ Instaloader fail:", e)
            print("🔄 تلاش fallback...")

    # Fallback
    if not hd_url:
        hd_url = get_profile_pic_fallback(username, working_proxy, session)
        if hd_url:
            print("🔗 لینک HD از fallback:", hd_url)
        else:
            print("❌ هر دو روش fail. (بلاک یا private)")
            return

    # دانلود
    img_bytes = download_with_proxy(hd_url, working_proxy, session=session)
    if not img_bytes:
        print("❌ دانلود fail.")
        return

    # ذخیره
    hd_path = OUTPUT_DIR / f"{username}_HD.jpg"
    save_bytes_to_file(img_bytes, hd_path)
    normal_bytes = make_normal(img_bytes)
    normal_path = OUTPUT_DIR / f"{username}_normal.jpg"
    save_bytes_to_file(normal_bytes, normal_path)

    print(f"✅ ذخیره شد در {OUTPUT_DIR}")
    human_delay(1, 2)

if __name__ == "__main__":
    main()