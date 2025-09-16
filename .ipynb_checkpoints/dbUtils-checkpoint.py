import psycopg2
from datetime import datetime
from config import *
import requests
from fastapi import HTTPException
from logger_setup import logger
from psycopg2 import IntegrityError

import uuid
from psycopg2.extras import Json
from dotenv import load_dotenv

load_dotenv(override=True)




dbConfigs = DbConfigs()

def establish_connection():
    """Establishes a connection to the database.

    Returns:
        psycopg2.extensions.connection: A connection object representing a connection to the PostgreSQL database.

    Raises:
        ConnectionError: If the connection to the database fails.
    """
    # print(dbConfigs.dbuser, dbConfigs.host, dbConfigs.dbname, dbConfigs.password, dbConfigs.port)
    try:

        conn = psycopg2.connect(host= dbConfigs.host, dbname = dbConfigs.dbname, user= dbConfigs.dbuser,
                            password = dbConfigs.password, port=dbConfigs.port)
        logger.info("Connected with DB.....")
        return conn
    except Exception as e:
        logger.critical(f"Failed to connect with DB!!! Error: {e}")
        raise ConnectionError(e)
    
    
def close_connection(conn):
    """Closes the database connection.

    Args:
        conn: The database connection object to be closed.

    Returns:
        None
    """

    cur = conn.cursor()
    cur.close()
    conn.close()


def create_table(conn):

    """Creates a table named USERS in the database if it does not already exist.

    Args:
        conn: The database connection object.

    Returns:
        None
    """

    cur = conn.cursor()
    cur.execute(""" Create table if not exists USERS (
                username varchar(255) primary key,
                lastDownload timestamp,
                downloadedSince timestamp,
                userType varchar(255),
                isNew BOOL
                )
                """)
    conn.commit()

def insert_user(conn, username, lastDownload=None, downloadedSince='2024-01-01', userType="normal" , isNew= True):
    """Inserts a user into the USERS table in the database.

        Args:
            conn: The database connection object.
            username (str): The username of the user to insert.
            lastDownload (str, optional): The timestamp of the last download. Defaults to None.
            downloadedSince (str, optional): The timestamp indicating when the user was downloaded. Defaults to '2024-01-01'.
            userType (str, optional): The type of user. Defaults to "normal".
            isNew (bool, optional): Indicates if the user is new. Defaults to True.

        Returns:
            dict: A dictionary containing a detail message indicating the user was added.
            
        Raises:
            ValueError: If the username is not valid.
            IntegrityError: If a duplicate value is inserted.
            Exception: If an unexpected error occurs.
        """

    res = requests.get(f"https://www.instagram.com/{username}/")
    if "Followers"  not in res.text:
        logger.debug(f"usernameError: {username} not found!")
        raise ValueError(f"usernameError: {username} not found!")
    
    try: 
        if not lastDownload:
            lastDownload = downloadedSince
        cur = conn.cursor()
        command = f"insert into USERS (username, lastDownload, downloadedSince, userType, isNew) VALUES ('{username}','{lastDownload}', '{downloadedSince}', '{userType}', '{isNew}' )"
        cur.execute(command)
        conn.commit()
    except IntegrityError as e:
        logger.debug("Duplicate Value inserted...")
        raise IntegrityError(f"{username} already exits!")

    except Exception as e:
        raise Exception(str(e))

    return {"detail": f"{username} Added"}


def create_history_table(conn):
    
    """Creates a history table in the database if it does not already exist.

    Args:
        conn: The database connection object. Default runType: newUserPosts, recentPosts

    Returns:
        None
        
    """
    cur = conn.cursor()
    cur.execute(""" Create table if not exists history (
                id SERIAL primary key,
                runType VARCHAR(20),
                startTime timestamp NULL,
                endTime timestamp NULL,
                userCount INTEGER DEFAULT 0,
                postCount INTEGER  DEFAULT 0,
                updateCount INTEGER  DEFAULT NULL,
                imageCount INTEGER  DEFAULT 0,
                isCompleted BOOL DEFAULT FALSE 
                )
                """)
    conn.commit()

