import psycopg2
from datetime import datetime
from app.core.config import *
import requests
from fastapi import HTTPException
from app.utils.logger_setup import logger
from psycopg2 import IntegrityError

import uuid
from psycopg2.extras import Json
from dotenv import load_dotenv
from instaloader import Instaloader, Profile
import instaloader
from app.repositories.db.migrate_tagged_data import create_instagram_data_tagged_table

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

        db_connection = psycopg2.connect(
            host=dbConfigs.host,
            dbname=dbConfigs.dbname,
            user=dbConfigs.dbuser,
            password=dbConfigs.password,
            port=dbConfigs.port,
        )
        logger.info("Connected with DB.....")
        return db_connection
    except Exception as e:
        logger.critical(f"Failed to connect with DB!!! Error: {e}")
        raise ConnectionError(e)


def close_connection(db_connection):
    """Closes the database connection.

    Args:
        db_connection: The database connection object to be closed.

    Returns:
        None
    """

    cur = db_connection.cursor()
    cur.close()
    db_connection.close()


def create_table(db_connection):
    """Creates a table named instagram_users in the database if it does not already exist.

    Args:
        db_connection: The database connection object.

    Returns:
        None
    """

    cur = db_connection.cursor()
    cur.execute(
        """ Create table if not exists instagram_users (
                username varchar(255) primary key,
                last_download timestamp,
                downloaded_since timestamp,
                user_type varchar(255),
                is_new BOOL,
                profile_pic_url TEXT,
                full_name VARCHAR(255)
                )
                """
    )
    db_connection.commit()

def insert_user(
    db_connection,
    username,
    last_download=None,
    downloaded_since="2024-01-01",
    user_type="normal",
    is_new=True,
    profile_pic_url=None,
    full_name=None,
):
    try:
        instaloader_instance = Instaloader()
        profile = instaloader.Profile.from_username(instaloader_instance.context, username)
        profile_pic_url = profile.profile_pic_url
        full_name = profile.full_name
        # Handle Unicode characters safely for logging
        safe_full_name = full_name.encode('ascii', 'ignore').decode('ascii') if full_name else "Unknown"
        logger.info(f"The {safe_full_name} of user {username} is fetched successfully")

        if not last_download:
            last_download = downloaded_since
        cur = db_connection.cursor()
        command = f"""insert into instagram_users 
        (username, last_download, downloaded_since, user_type, is_new, profile_pic_url, full_name) 
        VALUES ('{username}','{last_download}', '{downloaded_since}', '{user_type}', '{is_new}', '{profile_pic_url}', '{full_name}' )"""
        cur.execute(command)
        db_connection.commit()
    except IntegrityError as e:
        # conn.rollback()
        logger.debug("Duplicate Value inserted...")
        raise IntegrityError(f"{username} already exits!")
    except Exception as e:
        # conn.rollback()
        raise Exception(str(e))
    return {"detail": f"{username} Added"}


def create_history_table(db_connection):
    """Creates a history table in the database if it does not already exist.

    Args:
        conn: The database connection object. Default runType: newUserPosts, recentPosts

    Returns:
        None

    """
    cur = db_connection.cursor()
    cur.execute(
        """ Create table if not exists history (
                id SERIAL primary key,
                run_type VARCHAR(20),
                start_time timestamp NULL,
                end_time timestamp NULL,
                user_count INTEGER DEFAULT 0,
                post_count INTEGER  DEFAULT 0,
                update_count INTEGER  DEFAULT NULL,
                image_count INTEGER  DEFAULT 0,
                is_completed BOOL DEFAULT FALSE 
                )
                """
    )
    db_connection.commit()


def insert_history(db_connection, run_type="recentPosts"):
    """Inserts a record into the history table in the database.

    Args:
        db_connection: The database connection object.
        run_type (str, optional): The type (newUserPosts,recentPosts ) of run. Defaults to "recentPosts".

    Returns:
        int: The ID of the inserted record.
    """

    cur = db_connection.cursor()
    command = f"""
            INSERT INTO history
            (run_type, start_time)
            VALUES ('{run_type}', '{datetime.now()}')
            RETURNING id;
        """
    cur.execute(command)
    inserted_id = cur.fetchone()[0]
    db_connection.commit()
    logger.info(f"inserted {run_type} to history...")
    return inserted_id


