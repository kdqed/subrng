import sys
import re
import urllib.parse
from playwright.sync_api import sync_playwright


def extract_subdomains(page, domain):
    html = page.content()
    pattern = re.compile(r'://([a-zA-Z0-9.-]+)')
    subdomains = set()
    for host in pattern.findall(html):
        host = host.lower().rstrip('.')
        if host.endswith(f".{domain}") and host != domain:
            subdomains.add(host)
    return subdomains


def get_content(page):
    while True:
        try:
            page.wait_for_load_state("domcontentloaded", timeout=5000)
            return page.content()
        except Exception:
            page.wait_for_timeout(1000)


def is_captcha(content):
    low = content.lower()
    return "detected unusual traffic" in low or "captcha" in low


def google_dork_subdomains(domain):
    found = set()
 
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
        })
 
        while True:
            exclusions = "".join(f" -site:{sub}" for sub in sorted(found))
            query = f"site:*.{domain}{exclusions}"
            url = f"https://www.google.com/search?q={query}"
 
            print(f"[*] Query: {query}", file=sys.stderr)
 
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_timeout(2000)
 
            content = get_content(page)
 
            # Wait for CAPTCHA to be solved if present
            if is_captcha(content):
                print("[!] CAPTCHA detected. Waiting...", file=sys.stderr)
                page.wait_for_url("**/search?**", timeout=0)
                page.wait_for_load_state("domcontentloaded")
                page.wait_for_timeout(1000)
                print("[*] CAPTCHA solved. Resuming...", file=sys.stderr)
 
            new_subs = extract_subdomains(page, domain) - found
 
            if not new_subs:
                print("[*] No new subdomains found. Done.", file=sys.stderr)
                break
 
            print(f"[+] Found: {new_subs}", file=sys.stderr)
            found |= new_subs
 
        browser.close()
 
    return found


def main() -> None:
    if len(sys.argv) < 2:
        print("Specify a domain: subrng <domain_name>")
        sys.exit()

    domain = sys.argv[1]
    subdomains = google_dork_subdomains(domain)

    for sub in sorted(subdomains):
        print(sub)