def insert_history(conn, runType="recentPosts"):
    """Inserts a record into the history table in the database.

    Args:
        conn: The database connection object.
        runType (str, optional): The type (newUserPosts,recentPosts ) of run. Defaults to "recentPosts".

    Returns:
        int: The ID of the inserted record.
    """

    cur = conn.cursor()
    command = f"""
            INSERT INTO history
            (runType, startTime)
            VALUES ('{runType}', '{datetime.now()}')
            RETURNING id;
        """
    cur.execute(command)
    inserted_id = cur.fetchone()[0]
    conn.commit()
    logger.info(f"inserted {runType} to history...")
    return inserted_id


def update_history(conn, id, endTime, userCount=0, postCount=0, updateCount=0, imageCount=0, isCompleted = False):
    """Updates the history table in the database with the provided data.

    Args:
        conn: The database connection object.
        id (int): The ID of the history record to update.
        endTime (str): The timestamp indicating when the operation ended.
        userCount (int, optional): The number of users processed. Defaults to 0.
        postCount (int, optional): The number of posts processed. Defaults to 0.
        updateCount (int, optional): The number of updates performed for recent posts. Defaults to 0.
        imageCount (int, optional): The number of images uploaded to S3 bucket. Defaults to 0.
        isCompleted (bool, optional): Indicates if the operation is completed. Defaults to False.

    Returns:
        None
    """

    cur = conn.cursor()
    command = f"""
            UPDATE history
            SET endTime = '{endTime}', userCount = {userCount}, postCount = {postCount}, 
            updateCount = {updateCount}, imageCount = {imageCount}, isCompleted = {isCompleted}
            WHERE id = {id};
        """
    cur.execute(command)
    conn.commit()






def update_lastDownload(conn, username, lastDownload):
    """Updates the lastDownload field for a user in the USERS table.

    Args:
        conn: The database connection object.
        username (str): The username of the user to update.
        lastDownload (str): The timestamp of the last download.

    Returns:
        None
    """

    cur = conn.cursor()
    query = f"UPDATE USERS set lastDownload ='{lastDownload}' where username='{username}'"
    cur.execute(query)
    conn.commit() 


def make_user_old(conn, username):
    """Updates the isNew field to False for a user in the USERS table, marking the user as old.

    Args:
        conn: The database connection object.
        username (str): The username of the user to update.

    Returns:
        None
    """
    cur = conn.cursor()
    query = f"UPDATE USERS set isNew ='{False}' where username='{username}'"
    cur.execute(query)
    conn.commit()


def get_all_users(conn):
    """Retrieves all usernames from the USERS table in the database.

    Args:
        conn: The database connection object.

    Returns:
        list: A list of usernames retrieved from the database.
    """

    cur = conn.cursor()
    query = "SELECT username FROM USERS"
    cur.execute(query)
    users = cur.fetchall()
    return users


def get_new_users(conn):
    """Retrieves usernames and downloadedsince timestamps for new users from the USERS table in the database.

    Args:
        conn: The database connection object.

    Returns:
        list: A list of tuples containing usernames and last download timestamps for new users.
    """
    try:
        cur = conn.cursor()
        query = "SELECT username, downloadedsince FROM USERS WHERE isNew = %s"
        cur.execute(query, (True,))
        users = cur.fetchall()
        logger.info(f"Extracted {len(users)} new users from DB...")
    except Exception as e:
        logger.critical(f"get_new_users: {e}")
        raise Exception
    return users


def get_existing_users(conn):
    """Retrieves usernames and last download timestamps for existing users from the USERS table in the database.

    Args:
        conn: The database connection object.

    Returns:
        list: A list of tuples containing usernames and last download timestamps for existing users.
    """

    cur = conn.cursor()
    query = "SELECT username, lastDownload FROM USERS WHERE isNew = %s"
    cur.execute(query, (False,))
    users = cur.fetchall()
    return users