def update_history(
    db_connection,
    id,
    end_time,
    user_count=0,
    post_count=0,
    update_count=0,
    image_count=0,
    is_completed=False,
):
    """Updates the history table in the database with the provided data.

    Args:
        db_connection: The database connection object.
        id (int): The ID of the history record to update.
        end_time (str): The timestamp indicating when the operation ended.
        user_count (int, optional): The number of users processed. Defaults to 0.
        post_count (int, optional): The number of posts processed. Defaults to 0.
        update_count (int, optional): The number of updates performed for recent posts. Defaults to 0.
        image_count (int, optional): The number of images uploaded to S3 bucket. Defaults to 0.
        is_completed (bool, optional): Indicates if the operation is completed. Defaults to False.

    Returns:
        None
    """

    cur = db_connection.cursor()
    command = f"""
            UPDATE history
            SET end_time = '{end_time}', user_count = {user_count}, post_count = {post_count}, 
            update_count = {update_count}, image_count = {image_count}, is_completed = {is_completed}
            WHERE id = {id};
        """
    cur.execute(command)
    db_connection.commit()



# real code
def update_user_processing_date(db_connection, username, last_download):
    """Updates the last_download field for a user in the USERS table.

    Args:
        db_connection: The database connection object.
        username (str): The username of the user to update.
        last_download (str): The timestamp of the last download.

    Returns:
        None
    """

    try:
        cur = db_connection.cursor()
        # query = f"UPDATE USERS set lastDownload ='{lastDownload}' where username='{username}'"
        query = f"UPDATE instagram_users set last_download ='{last_download}' where username='{username}'"
        cur.execute(query)
        db_connection.commit()
    except Exception:
        logger.error(
            f"Error updating instagram_user with value : username: {username} last_download: {last_download}"
        )

def make_user_old(db_connection, username):
    """Updates the isNew field to False for a user in the USERS table, marking the user as old.

    Args:
        db_connection: The database connection object.
        username (str): The username of the user to update.

    Returns:
        None
    """
    try:

        cur = db_connection.cursor()
        # query = f"UPDATE USERS set isNew ='{False}' where username='{username}'"
        query = (
            f"UPDATE instagram_users set is_new ='{False}' where username='{username}'"
        )
        cur.execute(query)
        db_connection.commit()
    except Exception:
        print(f"Error updating instagram_users for user: {username}")  # add log later

def get_all_users(db_connection):
    """Retrieves all usernames from the USERS table in the database.

    Args:
        db_connection: The database connection object.

    Returns:
        list: A list of usernames retrieved from the database.
    """

    try:
        cur = db_connection.cursor()
        # query = "SELECT username FROM USERS"
        query = "SELECT username FROM instagram_users"
        cur.execute(query)
        users = cur.fetchall()
        return users
    except Exception:
        print(f"Error fetching users from table: instagram_users")


def get_new_users(db_connection):
    """Retrieves usernames and downloaded_since timestamps for new users from the USERS table in the database.

    Args:
        db_connection: The database connection object.

    Returns:
        list: A list of tuples containing usernames and downloaded_since timestamps for new users.
    """
    try:
        cur = db_connection.cursor()
        # query = "SELECT username, downloadedsince FROM USERS WHERE isNew = %s"
        query = (
            "SELECT username, downloaded_since FROM instagram_users WHERE is_new = %s"
        )
        cur.execute(query, (True,))
        users = cur.fetchall()
        logger.info(f"Extracted {len(users)} new users from instagram_users")
    except Exception as e:
        logger.error(f"Error fetching new users from instagram_users")
        raise Exception(f"get_new_users failed: {e}")
    return users


def get_existing_users(db_connection):
    """Retrieves usernames and last download timestamps for existing users from the USERS table in the database.

    Args:
        db_connection: The database connection object.

    Returns:
        list: A list of tuples containing usernames and last download timestamps for existing users.
    """
    try:
        cur = db_connection.cursor()
        # query = "SELECT username, lastDownload FROM USERS WHERE isNew = %s" # this is prev line
        query = "SELECT username, last_download FROM instagram_users WHERE is_new = %s"
        cur.execute(query, (False,))
        users = cur.fetchall()
        return users
    except Exception as e:
        print(f"[ERROR] Failed to fetch existing Instagram users: {e}")
        return []


