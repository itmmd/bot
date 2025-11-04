#!/usr/bin/env python3
"""
Instaloader Profile Downloader - Human-Like Edition (Fixed HD + Fallback 2025)
- دانلود HD پروفایل اینستاگرام با رفتار انسانی
- Fix: profile_pic_url_hd -> profile_pic_url
- Fallback: Session + CSRF for __a=1
- بهبود: لاگین robust با instagrapi و دانلود با Selenium
- تغییر جدید: استفاده از endpoint HD برای گرفتن لینک 1080x1080 واقعی
"""

import os
import re
import io
import time
import random
import json
from pathlib import Path
from urllib.parse import quote
import requests
from PIL import Image, ImageOps
import instaloader
from dotenv import load_dotenv  # برای لود .env
from instagrapi import Client  # اضافه شده برای لاگین بهتر
from instagrapi.exceptions import (
    BadPassword, ReloginAttemptExceeded, ChallengeRequired,
    FeedbackRequired, PleaseWaitFewMinutes, LoginRequired, TwoFactorRequired
)
from instagrapi.mixins.challenge import ChallengeChoice
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service  # اضافه شده برای سازگاری selenium جدید
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager  # برای دانلود اتوماتیک ChromeDriver

# ---------------- تنظیمات ----------------
NORMAL_SIZE = 512
OUTPUT_DIR = Path("pfp_output")
OUTPUT_DIR.mkdir(exist_ok=True)

# پروکسی سیستم (SOCKS5 محلی در پورت 10808)
IG_USE_PROXY = True
IG_PROXY = "socks5://127.0.0.1:10808"  # اگر auth نیاز داره: socks5://user:pass@127.0.0.1:10808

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

# تنظیمات برای handler ایمیل (اختیاری برای 2FA اتوماتیک)
CHALLENGE_EMAIL = os.getenv("CHALLENGE_EMAIL")
CHALLENGE_PASSWORD = os.getenv("CHALLENGE_PASSWORD")
SESSION_FILE = "instagram_session.json"

# -----------------------------------------

def human_delay(min_sec=MIN_DELAY, max_sec=MAX_DELAY):
    """تاخیر تصادفی انسانی"""
    time.sleep(random.uniform(min_sec, max_sec))

def get_random_ua():
    return random.choice(USER_AGENTS)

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
        r = requests.get("https://www.instagram.com/cristiano/", headers=headers, proxies=proxies, timeout=10)
        return r.status_code == 200
    except Exception as e:
        print(f"❌ تست پروکسی fail: {e}")
        return False

def download_with_selenium(url: str, proxy_url: str = None) -> bytes | None:
    """دانلود با Selenium (برای حل مشکل CDN و پروکسی)"""
    options = Options()
    options.add_argument(f"--user-agent={get_random_ua()}")
    options.add_argument("--headless")  # بدون UI برای سرعت
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    # تنظیم پروکسی اگر موجود
    if proxy_url:
        options.add_argument(f"--proxy-server={proxy_url.replace('socks5://', 'socks5 ')}")  # برای Selenium
    
    # تنظیم دانلود اتوماتیک (اگر نیاز به save فایل باشه)
    prefs = {
        "download.default_directory": str(OUTPUT_DIR),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True
    }
    options.add_experimental_option("prefs", prefs)
    
    try:
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        
        driver.get(url)
        human_delay(2, 5)  # صبر برای لود
        
        selenium_session = requests.Session()
        for cookie in driver.get_cookies():
            selenium_session.cookies.set(cookie['name'], cookie['value'])
        selenium_session.headers.update({"User-Agent": get_random_ua()})
        
        if proxy_url:
            selenium_session.proxies = {"http": proxy_url, "https": proxy_url}
        
        r = selenium_session.get(url, timeout=15)
        if r.status_code == 200:
            print("✅ دانلود با Selenium session موفق")
            driver.quit()
            return r.content
        else:
            print(f"❌ Selenium session fail با کد {r.status_code}")
            
        print("🔄 تلاش fallback مستقیم با requests...")
        fallback_session = requests.Session()
        fallback_session.headers.update({"User-Agent": get_random_ua()})
        if proxy_url:
            fallback_session.proxies = {"http": proxy_url, "https": proxy_url}
        r_fallback = fallback_session.get(url, timeout=15)
        if r_fallback.status_code == 200:
            print("✅ دانلود fallback موفق")
            return r_fallback.content
        else:
            print(f"❌ Fallback fail با کد {r_fallback.status_code}")
            
    except Exception as e:
        print(f"❌ Selenium fail: {e}")
    finally:
        try:
            driver.quit()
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
            hd_url = data["graphql"]["user"].get("profile_pic_url_hd") or data["graphql"]["user"]["profile_pic_url"]
            # تغییر: برای 1080، پارامتر stp رو اصلاح کن
            hd_url = re.sub(r'stp=dst-jpg_s\d+x\d+_tt6', 'stp=dst-jpg_e35_p1080x1080_sh0.08', hd_url)
            return hd_url
    except Exception as e:
        print(f"❌ Fallback fail: {e}")
    # Fallback اضافی: Scrape مستقیم از صفحه (برای HD)
    try:
        page_url = f"https://www.instagram.com/{username}/"
        r_page = session.get(page_url, headers=headers, proxies=proxies, timeout=20)
        if r_page.status_code == 200:
            hd_match = re.search(r'"profile_pic_url_hd":"([^"]+)"', r_page.text)
            if hd_match:
                hd_url = hd_match.group(1)
                hd_url = re.sub(r'stp=dst-jpg_s\d+x\d+_tt6', 'stp=dst-jpg_e35_p1080x1080_sh0.08', hd_url)
                return hd_url
            pic_match = re.search(r'"profile_pic_url":"([^"]+)"', r_page.text)
            if pic_match:
                hd_url = pic_match.group(1)
                hd_url = re.sub(r'stp=dst-jpg_s\d+x\d+_tt6', 'stp=dst-jpg_e35_p1080x1080_sh0.08', hd_url)
                return hd_url
    except Exception as e:
        print(f"❌ Scrape fail: {e}")
    # Fallback نهایی: Inflact (رایگان، بدون لاگین)
    inflact_url = f"https://api.inflact.com/profilepic?username={username}"
    try:
        r_inflact = requests.get(inflact_url, timeout=10)
        if r_inflact.status_code == 200:
            data_inflact = r_inflact.json()
            hd_url = data_inflact.get("hd_profile_pic_url") or data_inflact.get("profile_pic_url")
            hd_url = re.sub(r'stp=dst-jpg_s\d+x\d+_tt6', 'stp=dst-jpg_e35_p1080x1080_sh0.08', hd_url)
            return hd_url
    except:
        pass
    return None

