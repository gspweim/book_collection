import mysql.connector
import requests
import json
import os
import traceback
from datetime import datetime
from book_functions import log_error

conn = None
cursor = None

def create_input_tables(DB_CONFIG):
    global conn,cursor
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    # Create the table if it doesn't exist
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS raw_input (
        id VARCHAR(255),
        id_type VARCHAR(255),
        title TEXT,
        room VARCHAR(255),
        date_loaded DATETIME,
        PRIMARY KEY (id, id_type)
    )
    """)
    
def create_json_tables(DB_CONFIG):
    # create the tables that are filled from the json
    global conn,cursor
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)
    
    # Create the table if it doesn't exist
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS raw_json (
        id VARCHAR(255),
        id_type VARCHAR(50),
        room VARCHAR(255),
        whole_json JSON,
        date_loaded DATETIME,
        PRIMARY KEY (id, id_type)
    )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS books (
    id INT AUTO_INCREMENT PRIMARY KEY,
    book_key VARCHAR(255),
    id_type VARCHAR(50),
    title TEXT,
    number_of_pages INT,
    publish_date VARCHAR(100),
    record_url TEXT,
    publisher_id INT,
    cover_id INT, 
    room VARCHAR(255),
    book_shelf VARCHAR(255),
    shelf VARCHAR(255)
        )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS publishers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) UNIQUE
        )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS subjects (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) UNIQUE,
    url TEXT,
    ranking INT, 
    curated_id INT
        )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS book_subjects (
    book_key VARCHAR(255),
    subject_id INT,
    PRIMARY KEY (book_key, subject_id)
        )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS authors (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) UNIQUE,
    url TEXT
        )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS book_authors (
    book_key VARCHAR(255),
    author_id INT,
    PRIMARY KEY (book_key, author_id)
        )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS covers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    small_url TEXT,
    medium_url TEXT,
    large_url TEXT
        )
    """)
    
    conn.commit()

def create_static_tables(DB_CONFIG):
    global conn,cursor
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    # Create the table if it doesn't exist
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS errors (
        id VARCHAR(255),
        id_type VARCHAR(255),
        error_message TEXT,
        room VARCHAR(255),
        date_loaded DATETIME,
        PRIMARY KEY (date_loaded)
    )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS curated_subjects (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) UNIQUE
        )
    """)
    
    names = [
        "Fantasy",
        "Science Fiction",
        "Fiction (General / Literary)",
        "Mystery / Thriller / Crime",
        "Romance",
        "Horror",
        "Adventure",
        "History",
        "Military / War",
        "Politics / Government",
        "Law",
        "Science & Mathematics",
        "Technology / Engineering",
        "Biography / Memoir",
        "Children’s / Juvenile",
        "Young Adult",
        "Poetry",
        "Plays / Drama",
        "Art / Photography",
        "Religion / Philosophy"
    ]
    
    cursor.executemany(
        "INSERT IGNORE INTO curated_subjects (name) VALUES (%s)",
        [(name,) for name in names]
    )
    conn.commit()
    
def insert_raw_input(id_, id_type,title,room,DB_CONFIG):
    global conn,cursor
    if conn is None:
        print("conn is None: So initialzing in insert")
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
    try:   
        cursor.execute("""
        INSERT INTO raw_input (id, id_type, title, room, date_loaded)
        VALUES (%s, %s, %s, %s, %s)
        """, (id_, id_type, title, room, datetime.now()))
    except Exception as e:
        print(f"Error inserting into raw_input: {e}")
        log_error(id_, id_type, room, f"DB insert error raw_input: {str(e)}")

def insert_raw_json(book_id, id_type, room,json_data, DB_CONFIG):
    global conn,cursor
    if conn is None:
        print("conn is None: So initialzing in insert")
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO raw_json (id, id_type, room, whole_json, date_loaded)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE whole_json = VALUES(whole_json), date_loaded = VALUES(date_loaded)
        """, (
            book_id,
            id_type,
            room,
            json.dumps(json_data),
            datetime.now()
        ))
        conn.commit()
        print(f"Saved JSON for {id_type}:{book_id}")
    except Exception as e:
        print(f"DB insert error for raw_json {book_id}: {e}")
        log_error(book_id, id_type, room, f"DB insert error raw_json: {str(e)}")
            
def insert_book_subjects(book_id, subject_id):
    global conn,cursor

    try:
        cursor.execute("INSERT INTO book_subjects (book_key, subject_id ) VALUES (%s, %s)",(book_id,subject_id))
        id = cursor.lastrowid
    except Exception as e:
        print(f"DB insert error for book_subjecs {book_subjects}: {e}")
        log_error(book_id, id_type, "", f"DB insert error book_subjects: {str(e)}")
        
    return id

