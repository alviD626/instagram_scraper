from app.repositories.db.db_utils import *
from app.services.scrap_utils import *
from app.repositories.elastic_search.elastic_utils import *
from app.core.config import *
from concurrent.futures import ThreadPoolExecutor
import time
from app.utils import *
from app.utils.logger_setup import logger
import random
from app.utils.utils import create_s3_client


def recent_post_downloader():
    """
    Download recent posts for existing users.

    This function retrieves existing users from a database, downloads recent posts
    for each user using multiple threads, and logs the progress and statistics.

    Returns:
        None

    Notes:
        - This function assumes that the necessary connections to databases and external services
          (e.g., Elasticsearch, S3) have already been established.
        - It uses a ThreadPoolExecutor to parallelize the download process, with the maximum
          number of worker threads determined by the number of Instagram accounts available.
        - The function also updates the download history with the statistics after the download completes.

    Example:
        >>> recent_post_downloader()
    """
    logger.info(f"Recent Post Downloader Started.....")
    print(f"Entering Recent Post Downloader")

    db_connection = establish_connection()
    # print(f"Db")
    elastic_search_connection = es_connection()
    # print(f"Es")
    s3_connection = create_s3_client()
    # print(f"S3")

    # Ensure history table exists before using it
    ensure_history_table_exists(db_connection)
    existing_users = get_existing_users(db_connection)

    # print(f"{usernames}")
    execution_id = insert_history(db_connection)
    user_count = len(existing_users)
    post_count = 0
    image_count = 0
    update_count = 0

    processing_date = str(datetime.now())[:10]
    instagram_accounts = get_instagram_accounts()

    # new logger section for test
    print(f"usrnames available: {existing_users}\n")
    print(
        f"connected insta account: {instagram_accounts}\n"
    ) 

    with ThreadPoolExecutor(max_workers=len(instagram_accounts)) as executor:
        try:
            parallel_tasks = []

            for instagram_account in instagram_accounts:
                parallel_tasks.append(
                    executor.submit(
                        recent_post_downloader_worker,
                        existing_users,
                        instagram_account,
                        db_connection,
                        elastic_search_connection,
                        s3_connection,
                        processing_date,
                    )
                )

            for parallel_task in parallel_tasks:
                new_post_count, new_image_count, new_update_count = (
                    parallel_task.result()
                )
                post_count += new_post_count
                image_count += new_image_count
                update_count += new_update_count

        except Exception as e:
            logger.critical(f"Recent Post Downloader Error: {e}")
            update_history(
                db_connection,
                execution_id,
                end_time=datetime.now(),
                user_count=user_count,
                post_count=post_count,
                update_count=update_count,
                image_count=image_count,
                is_completed=False,
            )

    update_history(
        db_connection,
        execution_id,
        end_time=datetime.now(),
        user_count=user_count,
        post_count=post_count,
        update_count=update_count,
        image_count=image_count,
        is_completed=True,
    )
    logger.info(
        f"Recent Post Downloader Finished... users: {user_count}, posts: {post_count}, images: {image_count}, update_count: {update_count} "
    )
    print(
        f"Recent Post Downloader Finished... users: {user_count}, posts: {post_count}, images: {image_count}, update_count: {update_count} "
    )

    close_connection(db_connection)


def recent_post_downloader_worker(
    existing_users,
    instagram_account,
    db_connection,
    elastic_search_connection,
    s3_connection,
    processing_date,
):
    """
    Manage the download of recent posts for multiple users using Instagram accounts.

    This function iterates through a list of usernames, downloads recent posts for each user,
    and updates the database with the last download timestamp for each user.

    Parameters:
        existing_users (list): A list of usernames to download recent posts for.
        instagram_account (tuple): A tuple containing the Instagram account credentials (username, password).
        db_connection: The database connection object.
        elastic_search_connection: The Elasticsearch connection object.
        s3_connection: The S3 connection object.
        processing_date (str): The timestamp of the last download.

    Returns:
        tuple: A tuple containing the total number of downloaded posts, images, and updates.

    Notes:
        - This function assumes that the Instagram account credentials are valid and can be used for login.
        - It handles errors gracefully, logger any failures and attempting to recover from login issues.

    Example:
        >>> manage_recent_post_downloader(['user1', 'user2'], ('username', 'password'), db_connection, elastic_search_connection, s3_connection, '2024-03-20')
    """
    bot_username = instagram_account[0]
    bot_password = instagram_account[1]

    try:
        logger.info(
            f"Logging in to {bot_username} for processing date: {processing_date}"
        )
        logged_in_instagram_loader = login_instagram(bot_username, bot_password, True)
    except Exception as e:
        logger.critical(
            f"Failed to login at {bot_username}..Account could be blocked.. Error: {e}",
            exc_info=True,
        )  # ✅ Fixed logging format
        return 0, 0, 0

    post_count = 0
    image_count = 0
    update_count = 0

    retry_limit = 3
    while existing_users:
        username = existing_users.pop()[0]


        for attempt in range(1, retry_limit + 1):
            try:
                new_post_count, new_image_count, new_update_count = (
                    download_recent_posts(
                        logged_in_instagram_loader,
                        db_connection,
                        s3_connection,
                        username,
                    )
                )
                post_count += new_post_count
                image_count += new_image_count
                update_count += new_update_count

                update_user_processing_date(db_connection, username, processing_date)
                logger.info(f"{username} completed recent post download...")
                break

            except Exception as e:
                # conn.rollback()
                logger.warning(
                    f"Attempt {attempt} failed for {username} on {bot_username}: {e}"
                )
                if "logged out" in str(e).lower():
                    logger.info(
                        f"{bot_username} is logged out. Sleeping and relogging..."
                    )
                    # time.sleep(60)
                    waiting_period = random.randint(600, 2400)
                    logger.info(
                        f"Sleeping for {waiting_period//60} mins before re-logging in to {bot_username}"
                    )
                    time.sleep(waiting_period)
                    try:
                        logged_in_instagram_loader = login_instagram(
                            bot_username, bot_password, True
                        )
                    except Exception as relog_err:
                        # conn.rollback()
                        logger.critical(
                            f"Re-login failed for {bot_username}: {relog_err}",
                            exc_info=True,
                        )
                        break
                    # with lock:
                    existing_users.append((username,))
                    break
                elif attempt == retry_limit:
                    logger.warning(
                        f"Giving up on {username} after {retry_limit} attempts."
                    )
                else:
                    retrying_period = random.randint(180, 600)
                    logger.info(
                        f"Retrying {username} after {retrying_period//60} minutes..."
                    )
                    time.sleep(retrying_period * attempt)

    return post_count, image_count, update_count