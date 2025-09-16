from app.repositories.db.db_utils import *
from app.repositories.elastic_search.elastic_utils import *
import uuid
from psycopg2.extras import Json
from elasticsearch import Elasticsearch, NotFoundError
from app.utils.logger_setup import logger


def create_instagram_data_tagged_table(db_connection):
    """Creates a table named INSTAGRAM-DATA-TAGGED in the database if it does not already exist.

    Args:
        db_connection: The database connection object.

    Returns:
        None
    """

    db_cursor = db_connection.cursor()
    db_cursor.execute(
        """
            CREATE TABLE IF NOT EXISTS instagram_data_tagged (
                id text PRIMARY KEY,
                uid UUID,
                is_processed BOOL,
                data JSON
            );
            """
    )
    db_connection.commit()


def insert_insta_tagged_data(db_connection, data, is_processed=False):
    try:
        db_cursor = db_connection.cursor()

        # Generate database metadata
        db_id = f'{data["post_ref"]}_{data["image_no"]}_{data["item_no"]}'
        db_uid = uuid.uuid4().hex

        # Create a copy of data for JSON storage INCLUDING database metadata
        clean_data = data.copy()
        clean_data["id"] = db_id
        clean_data["uid"] = db_uid
        clean_data["is_processed"] = is_processed

        # Define the SQL command
        command = """
            INSERT INTO instagram_data_tagged
            (id, uid, is_processed, data)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (id) DO NOTHING;
        """
        # Prepare the data for insertion - use clean_data with all fields for JSON column
        values = (db_id, db_uid, is_processed, Json(clean_data))

        # Execute the command
        db_cursor.execute(command, values)
        db_connection.commit()
        logger.info(f"Inserted data to instagram_data_tagged successfully")
    except Exception as e:
        logger.error(f"Error inserting data to instagram_data_tagged: {e}")
        db_connection.rollback()
        return None


def fetch_and_process_data(es_index, query, db_connection, es_connection):
    batch_size = 50
    es_response = es_connection.search(
        index=es_index, body=query, scroll="5m", size=batch_size
    )
    scroll_id = es_response["_scroll_id"]

    batch_number = 0

    while len(es_response["hits"]["hits"]) > 0:
        logger.info(f"{batch_number * batch_size}")

        for es_document in es_response["hits"]["hits"]:
            try:
                data = es_document["_source"]

                data["user_id"] = get_data_by_post_ref(
                    db_connection, data["post_ref"]
                ).get("username", None)
                insert_insta_tagged_data(db_connection, data, False)
            except Exception as e:
                logger.error(f"Error processing document {es_document['_id']}: {e}")

        batch_number += 1

        # Fetch the next batch of data from Elasticsearch
        try:
            es_response = es_connection.scroll(scroll_id=scroll_id, scroll="5m")
            scroll_id = es_response["_scroll_id"]
        except NotFoundError as e:
            logger.error(f"Scroll context not found: {e}")
            break  # Exit the loop if scroll context is lost
        except Exception as e:
            logger.error(f"Unexpected error during scroll: {e}")
            break  # Exit the loop on other errors


if __name__ == "__main__":

    es_connection = es_connection()
    db_connection = establish_connection()
    create_instagram_data_tagged_table(db_connection)

    es_index = "tagged_instagram_data_v2"
    query = {"query": {"match_all": {}}}
    fetch_and_process_data(es_index, query, db_connection, es_connection)