def insert_book_authors(book_id, author_id):
    global conn,cursor

    try:
        cursor.execute("INSERT INTO book_authors (book_key, author_id ) VALUES (%s, %s)",(book_id,author_id))
        id = cursor.lastrowid
    except Exception as e:
        print(f"DB insert error for book_authors {book_id}: {e}")
        log_error(book_id, id_type, "",f"DB insert error book_authors: {str(e)}")
        
    return id

def insert_book(book_key, title, number_of_pages, publish_date, record_url, publisher_id, cover_id, id_type, room):
    global conn,cursor
    
    try:
        cursor.execute("INSERT INTO books (book_key, title, number_of_pages, publish_date, record_url, publisher_id, cover_id, id_type, room) VALUES (%s, %s , %s, %s , %s, %s , %s, %s, %s)" ,(book_key, title, number_of_pages, publish_date, record_url, publisher_id, cover_id, id_type, room))
        id = cursor.lastrowid
    except Exception as e:
        print(f"DB insert error for book {book_key}: {e}")
        log_error(book_key,0 ,"", f"DB insert error Book: {str(e)}")
        
    return id
        
def get_raw_input():
    # Fetch data from raw_input
    global conn,cursor
    if conn is None:
        print("conn is None: So initialzing in SELECT")
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
    cursor.execute("SELECT id, id_type, room FROM raw_input")
    records = cursor.fetchall()
    return records

def get_insert_publisher(name):
    #if name found, return id, othersiwse select and return id    
    global conn,cursor
    cursor.execute("SELECT id FROM publishers WHERE name = %s",(name,))
    row = cursor.fetchone()
    if row:
        id = row['id']
    else:
        cursor.execute("INSERT INTO publishers (name) VALUES (%s)", (name,))
        id = cursor.lastrowid
    
    return id

def get_insert_subject(name, curated_subject_id):
    #if name found, return id, othersiwse select and return id    
    global conn,cursor
    cursor.execute("SELECT id FROM subjects WHERE name = %s",(name,))
    row = cursor.fetchone()
    if row:
        id = row['id']
    else:
        cursor.execute("INSERT INTO subjects (name, curated_id) VALUES (%s, %s)", (name, curated_subject_id))
        id = cursor.lastrowid
    
    return id

def get_insert_author(name):
    #if name found, return id, othersiwse select and return id    
    global conn,cursor
    cursor.execute("SELECT id FROM authors WHERE name = %s",(name,))
    row = cursor.fetchone()
    if row:
        id = row['id']
    else:
        cursor.execute("INSERT INTO authors (name) VALUES (%s)", (name,))
        id = cursor.lastrowid
    
    return id

def get_curated_subject_id(curated_subject):
    global conn,cursor
    cursor.execute("SELECT id FROM curated_subjects WHERE name = %s",(curated_subject,))
    row = cursor.fetchone()
    if row:
        id = row['id']
    else:
        id = False
    
    return id
    
def insert_covers(small_url,medium_url,large_url):
    #won't be shared between books, so just straignt insert
    global conn,cursor
    cursor.execute("INSERT INTO covers (small_url, medium_url, large_url) VALUES (%s,%s,%s)", (small_url,medium_url,large_url))
    id = cursor.lastrowid
    return id

def update_subject_rankings():
    global conn,cursor
    # Count how many books belong to each subject
    cursor.execute("""
        SELECT s.id as subject_id, COUNT(bs.book_key) AS book_count
        FROM subjects s
        LEFT JOIN book_subjects bs ON s.id = bs.subject_id
        GROUP BY s.id
        ORDER BY book_count DESC, s.name ASC
    """)
    subject_counts = cursor.fetchall()

    # Assign ranking 1,2,3… regardless of ties
    rank = 1
    # for subject_id, _ in subject_counts:
    for row in subject_counts:
        # Access individual columns within the row (which is a tuple)
        subject_id = row['subject_id']
        # column2_value = row[1]
        # print(f"Column 1: {column1_value}, Column 2: {column2_value}")
        cursor.execute(
            "UPDATE subjects SET ranking = %s WHERE id = %s",
            (rank, subject_id)
        )
        rank += 1
    
def erase_raw_data():
    global conn, cursor
    try:
        # Delete raw_input
        cursor.execute("DELETE FROM raw_input")
        deleted_input = cursor.rowcount if cursor.rowcount is not None else -1

        # Delete raw_json
        cursor.execute("DELETE FROM raw_json")
        deleted_json = cursor.rowcount if cursor.rowcount is not None else -1

        conn.commit()

        print(f"Deleted {deleted_input} rows from raw_input")
        print(f"Deleted {deleted_json} rows from raw_json")

    except Exception as e:
        # show detailed traceback and repr of the exception
        print("Error erasing raw data:", repr(e))
        traceback.print_exc()
        try:
            conn.rollback()
        except Exception:
            pass

        
def commit_and_close():
    global conn,cursor
    conn.commit()
    cursor.close()
    conn.close()