import os
import sys
import re
import feedparser
import psycopg2
from dotenv import load_dotenv

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(dotenv_path=os.path.join(ROOT_DIR, '.env'))


def upvote_count(entry_summary):
    try:
        match=re.search(r'upvotes:\s+(\d+)',entry_summary)
        if match:
            return int(match.group(1))
    except Exception:
        pass
    return 1

def collect_data():
    db_url=os.getenv("DATABASE_URL")
    if not db_url:
        print("Error : DATABASE_URL not detected")
        return
    
    db_conn=psycopg2.connect(db_url)
    cursor=db_conn.cursor()

    target_rss_url="https://www.reddit.com/r/developersIndia/.rss"
    print("Requesting raw streaming feed")

    parsed_feed=feedparser.parse(target_rss_url, agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64)')

    if not parsed_feed.entries:
        print("Ingestion halted")
        cursor.close()
        db_conn.close()
        return
    
    print(f"Discovered {len(parsed_feed.entries)} active threads")

    for entry in parsed_feed.entries:
        real_upvotes=upvote_count(entry.summary)
        clean_post_id=entry.id.split('_')[-1] if '_' in entry.id else entry.id

        cursor.execute(
             """
            INSERT INTO posts (post_id, title, body, upvotes, original_url)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (post_id) 
            DO UPDATE SET upvotes = EXCLUDED.upvotes;
            """,
            (clean_post_id,entry.title,entry.summary,real_upvotes,entry.link)
        )
        print("Value Stored")

        db_conn.commit()
        cursor.close()
        db_conn.close()
        print("Ingestion loop terminated . Database updated")

if __name__=="_main_":
    collect_data()