# هلپرها برای لاگین با instagrapi (از app.py الهام گرفته)
def human_sleep(total_seconds: float = 60.0, chunks: int = 6, jitter: float = 2.0):
    remaining = total_seconds
    for i in range(chunks):
        if i == chunks - 1:
            t = remaining
        else:
            avg = total_seconds / chunks
            t = max(0.5, avg + random.uniform(-jitter, jitter))
            remaining -= t
        print(f"[human_sleep] انتظار {t:.1f} ثانیه...")
        time.sleep(t)

def challenge_code_handler(username, choice):
    if choice == ChallengeChoice.SMS:
        code = input(f"کد SMS برای {username} را وارد کنید: ").strip()
        return code if code.isdigit() and len(code) == 6 else False
    elif choice == ChallengeChoice.EMAIL:
        # اگر handler ایمیل ست شده، استفاده کن (اختیاری)
        if CHALLENGE_EMAIL and CHALLENGE_PASSWORD:
            print("[Email] تلاش برای گرفتن کد از ایمیل...")
            return input(f"کد ایمیل برای {username} را وارد کنید: ").strip()
        else:
            return input(f"کد ایمیل برای {username} را وارد کنید: ").strip()
    return False

def change_password_handler(username):
    chars = list("abcdefghijklmnopqrstuvwxyz1234567890!&£@#")
    new_password = "".join(random.sample(chars, 8))
    print(f"[Password] پسورد جدید تولید شد برای {username}: {new_password}")
    return new_password

def handle_exception(client, e):
    if isinstance(e, BadPassword):
        print("[Error] BadPassword:", e)
        if client.relogin_attempt > 0:
            raise ReloginAttemptExceeded(e)
        client.settings = {}  # بازسازی
        return client.get_settings()
    elif isinstance(e, LoginRequired):
        print("[Error] LoginRequired:", e)
        client.relogin()
        return client.get_settings()
    elif isinstance(e, ChallengeRequired):
        print("[Error] ChallengeRequired:", e)
        try:
            client.challenge_resolve(client.last_json)
        except Exception as ce:
            print("[Error] Challenge resolve fail:", ce)
            raise ce
        return client.get_settings()
    elif isinstance(e, FeedbackRequired):
        print("[Error] FeedbackRequired:", client.last_json.get("feedback_message", ""))
    elif isinstance(e, PleaseWaitFewMinutes):
        print("[Error] PleaseWaitFewMinutes:", e)
        time.sleep(60)
    raise e

