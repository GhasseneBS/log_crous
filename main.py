from datetime import datetime
import requests
from bs4 import BeautifulSoup
import time

# === Config Telegram ===
TELEGRAM_BOT_TOKEN = "8436229294:AAElVwPaGyS2seMy3oo-HLxvYwdQECu9tqM"
CHAT_ID = 6602972594

# === ZONES À SURVEILLER ===
ZONES = [
    {
        "name": "Paris",
        "url": "https://trouverunlogement.lescrous.fr/tools/42/search?bounds=2.224122_48.902156_2.4697602_48.8155755&locationName=Paris"
    }
    # {
        # "name": "Zone 2",
        # "url": "https://trouverunlogement.lescrous.fr/tools/42/search?bounds=1.891260717751147_49.16998204067978_2.2750955566183344_48.89672479492011"
    # }
]

# États globaux
previous_logements = {zone["name"]: set() for zone in ZONES}

# Pour le heartbeat
last_heartbeat_date = None

# Pour les stats quotidiennes (toutes zones confondues)
stats_date = None
total_new_today = 0
new_by_hour = {}  # ex: {9: 3, 10: 5, 14: 2}


def send_notification(message: str):
    api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    data = {
        "chat_id": CHAT_ID,
        "text": message
    }
    try:
        r = requests.post(api_url, data=data, timeout=10)
        r.raise_for_status()
        # Pas de log console en cas de succès pour garder la console propre
    except Exception as e:
        print(f"[ERROR] Erreur lors de l'envoi Telegram : {e}")

def send_heartbeat():
    global total_new_today, new_by_hour

    if new_by_hour:
        # Heure avec le plus de nouveaux logements (toutes zones confondues)
        peak_hour = max(new_by_hour, key=lambda h: new_by_hour[h])
        peak_count = new_by_hour[peak_hour]
        peak_text = (
            f"🕒 Pic de nouvelles publications à {peak_hour:02d}h00 "
            f"avec {peak_count} nouveaux logements."
        )
    else:
        peak_text = "🕒 Aucun nouveau logement détecté aujourd'hui pour le moment."

    message = (
        "✅ Heartbeat : le bot CROUS est toujours actif.\n\n"
        f"📊 Nouveaux logements détectés aujourd'hui (toutes zones) : {total_new_today}\n"
        f"{peak_text}"
    )

    send_notification(message)


def extract_logements(soup):
    logements = []
    logement_elements = soup.find_all(
        "li",
        class_="fr-col-12 fr-col-sm-6 fr-col-md-4 svelte-11sc5my fr-col-lg-4"
    )

    for element in logement_elements:
        try:
            link = element.find("h3", class_="fr-card__title").a["href"]
            price = element.find("li").text.strip()
            logements.append({
                "price": price,
                "link": f"https://trouverunlogement.lescrous.fr/{link}"
            })
        except Exception as e:
            print(f"[WARNING] Impossible d'extraire certains détails : {e}")

    return logements


def check_all_zones():
    """
    Vérifie toutes les zones définies dans ZONES,
    détecte les nouveaux logements par zone,
    et met à jour les stats globales.
    """
    global previous_logements, stats_date, total_new_today, new_by_hour

    now = datetime.now()
    today = now.date()

    # Reset des stats si on change de jour
    if stats_date is None or stats_date != today:
        stats_date = today
        total_new_today = 0
        new_by_hour = {}

    for zone in ZONES:
        zone_name = zone["name"]
        url = zone["url"]

        try:
            response = requests.get(url, timeout=10)
            soup = BeautifulSoup(response.text, 'html.parser')
            logements = extract_logements(soup)

            current_logements = set(
                (logement['price'], logement['link']) for logement in logements
            )

            prev_set = previous_logements.get(zone_name, set())

            if current_logements != prev_set:
                new_logements = current_logements - prev_set
                previous_logements[zone_name] = current_logements

                if new_logements:
                    nb_new = len(new_logements)

                    # Mise à jour des stats globales
                    total_new_today += nb_new
                    new_by_hour[now.hour] = new_by_hour.get(now.hour, 0) + nb_new

                    # Message par zone
                    message_lines = [
                        f"🏠 Nouveaux logements détectés - {zone_name} :\n"
                    ]
                    for price, link in new_logements:
                        message_lines.append(f"• Prix : {price}\n  Lien : {link}")

                    message = "\n".join(message_lines)
                    send_notification(message)

                    # Log console utile uniquement
                    print(f"[INFO] {nb_new} nouveaux logements - {zone_name}")
            # sinon : pas de changement -> aucun log
        except Exception as e:
            print(f"[ERROR] Erreur lors du traitement de {zone_name} : {e}")


if __name__ == "__main__":
    now = datetime.now()
    # Prépare et envoie un message Telegram au démarrage
    startup_msg = f"✅ Bot démarré à {now.strftime('%Y-%m-%d %H:%M:%S')}.\nSurveillance sur {len(ZONES)} zones :\n"
    for z in ZONES:
        startup_msg += f" - {z['name']}: {z['url']}\n"
    send_notification(startup_msg)

    # Log console minimal
    print(f"Bot démarré à {now.strftime('%Y-%m-%d %H:%M:%S')} — surveillance {len(ZONES)} zones.")
    time.sleep(2)

    last_heartbeat_date = None

    while True:
        check_all_zones()

        now = datetime.now()
        today = now.date()

        # Heartbeat chaque jour à 9h (heure locale de la machine)
        if now.hour == 9 and (last_heartbeat_date is None or last_heartbeat_date != today):
            send_heartbeat()
            last_heartbeat_date = today
            print("[INFO] Heartbeat quotidien envoyé.")
            try:
                # Envoi d'une notification concise après le heartbeat
                check_msg = f"🟢 Check post-heartbeat : script actif à {now.strftime('%Y-%m-%d %H:%M:%S')}"
                send_notification(check_msg)
            except Exception as e:
                print(f"[ERROR] Erreur lors de l'envoi du check post-heartbeat : {e}")

        # Pause plus longue pour ne pas spammer les requêtes / la console
        time.sleep(1)
