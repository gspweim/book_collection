import mysql.connector
import requests
import json
import os
import traceback
from datetime import datetime
from book_functions import load_json_data , log_error, normalize_subject, load_curated_subject_map, get_works_authors
import db_functions

config_settings  = load_json_data(os.getcwd(),"config.json")
db_config = config_settings['DB_CONFIG']
records = 0

# Database config
DB_CONFIG = {
    'host': db_config['host'],
    'user': db_config['user'],
    'password': db_config['password'],
    'database': db_config['database']
}

# Create tables we will load with Json
db_functions.create_json_tables(DB_CONFIG)
db_functions.create_static_tables(DB_CONFIG)

# Fetch data from raw_input
records = db_functions.get_raw_input();

# Headers for the request
headers = {
    'my_email': 'gspweim@gmail.com'
}

# Get the map
CURATED_MAP = load_curated_subject_map()
# Process each record
for record in records:
    book_id = record['id']
    id_type = record['id_type']
    room = record['room']

    # Construct API URL
    if id_type != "works":
        url = f"https://openlibrary.org/api/volumes/brief/{id_type}/{book_id}.json"
    else:
        url = f"https://openlibrary.org/books/{book_id}.json"
        
    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status()
        json_data = response.json()
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        log_error(book_id, id_type, room, f"API error: {str(e)}")
        continue

    # Insert into raw_json
    db_functions.insert_raw_json(book_id, id_type, room, json_data, DB_CONFIG)
    # now need to parse
    # get the ids for the sub tables first so we can do relationship
    # works calls have different xml format
    cover_small = None
    cover_medium = None
    cover_large = None
    cover_id = None
    if id_type != "works": 
        book_records = None  # Ensures it's defined even if an exception occurs
        try:
            book_records = json_data.get("records", {})
        except Exception as e:
            log_error(book_id, id_type, room, "API ERROR: No Book Records found: {e}")
        if not book_records:
            print(f"No book records found for {book_id} in room {room}")
            log_error(book_id, id_type, room, "API CALL: No Book Records found:")
        else:   
            for book_record in book_records.values():
                book_data = book_record.get("data", {})
                for publisher in book_data.get("publishers", []):
                    name = publisher.get("name")
                    if name:
                        publisher_id = db_functions.get_insert_publisher(name)
                cover_data = book_data.get("cover", {})
                cover_small = cover_data.get("small")
                cover_medium = cover_data.get("medium")
                cover_large = cover_data.get("large")
                cover_id = db_functions.insert_covers(cover_small, cover_medium, cover_large)
                subject_ids = []
                for subject in book_data.get("subjects", []):
                    name = subject.get("name")
                    if name:
                        curated_subject = CURATED_MAP.get(normalize_subject(name))
                        curated_subject_id = db_functions.get_curated_subject_id(curated_subject)
                        subject_id = db_functions.get_insert_subject(normalize_subject(name) , curated_subject_id) #need to make rray of subject ids
                        subject_ids.append(subject_id)
                author_ids = []
                for author in book_data.get("authors", []):
                    name = author.get("name")
                    if name:
                        author_id = db_functions.get_insert_author(name) #need to make rray of subject ids
                        author_ids.append(author_id)
                title = book_data.get("title")
                number_of_pages = book_data.get("number_of_pages")
                publish_date = book_data.get("publish_date")
                record_url = book_record.get("recordURL")
                new_book_id = db_functions.insert_book(book_id, title, number_of_pages, publish_date, record_url, publisher_id, cover_id, id_type, room)
                for subject_id in subject_ids:
                    try:
                        db_functions.insert_book_subjects(new_book_id,subject_id)
                    except Exception as e:
                            log_error(new_book_id, subject_id, room, f"API ERROR: dup record book_subjects, continuing {e}")
                for author_id in author_ids:
                    try:
                        db_functions.insert_book_authors(new_book_id,author_id)  
                    except Exception as e:
                            log_error(new_book_id, subject_id, room, f"API ERROR: dup record book authors, continuing {e}")   
                print(f"book added {new_book_id}")
    else:
        for name in json_data.get("publishers", []):
            publisher_id = db_functions.get_insert_publisher(name)
            #works doesn't appear to have easy data for covers
        subject_ids = []
        for name in json_data.get("genres", []):
            curated_subject = CURATED_MAP.get(normalize_subject(name))
            curated_subject_id = db_functions.get_curated_subject_id(curated_subject)
            subject_id = db_functions.get_insert_subject(name, curated_subject) 
            subject_ids.append(subject_id)
        author_ids = []
        for author in json_data.get("authors", []):
            key = author.get("key")
            url = f"https://openlibrary.org{key}.json"
            author_name = get_works_authors(url,headers)
            author_id = db_functions.get_insert_author(author_name)  #will need a lookup to find author name
            author_ids.append(author_id)
        title = json_data.get("title")
        number_of_pages = json_data.get("number_of_pages")
        publish_date = json_data.get("publish_date")
        record_url = json_data.get("key")
        covers = json_data.get("covers", [])
        #bug in below code, will only get last cover but don't think it matters
        for cid in covers:
            cover_small = f"https://covers.openlibrary.org/b/id/{cid}-S.jpg"
            cover_medium = f"https://covers.openlibrary.org/b/id/{cid}-M.jpg"
            cover_large = f"https://covers.openlibrary.org/b/id/{cid}-L.jpg"
            cover_id = db_functions.insert_covers(cover_small, cover_medium, cover_large)
        new_book_id = db_functions.insert_book(book_id, title, number_of_pages, publish_date, record_url, publisher_id, cover_id, id_type, room)
        for subject_id in subject_ids:
                db_functions.insert_book_subjects(new_book_id,subject_id)
        for author_id in author_ids:
                db_functions.insert_book_authors(new_book_id,author_id) 
        print(f"book added {book_id}")
    
db_functions.update_subject_rankings()
# Clean up
db_functions.erase_raw_data()
db_functions.commit_and_close()

