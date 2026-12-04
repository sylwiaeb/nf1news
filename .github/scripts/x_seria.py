"""Seria postów na X: jeden wpis dziennie z pliku .github/seria/*.json.

Każdy wpis ma datę (czas polski) i treść. Skrypt wysyła wpis na dziś,
a w pierwszej odpowiedzi link (pole "link"). Bez wpisu na dziś nic nie robi
(kod wyjścia 3). --proba tylko pokazuje treść.
"""
import argparse
import json
import os
import sys
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Warsaw")


def dlugosc_x(t):
    n = 0
    for ch in t:
        if ch in "‍️":
            continue
        o = ord(ch)
        if o <= 0x10FF or 0x2000 <= o <= 0x201F or 0x2032 <= o <= 0x2037:
            n += 1
        else:
            n += 2
    return n


def main():
    a = argparse.ArgumentParser()
    a.add_argument("plik")
    a.add_argument("--proba", action="store_true")
    a.add_argument("--dzien", help="RRRR-MM-DD, domyślnie dziś (czas polski)")
    args = a.parse_args()
    seria = json.load(open(args.plik, encoding="utf-8"))
    dzien = args.dzien or datetime.now(TZ).strftime("%Y-%m-%d")
    wpis = next((w for w in seria["wpisy"] if w["data"] == dzien), None)
    if not wpis:
        print(f"Brak wpisu serii na {dzien}.")
        sys.exit(3)
    tekst = unicodedata.normalize("NFC", wpis["tekst"])
    n = dlugosc_x(tekst)
    print(f"--- {dzien} ({n}/280) ---\n{tekst}\n--- komentarz ---\n{seria['link']}")
    if n > 280:
        print("Tekst za długi dla X.")
        sys.exit(1)
    if wpis.get("obraz") and not os.path.exists(wpis["obraz"]):
        print(f"Brak grafiki {wpis['obraz']}.")
        sys.exit(1)
    if args.proba:
        return

    import requests
    from requests_oauthlib import OAuth1
    keys = [os.environ.get(k) for k in
            ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET")]
    if not all(keys):
        print("Brak kluczy X w sekretach repozytorium.")
        sys.exit(1)
    auth = OAuth1(*keys)
    payload = {"text": tekst}
    if wpis.get("obraz"):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from x_post import upload_image
        media_id = upload_image(wpis["obraz"], wpis.get("alt", ""), auth)
        if not media_id:
            print("Nie udało się wysłać grafiki, przerywam.")
            sys.exit(1)
        payload["media"] = {"media_ids": [str(media_id)]}
    r = requests.post("https://api.x.com/2/tweets", json=payload, auth=auth, timeout=30)
    print(f"post: {r.status_code} {r.text}")
    if r.status_code >= 300:
        sys.exit(1)
    tweet_id = r.json()["data"]["id"]
    r = requests.post("https://api.x.com/2/tweets", auth=auth, timeout=30, json={
        "text": seria["link"], "reply": {"in_reply_to_tweet_id": tweet_id}})
    print(f"link w komentarzu: {r.status_code} {r.text}")
    # Post już poszedł, więc błąd samego linku nie może powodować ponownego wysłania.
    sys.exit(0)


if __name__ == "__main__":
    main()