# hist-note 2023-02-15 incremental update for gestion des timeouts
# hist-note 2023-02-15 incremental update for notifications Telegram
# hist-note 2023-02-18 incremental update for stabilite reseau
# hist-note 2023-09-04 incremental update for stabilite reseau
# hist-note 2024-01-08 incremental update for suivi des statistiques
# hist-note 2024-05-29 incremental update for notifications Telegram
# hist-note 2024-05-29 incremental update for notifications Telegram
# hist-note 2024-05-29 incremental update for stabilite reseau
# hist-note 2024-09-25 incremental update for monitoring des zones
# hist-note 2024-09-25 incremental update for notifications Telegram
# hist-note 2024-09-25 incremental update for suivi des statistiques
# hist-note 2024-11-18 incremental update for scraping des annonces
# hist-note 2025-07-07 incremental update for monitoring des zones
# hist-note 2025-10-30 incremental update for scraping des annonces
# hist-note 2026-01-06 incremental update for notifications Telegram
# hist-note 2026-01-27 incremental update for suivi des statistiques
# timeline-note 2023-09-25 update: scraping des annonces
# timeline-note 2023-09-27 update: gestion des timeouts
# timeline-note 2023-10-13 update: scraping des annonces
# timeline-note 2023-10-18 update: suivi des statistiques
# timeline-note 2023-10-20 update: gestion des timeouts
# timeline-note 2023-10-20 update: stabilite reseau
# timeline-note 2023-10-20 update: stabilite reseau
# timeline-note 2023-10-24 update: gestion des timeouts
# timeline-note 2023-11-02 update: gestion des timeouts
# timeline-note 2023-11-05 update: notifications Telegram
# timeline-note 2023-11-10 update: stabilite reseau
# timeline-note 2023-11-11 update: monitoring des zones
# timeline-note 2023-11-11 update: scraping des annonces
# timeline-note 2023-11-15 update: monitoring des zones
# timeline-note 2024-03-12 update: notifications Telegram
# timeline-note 2024-03-12 update: suivi des statistiques
# timeline-note 2024-03-13 update: notifications Telegram
# timeline-note 2024-05-13 update: suivi des statistiques
# timeline-note 2024-06-03 update: suivi des statistiques
# timeline-note 2024-09-07 update: suivi des statistiques
# timeline-note 2024-12-12 update: monitoring des zones
# timeline-note 2025-05-09 update: monitoring des zones
# timeline-note 2025-11-03 update: monitoring des zones
# timeline-note 2026-01-24 update: notifications Telegram
# timeline-note 2026-03-02 update: notifications Telegram
# timeline-note 2026-03-02 update: suivi des statistiques
# timeline-note 2026-03-18 update: gestion des timeouts
# timeline-note 2023-09-26 update: notifications Telegram
# timeline-note 2023-09-27 update: notifications Telegram
# timeline-note 2023-09-28 update: monitoring des zones
# timeline-note 2023-09-28 update: suivi des statistiques
# timeline-note 2023-10-02 update: notifications Telegram
# timeline-note 2023-10-15 update: monitoring des zones
# timeline-note 2023-11-06 update: monitoring des zones
# timeline-note 2023-11-07 update: stabilite reseau
# timeline-note 2024-05-11 update: scraping des annonces
# timeline-note 2024-05-27 update: notifications Telegram
# timeline-note 2024-05-27 update: stabilite reseau
# timeline-note 2025-07-08 update: suivi des statistiques
# timeline-note 2025-08-05 update: stabilite reseau
# timeline-note 2025-10-06 update: monitoring des zones
# timeline-note 2025-10-06 update: gestion des timeouts
# timeline-note 2026-02-18 update: notifications Telegram
# timeline-note 2026-02-19 update: suivi des statistiques
# timeline-note 2023-09-05 update: scraping des annonces
# timeline-note 2023-09-28 update: notifications Telegram
# timeline-note 2023-10-24 update: notifications Telegram
# timeline-note 2023-11-05 update: monitoring des zones
# timeline-note 2023-11-06 update: notifications Telegram
# timeline-note 2023-11-06 update: stabilite reseau
# timeline-note 2023-11-06 update: stabilite reseau
# timeline-note 2023-11-06 update: notifications Telegram
# timeline-note 2023-11-09 update: monitoring des zones
# timeline-note 2024-08-13 update: stabilite reseau
# timeline-note 2024-12-11 update: scraping des annonces
# timeline-note 2025-01-26 update: gestion des timeouts
# timeline-note 2025-02-28 update: notifications Telegram
# timeline-note 2025-09-23 update: gestion des timeouts
# timeline-note 2025-09-23 update: stabilite reseau
# timeline-note 2025-11-29 update: notifications Telegram
# timeline-note 2026-01-20 update: gestion des timeouts
# timeline-note 2026-01-23 update: scraping des annonces
# timeline-note 2026-03-16 update: monitoring des zones
