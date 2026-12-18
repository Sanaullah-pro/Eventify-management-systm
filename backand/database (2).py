
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv
import os

# Load database settings from .env
load_dotenv()

# Database configuration
DATABASE_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "eventify")
}


def get_database_connection():
    """
    Connect Python Flask application to MySQL database.
    """

    try:
        connection = mysql.connector.connect(
            **DATABASE_CONFIG
        )

        if connection.is_connected():
            return connection

    except Error as error:
        print("Database connection failed:", error)

    return None


def test_database_connection():
    """
    Check whether Eventify database is accessible.
    """

    connection = get_database_connection()

    if connection is not None:
        print("SUCCESS: Eventify database connected!")

        cursor = connection.cursor()

        cursor.execute("SHOW TABLES")

        tables = cursor.fetchall()

        print("\nTables found in Eventify database:")

        for table in tables:
            print("-", table[0])

        cursor.close()
        connection.close()

    else:
        print("ERROR: Could not connect to Eventify database.")


if __name__ == "__main__":
    test_database_connection()
