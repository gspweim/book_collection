import mysql.connector

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="biblio",
        password="2015unix",
        database="biblio"
    )