def get_users_from_category(conn, category):
    """Retrieves users from a specific category from the USERS table in the database.

    Args:
        conn: The database connection object.
        category (str): The category of users to retrieve.

    Returns:
        list: A list of tuples containing user information from the specified category.
    """

    cur = conn.cursor()
    query = f"SELECT * FROM USERS where userCategory='{category}'"
    cur.execute(query)
    users = cur.fetchall()
    return users


def insert_insta_raw_post(conn, data, is_tagged=False ):

    cur = conn.cursor()
    data['id'] = uuid.uuid4().hex
    data['is_tagged'] = is_tagged

    # Define the SQL command
    command = """
        INSERT INTO "INSTAGRAM-DATA-RAW"
        (id, post_ref, is_tagged, data)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (post_ref) DO NOTHING;;
    """
    
    # Prepare the data for insertion
    values = (
        data['id'],
        data["post_ref"],
        data['is_tagged'],
        Json(data)
    )
    
    # Execute the command
    cur.execute(command, values)
    conn.commit()


def create_raw_data_table(conn):

    """Creates a table named INSTAGRAM-DATA-RAW in the database if it does not already exist.

    Args:
        conn: The database connection object.

    Returns:
        None
    """

    cur = conn.cursor()
    cur.execute("""
            CREATE TABLE IF NOT EXISTS "INSTAGRAM-DATA-RAW" (
                id UUID PRIMARY KEY,
                post_ref text,
                is_tagged BOOL,
                data JSON
            );
            """)
    conn.commit()

def check_raw_post_exists(conn, post_id):
    cur = conn.cursor()
    
    # Define the SQL command to check if the post exists
    command = """
    SELECT EXISTS(
        SELECT 1
        FROM "INSTAGRAM-DATA-RAW"
        WHERE post_ref = %s
    );
    """
    
    # Execute the command
    cur.execute(command, (post_id,))
    
    # Fetch the result
    exists = cur.fetchone()[0]
    
    # Close the cursor
    cur.close()
    
    return exists

def get_data_by_post_ref(conn, post_ref):
    """Fetches the data field for a given post_ref in the INSTAGRAM-DATA-RAW table.

    Args:
        conn: The database connection object.
        post_ref (str): The post reference to fetch data for.

    Returns:
        dict: The data field as a dictionary if found, None otherwise.
    """
    cur = conn.cursor()
    query = "SELECT data FROM \"INSTAGRAM-DATA-RAW\" WHERE post_ref = %s"
    cur.execute(query, (post_ref,))
    result = cur.fetchone()
    cur.close()
    
    if result:
        return result[0]
    return None
 

def insert_insta_tagged_data(conn, data):

    cur = conn.cursor()
    data['id'] = uuid.uuid4().hex

    # Define the SQL command
    command = """
        INSERT INTO "INSTAGRAM-DATA-TAGGED"
        (id, data)
        VALUES (%s, %s);
    """
    
    # Prepare the data for insertion
    values = (
        data['id'],
        Json(data)
    )
    
    # Execute the command
    cur.execute(command, values)
    conn.commit()


def set_raw_data_tagged_true(conn, post_ref):
    """make is_tagged True for tagged post

    Args:
        conn: The database connection object.
        post_ref (str): The post_ref of the post to update.

    Returns:
        None
    """
    cur = conn.cursor()
    query = f"UPDATE USERS set is_tagged ='{False}' where post_ref='{post_ref}'"
    cur.execute(query)
    conn.commit()


def delete_table(conn, table):

    """Creates a table named INSTAGRAM-DATA-RAW in the database if it does not already exist.

    Args:
        conn: The database connection object.

    Returns:
        None
    """

    cur = conn.cursor()
    cur.execute(f'DROP TABLE IF EXISTS "{table}";')
    conn.commit()

# def template(conn):
#     cur = conn.cursor()
#     command = f""
#     print(command)
#     cur.execute(command)

if __name__ == "__main__":
    conn = establish_connection()
    create_table(conn)
    create_history_table(conn)

    close_connection(conn)

# ##  docker run --name postgres -e POSTGRES_PASSWORD=asd42526272 -p 5432:5432 -d postgres
#     """
#     Go to cmd and run-
#         psql -U postgres
#         create database instagramscrap
#         \c instagramscrap
#     """