def get_users_from_category(db_connection, category):
    """Retrieves users from a specific category from the USERS table in the database.

    Args:
        db_connection: The database connection object.
        category (str): The category of users to retrieve.

    Returns:
        list: A list of tuples containing user information from the specified category.
    """

    cur = db_connection.cursor()
    query = f"SELECT * FROM USERS where userCategory='{category}'"
    cur.execute(query)
    users = cur.fetchall()
    return users


# real code starts here
def insert_insta_raw_post(db_connection, data, is_tagged=False):
    """Inserts Instagram post data into the raw data table.

    Args:
        db_connection: The database connection object.
        data (dict): The post data to insert.
        is_tagged (bool): Whether the post has been tagged. Defaults to False.

    Returns:
        None
    """
    try:
        cur = db_connection.cursor()

        # # Check if post already exists before insertion
        # if check_raw_post_exists(db_connection, data["post_ref"]):
        #     logger.info(f"Post {data['post_ref']} already exists, skipping insertion")
        #     return None
        
        # Create a clean copy of data for JSON storage (without database metadata)
        clean_data = data.copy()
        
        # Generate database metadata
        db_id = uuid.uuid4().hex
        
        # Define the SQL command
        command = """
            INSERT INTO instagram_data_raw
            (post_ref, id, is_tagged, data)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (post_ref) DO NOTHING;
        """

        # Prepare the data for insertion - use clean_data for JSON column
        values = (data["post_ref"], db_id, is_tagged, Json(clean_data))

        # Execute the command
        cur.execute(command, values)
        db_connection.commit()

        logger.info(
            f"Inserted post_ref={data['post_ref']} to instagram_data_raw successfully"
        )
    except Exception as e:
        logger.error(f"Error inserting data to instagram_raw_data: {e}")
        # Rollback the transaction on error
        db_connection.rollback()
        return None

def create_raw_data_table(db_connection):
    """Creates a table named INSTAGRAM-DATA-RAW in the database if it does not already exist.

    Args:
        db_connection: The database connection object.

    Returns:
        None
    """

    try:
        cur = db_connection.cursor()
        
        # Check if table exists and has old structure
        cur.execute("""
            SELECT column_name, ordinal_position 
            FROM information_schema.columns 
            WHERE table_name = 'instagram_data_raw'
            ORDER BY ordinal_position;
        """)
        
        existing_columns = [row[0] for row in cur.fetchall()]
        
        if existing_columns:
            # Table exists, check if it needs migration
            if existing_columns[0] == 'id' and 'post_ref' in existing_columns:
                logger.info("Migrating instagram_data_raw table to new structure...")
                
                # Create temporary table with new structure
                cur.execute("""
                    CREATE TABLE instagram_data_raw_new (
                        post_ref text PRIMARY KEY,
                        id UUID,
                        is_tagged BOOL,
                        data JSON
                    );
                """)
                
                # Copy data from old table to new table
                cur.execute("""
                    INSERT INTO instagram_data_raw_new (post_ref, id, is_tagged, data)
                    SELECT post_ref, id, is_tagged, data
                    FROM instagram_data_raw;
                """)
                
                # Drop old table and rename new table
                cur.execute("DROP TABLE instagram_data_raw;")
                cur.execute("ALTER TABLE instagram_data_raw_new RENAME TO instagram_data_raw;")
                
                logger.info("Successfully migrated instagram_data_raw table")
            else:
                logger.info("instagram_data_raw table already has correct structure")
        else:
            # Table doesn't exist, create it with new structure
            cur.execute(
                """
            CREATE TABLE instagram_data_raw (
                post_ref text PRIMARY KEY,
                id UUID,
                is_tagged BOOL,
                data JSON
            );
            """
            )
            logger.info("Created instagram_data_raw table with new structure")
 
        
        db_connection.commit()
        logger.info("Created instagram_data_raw successfully")
    except Exception as e:
        logger.error(f"Error Creating table: instagram_data_raw: {e}")
        db_connection.rollback()


