import json
import os
import re
import requests
from bs4 import BeautifulSoup

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

GEBUEHR_PROZENT = 0.12
VERSAND_EINKAUF = 5.49
VERSAND_VERKAUF = 5.49

SUCHAUFTRAEGE = [
    {
        "name": "Nintendo Switch OLED",
        "url": "https://www.kleinanzeigen.de/s-nintendo-switch-oled/k0",
        "ziel_vk": 225,
        "min_gewinn": 30,
        "min_preis": 90
    },
    {
        "name": "Sony WH-1000XM4",
        "url": "https://www.kleinanzeigen.de/s-sony-wh-1000xm4/k0",
        "ziel_vk": 165,
        "min_gewinn": 25,
        "min_preis": 55
    },
    {
        "name": "Apple AirPods Pro 2",
        "url": "https://www.kleinanzeigen.de/s-airpods-pro-2/k0",
        "ziel_vk": 165,
        "min_gewinn": 25,
        "min_preis": 60
    }
]

BLACKLIST = [
    "defekt", "kaputt", "suche", "tausche", "ovp", "karton", "leer",
    "hülle", "case", "ersatzteil", "bastler", "einzeln", "links", "rechts",
    "displaybruch", "fehler", "ohne akku", "ladecase"
]

SEEN_FILE = "gesehene_deals.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept-Language": "de-DE,de;q=0.9"
}

def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r") as f:
            return set(json.load(f))
    return set()

def save_seen(seen_set):
    with open(SEEN_FILE, "w") as f:
        json.dump(list(seen_set)[-500:], f)

def send_telegram(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "HTML"}
    r = requests.post(url, json=payload, timeout=10)
    if r.status_code != 200:
        print(f"⚠️ Telegram-Fehler: {r.text}")

def parse_price(price_text):
    clean = re.sub(r"[^\d]", "", price_text)
    return int(clean) if clean else None

def check_deals():
    seen = load_seen()
    neue_deals = 0
    geblockt = 0

    for job in SUCHAUFTRAEGE:
        try:
            resp = requests.get(job["url"], headers=HEADERS, timeout=15)
            if resp.status_code != 200:
                print(f"⚠️ Status {resp.status_code} bei {job['name']}")
                geblockt += 1
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            for ad in soup.select("article.aditem"):
                ad_id = ad.get("data-adid")
                if not ad_id or ad_id in seen:
                    continue

                title_el = ad.select_one("a.ellipsis")
                price_el = ad.select_one("p.aditem-main--middle--price-shipping--price")
                if not title_el or not price_el:
                    continue

                titel = title_el.get_text(strip=True)
                preis = parse_price(price_el.get_text(strip=True))
                seen.add(ad_id)

                if not preis or preis < job["min_preis"]:
                    continue
                if any(bad in titel.lower() for bad in BLACKLIST):
                    continue

                gebuehr = round(job["ziel_vk"] * GEBUEHR_PROZENT, 2)
                reingewinn = round(job["ziel_vk"] - preis - VERSAND_EINKAUF - VERSAND_VERKAUF - gebuehr, 2)

                if reingewinn >= job["min_gewinn"]:
                    link = "https://www.kleinanzeigen.de" + title_el.get("href", "")
                    kauf_text = (
                        f"Hallo, ist das Angebot noch da? Wenn alles einwandfrei funktioniert, "
                        f"würde ich es direkt für {preis} € inkl. Versand über PayPal Käuferschutz "
                        f"oder Sicher bezahlen nehmen. LG"
                    )
                    msg = (
                        f"🔥 <b>DEAL GEFUNDEN: {job['name']}</b>\n\n"
                        f"📦 <b>Titel:</b> {titel}\n"
                        f"💶 <b>Einkauf:</b> {preis} €\n"
                        f"🎯 <b>Ziel-VK:</b> {job['ziel_vk']} €\n"
                        f"💰 <b>Erwarteter Reingewinn: +{reingewinn} €</b>\n\n"
                        f"🔗 <a href='{link}'>Zur Anzeige öffnen</a>\n\n"
                        f"📋 <b>Copy-Paste Nachricht:</b>\n<code>{kauf_text}</code>"
                    )
                    send_telegram(msg)
                    neue_deals += 1
        except Exception as e:
            print(f"Fehler bei {job['name']}: {e}")

    save_seen(seen)
    print(f"Scan fertig. Neue Deals: {neue_deals} | Geblockt: {geblockt}")

    if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
        status = "⚠️ Kleinanzeigen blockt Server-IP" if geblockt == len(SUCHAUFTRAEGE) else "✅ Verbindung zu Kleinanzeigen klappt!"
        send_telegram(f"☁️ <b>Cloud-Bot Test fertig!</b>\n{status}\nLäuft ab jetzt automatisch alle 10 Minuten.")

if __name__ == "__main__":
    check_deals()
