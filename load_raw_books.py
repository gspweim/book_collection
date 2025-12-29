import os
import mysql.connector
import json
from datetime import datetime
from book_functions import load_json_data 
import db_functions

# NOTE: If not using ISBN, but insstead using OL ids, put ID works in input file ex. OL17576481M works
def load_json_data(path, filename):
    file_path = os.path.join(path, filename)
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
            return data
    except Exception as e:
        print(f"Could not load file: {e}")
        
config_settings  = load_json_data(os.getcwd(),"config.json")
rooms_dir = config_settings['ROOMS_DIR']
db_config = config_settings['DB_CONFIG']
records = 0

# MySQL connection settings
DB_CONFIG = {
    'host': db_config['host'],
    'user': db_config['user'],
    'password': db_config['password'],
    'database': db_config['database']
}

# Path to the rooms directory
ROOMS_DIR = rooms_dir

db_functions.create_input_tables(DB_CONFIG)

# Process each .txt file in the /rooms directory
for filename in os.listdir(ROOMS_DIR):
    if filename.endswith('.txt'):
        room = os.path.splitext(filename)[0]
        filepath = os.path.join(ROOMS_DIR, filename)
        print(f"{filename}")
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                records = records +1
                parts = line.strip().split(maxsplit=2)
                if not parts:
                    continue  # skip empty lines

                # Parse the fields
                id_ = parts[0]
                id_type = parts[1] if len(parts) > 1 else 'isbn'
                title = parts[2] if len(parts) > 2 else ''

                # Insert into database
                db_functions.insert_raw_input(id_, id_type,title,room, DB_CONFIG)
# Commit and close connection
db_functions.commit_and_close()

print(f"All {records} records have been processed and saved to the database.")