def check_raw_post_exists(db_connection, post_id):
    try:
        cur = db_connection.cursor()

        command = """
        SELECT EXISTS(
            SELECT 1
            FROM instagram_data_raw
            WHERE post_ref = %s
        );
        """

        cur.execute(command, (post_id,))
        exists = cur.fetchone()[0]
        cur.close()
        return exists if exists else None
    except Exception as e:
        logger.error(f"Error checking raw_post existance\n. Error message: {e}")
        return None


def get_data_by_post_ref(db_connection, post_ref):
    """Fetches the data field for a given post_ref in the INSTAGRAM-DATA-RAW table.

    Args:
        db_connection: The database connection object.
        post_ref (str): The post reference to fetch data for.

    Returns:
        dict: The data field as a dictionary if found, None otherwise.
    """
    try:
        cur = db_connection.cursor()
        # query = "SELECT data FROM \"INSTAGRAM-DATA-RAW\" WHERE post_ref = %s" # prev query (commented- 23/6/2025)
        query = "SELECT data FROM instagram_data_raw WHERE post_ref = %s"
        cur.execute(query, (post_ref,))
        result = cur.fetchone()
        cur.close()
        
        if result and result[0]:
            raw_data = result[0]
            # Return data in the expected order
            return {
                "likes_count": raw_data.get('likes_count'),
                "post_ref": raw_data.get('post_ref'),
                "hashtags": raw_data.get('hashtags', []),
                "comments_count": raw_data.get('comments_count'),
                "mentions": raw_data.get('mentions', []),
                "caption": raw_data.get('caption'),
                "location": raw_data.get('location'),
                "image_links": raw_data.get('image_links', []),
                "extraction_time": raw_data.get('extraction_time'),
                "username": raw_data.get('username'),
                "upload_date": raw_data.get('upload_date')
            }
        return None
    except Exception as e:
        logger.error(f"Error fetching data by post_ref from instagram_data_raw: {e}")
        return None


def get_tagged_data_by_id(db_connection, tagged_id):
    """Fetches the data field for a given tagged_id in the INSTAGRAM-DATA-TAGGED table.

    Args:
        db_connection: The database connection object.
        tagged_id (str): The tagged ID to fetch data for.

    Returns:
        dict: The data field as a dictionary if found, None otherwise.
    """
    try:
        cur = db_connection.cursor()
        query = "SELECT data FROM instagram_data_tagged WHERE id = %s"
        cur.execute(query, (tagged_id,))
        result = cur.fetchone()
        cur.close()
        
        if result and result[0]:
            tagged_data = result[0]
            # Return data in the expected order
            return {
                "id": tagged_data.get('id'),
                "uid": tagged_data.get('uid'),
                "post_ref": tagged_data.get('post_ref'),
                "image_no": tagged_data.get('image_no'),
                "item_no": tagged_data.get('item_no'),
                "name": tagged_data.get('name'),
                "gender": tagged_data.get('gender'),
                "category": tagged_data.get('category'),
                "color": tagged_data.get('color'),
                "graphic": tagged_data.get('graphic'),
                "feature": tagged_data.get('feature'),
                "silhouette": tagged_data.get('silhouette'),
                "trend": tagged_data.get('trend'),
                "styles": tagged_data.get('styles'),
                "image_link": tagged_data.get('image_link'),
                "user_id": tagged_data.get('user_id'),
                "is_processed": tagged_data.get('is_processed')
            }
        return None
    except Exception as e:
        logger.error(f"Error fetching tagged data by id from instagram_data_tagged: {e}")
        return None

# missing
def update_data_by_post_ref(db_connection, post_ref, data):
    """Updates the data field for a given post_ref in the instagram_data_raw table.

    Args:
        db_connection: The database connection object.
        post_ref (str): The post reference to update data for.
        data (dict): The new data to update.

    Returns:
        None
    """
    try:
        cur = db_connection.cursor()
        query = """
        UPDATE instagram_data_raw
        SET data = %s
        WHERE post_ref = %s
        """
        cur.execute(query, (Json(data), post_ref))
        db_connection.commit()
        logger.info(f"Updated data for post_ref: {post_ref}")
    except Exception as e:
        logger.error(f"Error updating data by post_ref: {e}")
        db_connection.rollback()
        return None

