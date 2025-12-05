import feedparser
import smtplib
import os
import datetime
import google.generativeai as genai
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from time import mktime

# --- KONFIGURATION ---

# API Keys und Zugangsdaten aus den Environment Variables laden (für GitHub Secrets)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
EMAIL_SENDER = os.environ.get("EMAIL_USER")
EMAIL_PASSWORD = os.environ.get("EMAIL_PASSWORD") # Das muss ein App-Passwort sein!
EMAIL_RECEIVER = os.environ.get("EMAIL_RECEIVER")

# Konfiguration des KI-Modells
genai.configure(api_key=GEMINI_API_KEY)
# Nutzung von Gemini 2.5 Flash wie gewünscht
model = genai.GenerativeModel('gemini-2.5-flash')

# Die Feed-Liste basierend auf deiner Tabelle
FEEDS = [
    {"name": "Deutsches Schulportal", "url": "https://deutsches-schulportal.de/feed/", "prio": 10, "context": "Didaktische Trends"},
    {"name": "News4Teachers", "url": "https://www.news4teachers.de/feed/", "prio": 9, "context": "Emotions-Radar (Wut, Streiks)"},
    {"name": "Materialwiese", "url": "https://materialwiese.de/feed", "prio": 10, "context": "Bedürfnis-Check Grundschule"},
    {"name": "Frau Locke", "url": "https://fraulocke-grundschultante.de/feed", "prio": 10, "context": "Differenzierungs-Monitor"},
    {"name": "Halbtagsblog", "url": "https://halbtagsblog.de/feed", "prio": 8, "context": "Methoden & Lehrergesundheit"},
    {"name": "Ideenreise Blog", "url": "https://ideenreise-blog.de/feed", "prio": 9, "context": "Saisonales Marketing"},
    {"name": "Lehrer-Online", "url": "https://www.lehrer-online.de/rss-materialien-allgemein.xml", "prio": 8, "context": "Konkurrenz-Radar"},
    {"name": "Bildungsklick", "url": "https://bildungsklick.de/feed.rss", "prio": 7, "context": "B2B & Politik"},
    # HINWEIS: GEW und VBE haben oft regionale Feeds. Hier Platzhalter verwenden oder spezifizieren.
    {"name": "GEW Bund", "url": "https://www.gew.de/rss", "prio": 6, "context": "Konflikt-Monitor"}, 
    {"name": "VBE Bund", "url": "https://www.vbe.de/rss", "prio": 7, "context": "Daten & Umfragen"},
    {"name": "DPhV", "url": "https://www.dphv.de/feed/", "prio": 8, "context": "Gymnasium-Spezialist"},
    {"name": "Betzold Blog", "url": "https://www.betzold.de/blog/feed/", "prio": 8, "context": "Handels-Benchmark"},
    {"name": "LCH (Schweiz)", "url": "https://www.lch.ch/rss", "prio": 9, "context": "Schweizer Standespolitik"}, # URL prüfen!
    {"name": "SRF Wissen", "url": "https://www.srf.ch/wissen/technik/rss", "prio": 7, "context": "Gesellschafts-Trend CH"},
    {"name": "Der Standard Inland", "url": "https://www.derstandard.at/rss/inland", "prio": 7, "context": "Diskurshoheit AT"},
    {"name": "Die Presse Bildung", "url": "https://www.diepresse.com/rss/bildung", "prio": 6, "context": "Konservativer Gegenpol AT"},
    {"name": "Medienpädagogik Praxis", "url": "https://www.medienpaedagogik-praxis.de/feed/", "prio": 8, "context": "Digital-Nische & OER"},
]

def get_todays_articles():
    """Holt Artikel, die heute veröffentlicht wurden."""
    today = datetime.date.today()
    collected_articles = []
    
    print(f"Starte Feed-Abruf für Datum: {today}")

    for feed in FEEDS:
        try:
            d = feedparser.parse(feed["url"])
            if d.bozo:
                print(f"WARNUNG: Problem mit Feed {feed['name']} - {d.bozo_exception}")
                continue

            for entry in d.entries:
                # Datum parsen
                published_time = None
                if hasattr(entry, 'published_parsed'):
                    published_time = entry.published_parsed
                elif hasattr(entry, 'updated_parsed'):
                    published_time = entry.updated_parsed
                
                if published_time:
                    dt_object = datetime.date.fromtimestamp(mktime(published_time))
                    
                    if dt_object == today:
                        collected_articles.append({
                            "source": feed["name"],
                            "context": feed["context"],
                            "title": entry.title,
                            "link": entry.link,
                            "summary": entry.summary if hasattr(entry, 'summary') else "Keine Vorschau verfügbar."
                        })
        except Exception as e:
            print(f"FEHLER bei {feed['name']}: {e}")
            
    return collected_articles