def try_login(attempts: int = 3):
    load_dotenv()  # لود .env در ابتدای لاگین
    IG_USERNAME = os.getenv("IG_USERNAME")
    IG_PASSWORD = os.getenv("IG_PASSWORD")
    if not IG_USERNAME or not IG_PASSWORD:
        print("⚠️ IG_USERNAME یا IG_PASSWORD در .env خالی است. وارد کنید:")
        IG_USERNAME = input("نام کاربری اینستاگرام: ").strip()
        IG_PASSWORD = input("رمز عبور اینستاگرام: ").strip()
        if not IG_USERNAME or not IG_PASSWORD:
            print("❌ نام کاربری یا رمز عبور وارد نشده. خروج.")
            return None
    for attempt in range(1, attempts + 1):
        print(f"[Login] تلاش {attempt}/{attempts}")
        cl = Client()
        cl.delay_range = [5, 15]
        cl.handle_exception = handle_exception
        cl.challenge_code_handler = challenge_code_handler
        cl.change_password_handler = change_password_handler
        if IG_USE_PROXY:
            try:
                cl.set_proxy(IG_PROXY)
                print(f"[Proxy] فعال شده: {IG_PROXY}")
            except Exception as e:
                print(f"[Warning] خطا در ست کردن پروکسی: {e}")
                cl.set_proxy(None)
        if os.path.exists(SESSION_FILE) and attempt == 1:
            try:
                print("[Session] بارگذاری سشن موجود...")
                with open(SESSION_FILE, "r") as f:
                    settings = json.load(f)
                cl.set_settings(settings)
                cl.relogin()
                print("[Success] لاگین با سشن موجود موفق")
                return cl
            except Exception as e:
                print(f"[Warning] سشن نامعتبر یا relogin نشد: {e}")
        if os.path.exists(SESSION_FILE) and attempt > 1:
            try:
                os.remove(SESSION_FILE)
                print("[Session] حذف سشن موجود برای ساخت device جدید")
            except Exception as e:
                print(f"[Warning] حذف سشن شکست خورد: {e}")
        human_sleep(total_seconds=random.uniform(40, 120), chunks=6, jitter=3.0)
        try:
            print("[Login] تلاش برای لاگین جدید …")
            cl.login(IG_USERNAME, IG_PASSWORD)
            with open(SESSION_FILE, "w") as f:
                json.dump(cl.get_settings(), f)
            print("[Success] لاگین موفق و سشن ذخیره شد")
            return cl
        except Exception as e:
            print(f"[Error] خطا در لاگین: {e}")
            try:
                handle_exception(cl, e)
            except:
                pass
            backoff = attempt * random.uniform(5, 12)
            print(f"[Retry] خواب بک‌آف {backoff:.1f} ثانیه …")
            time.sleep(backoff)
    return None

# ---------------- اجرای اصلی ----------------
def main():
    print("[Rocket] شروع لاگین اولیه با instagrapi …")
    cl = try_login(attempts=3)
    logged_in = bool(cl)
    if not logged_in:
        print("❌ لاگین ناموفق. فقط public profiles.")
    
    inp = input("نام کاربری یا لینک اینستاگرام را وارد کنید: ")
    username = extract_username(inp)
    if not username:
        print("نام کاربری نامعتبر است.")
        return

    print(f"در حال پردازش: {username}")
    human_delay(2, 5)

    # Session برای fallback (از instagrapi اگر لاگین موفق)
    session = cl.private if logged_in else requests.Session()
    session.headers.update({"User-Agent": get_random_ua()})
    working_proxy = IG_PROXY if IG_USE_PROXY else None
    if working_proxy:
        print(f"🌐 تست پروکسی: {working_proxy}")
        if test_proxy(working_proxy):
            print(f"✅ پروکسی سالم: {working_proxy}")
        else:
            print("⚠️ پروکسی fail. بدون پروکسی.")
            working_proxy = None

    hd_url = None
    if logged_in:
        try:
            user_info = cl.user_info_by_username(username)
            user_id = user_info.pk
            # جدید: گرفتن لینک HD واقعی با endpoint داخلی
            r = cl.private.get(f"https://i.instagram.com/api/v1/users/{user_id}/info/")
            if r.status_code == 200:
                data = r.json()
                hd_url = data['user']['hd_profile_pic_url_info']['url']
                print("🔗 لینک Full HD از endpoint داخلی:", hd_url)
            else:
                print(f"❌ endpoint HD fail با کد {r.status_code}. استفاده از profile_pic_url_hd استاندارد.")
                hd_url = user_info.profile_pic_url_hd
                # اصلاح پارامتر برای 1080
                hd_url = re.sub(r'stp=dst-jpg_s\d+x\d+_tt6', 'stp=dst-jpg_e35_p1080x1080_sh0.08', hd_url)
                print("🔗 لینک HD اصلاح شده:", hd_url)
            if user_info.is_private:
                print("⚠️ اکانت خصوصی. اگر follower نیستی، ممکنه fail بشه.")
        except Exception as e:
            print("❌ instagrapi fail:", e)
            print("🔄 تلاش fallback...")

    # Fallback اگر instagrapi fail
    if not hd_url:
        hd_url = get_profile_pic_fallback(username, working_proxy, session)
        if hd_url:
            print("🔗 لینک HD از fallback:", hd_url)
        else:
            print("❌ هر دو روش fail. (بلاک یا private)")
            return

    # دانلود با Selenium
    img_bytes = download_with_selenium(hd_url, working_proxy)
    if not img_bytes:
        print("❌ دانلود نهایی fail.")
        return

    # چک کیفیت (دیباگ)
    with Image.open(io.BytesIO(img_bytes)) as im:
        print(f"✅ اندازه تصویر دانلود شده: {im.size} (هدف: 1080x1080 یا بالاتر)")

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