def insert_insta_tagged_data(db_connection, data):
    try:
        cur = db_connection.cursor()

        # First, check if the table exists and has the correct structure
        cur.execute(
            """
            SELECT column_name, data_type 
            FROM information_schema.columns 
            WHERE table_name = 'instagram_data_tagged'
            ORDER BY ordinal_position;
        """
        )

        existing_columns = {row[0]: row[1] for row in cur.fetchall()}

        # If table doesn't exist or has wrong structure, recreate it
        if not existing_columns or existing_columns.get('id') != 'text' or existing_columns.get('uid') != 'uuid':
            logger.info("Recreating instagram_data_tagged table with correct structure...")
            
            # Drop the table if it exists
            cur.execute("DROP TABLE IF EXISTS instagram_data_tagged;")
            
            # Create the table with correct structure
            cur.execute("""
                CREATE TABLE instagram_data_tagged (
                    id text PRIMARY KEY,
                    uid UUID,
                    is_processed BOOL DEFAULT FALSE,
                    data JSON
                );
            """)
            
            db_connection.commit()
            logger.info("Created instagram_data_tagged table with correct structure")

        # Generate database metadata first
        if "id" not in data:
            db_id = f"{data.get('post_ref', 'unknown')}_{data.get('image_no', 0)}_{data.get('item_no', 0)}"
        else:
            db_id = data["id"]
            
        if "uid" not in data:
            db_uid = uuid.uuid4().hex
        else:
            db_uid = data["uid"]
            
        is_processed = data.get("is_processed", False)

        # Create a copy of data for JSON storage INCLUDING database metadata
        clean_data = data.copy()
        clean_data["id"] = db_id
        clean_data["uid"] = db_uid
        clean_data["is_processed"] = is_processed

        # Define the SQL command for the new table structure
        command = """
            INSERT INTO instagram_data_tagged
            (id, uid, is_processed, data)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (id) DO NOTHING;
        """

        # Prepare the data for insertion - use clean_data with all fields for JSON column
        values = (db_id, db_uid, is_processed, Json(clean_data))

        # Execute the command
        cur.execute(command, values)
        db_connection.commit()
        logger.info(f"Inserted data to instagram_data_tagged successfully")
    except Exception as e:
        logger.error(f"Error inserting data to instagram_data_tagged: {e}")
        # Rollback the transaction on error
        db_connection.rollback()
        return None


def set_raw_data_tagged_true(db_connection, post_ref):
    """make is_tagged True for tagged post

    Args:
        db_connection: The database connection object.
        post_ref (str): The post_ref of the post to update.

    Returns:
        None
    """
    try:
        cur = db_connection.cursor()
        query = """
        UPDATE instagram_data_raw
        SET is_tagged = %s
        WHERE post_ref = %s
        """

        # cur.execute(query, (True, id)) #commented on - (6/29/25)
        cur.execute(query, (True, post_ref))
        db_connection.commit()
        logger.info(f"Updated instagram_data_raw sucessfully with is_tagged:true")
    except Exception as e:
        logger.error(f"Error updating instagram_data_raw. Error message: {e}")


def set_tagged_data_processed_true(db_connection, id):
    """make is_tagged True for tagged post

    Args:
        db_connection: The database connection object.
        post_ref (str): The post_ref of the post to update.

    Returns:
        None
    """
    try:
        cur = db_connection.cursor()

        query = """
        UPDATE instagram_data_tagged
        SET is_processed = %s
        WHERE id = %s
        """
        cur.execute(query, (True, id))
        db_connection.commit()
    except Exception as e:
        logger.error(
            f"Error updating instagram_data_tagged with is_processed: true. Error: {e}"
        )


def get_row_count(db_connection, table_name):
    """
    Get the count of rows in a PostgreSQL table.

    Parameters:
    db_connection (psycopg2.extensions.connection): The connection object to the PostgreSQL database.
    table_name (str): The name of the table to count rows.

    Returns:
    int: The count of rows in the table.
    """
    try:
        cur = db_connection.cursor()
        count_query = f'SELECT COUNT(*) FROM "{table_name}"'
        cur.execute(count_query)
        count = cur.fetchone()[0]
        return count
    except Exception as e:
        print(f"Error occurred: {e}")
        return None


