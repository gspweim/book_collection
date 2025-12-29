# a place to put common functions for this project
# Just load any json file put this first so can be used for config file
import os
import json
import requests
import traceback
import re
import pandas as pd
from datetime import datetime

def load_json_data(path, filename):
    file_path = os.path.join(path, filename)
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
            return data
    except Exception as e:
        print(f"Could not load file: {e}")
        
def log_error(book_id, id_type, room, error_message):
    error_log = open("errors.txt", "a")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    error_log.write(f"[{timestamp}] id: {book_id}, id_type: {id_type}, room: {room}, error: {error_message}\n")
    error_log.close()

def normalize_subject(subject):
    # 1. Lowercase and trim
    s = subject.strip().lower()

    # 2. Replace commas and slashes with spaces
    s = s.replace(",", " ").replace("/", " ")

    # 3. Collapse multiple spaces
    s = " ".join(s.split())

    # 4. Capitalize properly
    # Words that should NOT be capitalized unless first word
    small_words = {
        "and", "or", "the", "a", "an", "in", "of", "for", "to", "at",
        "by", "on", "from", "with"
    }

    words = s.split()
    capitalized_words = []

    for i, w in enumerate(words):
        # Preserve acronyms (2+ letters, all alphabetic)
        if w.isupper() and len(w) > 1:
            capitalized_words.append(w)
            continue

        # Capitalize first and last words always
        if i == 0 or i == len(words) - 1:
            capitalized_words.append(w.capitalize())
            continue

        # Capitalize normal words, lowercase connecting words
        if w in small_words:
            capitalized_words.append(w)
        else:
            capitalized_words.append(w.capitalize())

    return " ".join(capitalized_words)

def load_curated_subject_map(path="booksites/static/csv/curated_subject_mapping.csv"):
    df = pd.read_csv(path)

    # Normalize the "name" column using the same logic you use elsewhere
    df["normalized"] = df["name"].apply(normalize_subject)

    # Build lookup dictionary using normalized names as keys
    return {
        row["normalized"]: row["mapped_genre"]
        for _, row in df.iterrows()
    }

def get_works_authors(url, headers):
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        json_data = response.json()
        author = json_data.get("name")
        return author
    