def generate_analysis(articles):
    """Sendet die Artikel an Gemini zur Analyse."""
    if not articles:
        return None

    # Datenaufbereitung für den Prompt
    articles_text = ""
    for i, art in enumerate(articles, 1):
        articles_text += f"{i}. [{art['source']}] ({art['context']}): {art['title']}\n   Inhalt: {art['summary'][:300]}...\n   Link: {art['link']}\n\n"

    # Der Prompt
    prompt = f"""
    Du bist ein strategischer Berater für einen Lehrmittelverlag in der DACH-Region. Deine Aufgabe ist es, aus den heutigen Nachrichten konkrete vertriebliche und marketingrelevante Erkenntnisse abzuleiten.

    Hier sind die heutigen Artikel aus relevanten Quellen (Blogs, Ministerien, Konkurrenz):
    
    {articles_text}

    ---
    
    ANALYSE-AUFTRAG:
    Erstelle ein "Daily Intelligence Briefing".
    
    1. **Executive Summary:** Was bewegt die Lehrerzimmer heute? (Max 3 Sätze).
    2. **Pain Points & Emotionen:** Wo gibt es Frust, Angst oder Überforderung bei Lehrkräften, den wir mit unseren digitalen Produkten lösen können?
    3. **Themen-Radar:** Welche Themen trenden gerade (z.B. KI, Inklusion, bestimmte Feiertage), für die wir sofort Marketing-Kampagnen starten sollten?
    4. **Wettbewerb & Politik:** Gibt es neue Erlasse oder Konkurrenzprodukte, auf die wir reagieren müssen?
    5. **Handlungsempfehlung:** Formuliere 2-3 konkrete Ideen für Social Media Posts oder Newsletter-Betreffzeilen basierend auf den heutigen News.

    Antworte professionell, prägnant und handlungsorientiert auf Deutsch. Formatieren mit Markdown.
    """

    response = model.generate_content(prompt)
    return response.text

def send_email(analysis_text, article_count):
    """Sendet die Analyse per E-Mail."""
    msg = MIMEMultipart()
    msg['From'] = EMAIL_SENDER
    msg['To'] = EMAIL_RECEIVER
    msg['Subject'] = f"🎓 Daily EdTech Briefing: {datetime.date.today()} ({article_count} Artikel)"

    # HTML Body mit Markdown-to-HTML (einfach gehalten) oder Plain Text
    # Hier nutzen wir einfaches HTML-Formatting für den Gemini-Output
    html_content = f"""
    <html>
      <body>
        <h2>Daily EdTech Intelligence</h2>
        <p>Heute wurden <strong>{article_count}</strong> relevante Artikel gefunden.</p>
        <hr>
        <div style="font-family: Arial, sans-serif; white-space: pre-wrap;">
          {analysis_text}
        </div>
        <hr>
        <p><small>Generiert mit Gemini 2.5 Flash via GitHub Actions.</small></p>
      </body>
    </html>
    """
    
    msg.attach(MIMEText(html_content, 'html'))

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        text = msg.as_string()
        server.sendmail(EMAIL_SENDER, EMAIL_RECEIVER, text)
        server.quit()
        print("E-Mail erfolgreich versendet.")
    except Exception as e:
        print(f"Fehler beim Senden der E-Mail: {e}")

if __name__ == "__main__":
    if not GEMINI_API_KEY:
        print("Fehler: GEMINI_API_KEY nicht gesetzt.")
        exit(1)

    articles = get_todays_articles()
    
    if articles:
        print(f"{len(articles)} Artikel von heute gefunden. Starte Analyse...")
        analysis = generate_analysis(articles)
        send_email(analysis, len(articles))
    else:
        print("Keine Artikel von heute gefunden. Keine E-Mail gesendet.")