def delete_table(db_connection, table):
    """Creates a table named INSTAGRAM-DATA-RAW in the database if it does not already exist.

    Args:
        db_connection: The database connection object.

    Returns:
        None
    """

    cur = db_connection.cursor()
    cur.execute(f'DROP TABLE IF EXISTS "{table}";')
    db_connection.commit()


def create_processed_data_table(db_connection):
    """Creates a table named instagram_data_processed in the database if it does not already exist.

    Args:
        db_connection: The database connection object.

    Returns:
        None
    """
    try:
        cur = db_connection.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS instagram_data_processed (
                id UUID PRIMARY KEY,
                timestamp TIMESTAMP,
                random_code NUMERIC(14,0) DEFAULT (FLOOR(RANDOM() * 9 * 1e13) + 1e13) UNIQUE,
                is_error BOOLEAN,
                post_ref TEXT,
                post_url TEXT,
                upload_date TIMESTAMP,
                username TEXT,
                location TEXT,
                caption TEXT,
                hashtags JSON,
                mentions JSON,
                likes_count INTEGER,
                comments_count INTEGER,
                name TEXT,
                keywords JSON,
                item_no INTEGER,
                image_no INTEGER,
                image_url TEXT,
                all_image_url JSON,
                market TEXT,
                base_color TEXT,
                category TEXT,
                graphics_content TEXT,
                graphics_type TEXT,
                themes TEXT,
                market_id INTEGER,
                color_id INTEGER,
                category_id INTEGER,
                color_hex_code TEXT
            );
        """
        )
        
        # Note: Table structure has been updated to match new requirements
        # Old column migration code removed for cleaner implementation
        db_connection.commit()
        logger.info("Created instagram_data_processed table successfully")
    except Exception as e:
        logger.error(f"Error creating instagram_data_processed table: {e}")
        db_connection.rollback()


def ensure_history_table_exists(db_connection):
    """Ensures the history table exists, creates it if it doesn't.
    
    Args:
        db_connection: The database connection object.
        
    Returns:
        None
    """
    try:
        cur = db_connection.cursor()
        # Check if table exists
        cur.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_name = 'history'
            );
        """)
        table_exists = cur.fetchone()[0]
        
        if not table_exists:
            create_history_table(db_connection)
            logger.info("History table created successfully")
        else:
            logger.info("History table already exists")
            
    except Exception as e:
        logger.error(f"Error checking/creating history table: {e}")
        # Try to create the table anyway
        create_history_table(db_connection)


def create_lookup_tables(db_connection):
    """Creates lookup tables for category, color_group, and market if they don't exist.
    
    Args:
        db_connection: The database connection object.
        
    Returns:
        None
    """
    try:
        cur = db_connection.cursor()
        
        # Create category table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS category (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255) UNIQUE NOT NULL
            );
        """)
        
        # Create color_group table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS color_group (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255) UNIQUE NOT NULL,
                hex_code VARCHAR(7)
            );
        """)
        
        # Create market table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS market (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255) UNIQUE NOT NULL
            );
        """)
        
        # Insert default data for category table
        cur.execute("""
            INSERT INTO category (name) VALUES 
            ('DRESS'), ('SKIRT'), ('CARDIGAN'), ('SWEATER'), ('JEANS'), ('POLO'), 
            ('SWEATSHIRT'), ('JACKET'), ('VEST'), ('SHIRT'), ('PANTS'), ('SUITS'), 
            ('COATS'), ('BLOUSE'), ('JUMPSUIT'), ('TEE SHIRT'), ('MENS UNDERWEAR'), 
            ('TOPS'), ('ROBE'), ('TROUSERS'), ('CAP'), ('SHORTS'), ('SOCKS'), ('BAG'), 
            ('BLAZER'), ('HOODIE'), ('JUMPER'), ('Panties'), ('BODYSUIT'), ('LEGGINGS'), 
            ('TANK TOP'), ('PLAYSUIT'), ('BRA'), ('BIKINI'), ('TRACKSUITS TOP'), 
            ('UNIFORM TOP'), ('PAJAMA TOP'), ('PAJAMA BOTTOM'), ('TRACKSUITS BOTTOM'), 
            ('UNIFORM BOTTOM')
            ON CONFLICT (name) DO NOTHING;
        """)
        
        # Insert default data for color_group table
        cur.execute("""
            INSERT INTO color_group (name, hex_code) VALUES 
            ('Black', '#000000'), ('White', '#FFFFFF'), ('Blue', '#0000FF'), 
            ('Brown', '#8B4513'), ('Green', '#008000'), ('Gray', '#808080'), 
            ('Beige', '#F5F5DC'), ('Pink', '#FFC0CB'), ('Red', '#FF0000'), 
            ('Yellow', '#FFFF00'), ('Orange', '#FFA500'), ('Navy', '#000080'), 
            ('Purple', '#800080'), ('Silver', '#C0C0C0'), ('Gold', '#FFD700'), 
            ('Maroon', '#800000'), ('Teal', '#008080'), ('Cream', '#FFFDD0'), 
            ('Off-white', '#F5F5F5'), ('Dark blue', '#00008B'), ('Leopard', '#D2691E'), 
            ('Camouflage', '#4A5D23'), ('Dark green', '#006400'), ('Burgundy', '#800020'), 
            ('Nude', '#E3BC9A'), ('Olive', '#808000'), ('Light blue', '#ADD8E6'), 
            ('Light green', '#90EE90'), ('Light gray', '#D3D3D3'), ('Olive green', '#6B8E23'), 
            ('Light purple', '#E6E6FA'), ('Pale pink', '#FFE4E1'), ('Dusty pink', '#DDA0DD'), 
            ('Wine', '#722F37'), ('Pale orange', '#FFB347'), ('Brick', '#B22222'), 
            ('Ivory', '#FFFFF0'), ('Camel', '#C19A6B'), ('Pale green', '#98FB98'), 
            ('Turquoise', '#40E0D0'), ('Deep green', '#006400'), ('Pale blue', '#87CEEB'), 
            ('Cyan', '#00FFFF'), ('Lavender', '#E6E6FA'), ('Magenta', '#FF00FF'), 
            ('Charcoal', '#36454F')
            ON CONFLICT (name) DO NOTHING;
        """)
        
        # Insert default data for market table
        cur.execute("""
            INSERT INTO market (name) VALUES 
            ('Men'), ('Women'), ('Boys'), ('Girls'), ('Unisex'), ('Infant'), 
            ('Toddler'), ('Boys and Girls')
            ON CONFLICT (name) DO NOTHING;
        """)
        
        db_connection.commit()
        logger.info("Created lookup tables with default data successfully")
        
    except Exception as e:
        logger.error(f"Error creating lookup tables: {e}")
        db_connection.rollback()
        raise e


def initialize_database():
    """Initialize all database tables required for the application.
    
    This function creates all necessary tables if they don't exist:
    - instagram_users
    - history
    - instagram_data_raw
    - instagram_data_tagged
    - category (lookup table)
    - color_group (lookup table)
    - market (lookup table)
    
    Returns:
        None
        
    Raises:
        ConnectionError: If database connection fails
    """
    try:
        db_connection = establish_connection()
        
        # Create all required tables
        create_table(db_connection)
        ensure_history_table_exists(db_connection)
        create_raw_data_table(db_connection)
        create_instagram_data_tagged_table(db_connection)
        create_processed_data_table(db_connection)
        
        # Ensure parent_id column exists in instagram_data_processed table
        ensure_parent_id_and_parent_index(db_connection)
        
        create_lookup_tables(db_connection)
        
        logger.info("Database initialization completed successfully")
        close_connection(db_connection)
        
    except Exception as e:
        logger.critical(f"Database initialization failed: {e}")
        raise ConnectionError(f"Failed to initialize database: {e}")


def ensure_parent_id_and_parent_index(conn):
    cur = conn.cursor()
    # 1) add parent_id column if missing
    cur.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_name='instagram_data_processed'
                  AND column_name='parent_id'
            ) THEN
                ALTER TABLE instagram_data_processed
                ADD COLUMN parent_id uuid NULL;
            END IF;
        END$$;
    """)

    # 2) one parent per (post_ref,image_no)
    cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_processed_parent_per_image
        ON instagram_data_processed (post_ref, image_no)
        WHERE parent_id IS NULL;
    """)
    conn.commit()
    cur.close()




if __name__ == "__main__":
    db_connection = establish_connection()
    create_table(db_connection)
    create_history_table(db_connection)

    close_connection(db_connection)