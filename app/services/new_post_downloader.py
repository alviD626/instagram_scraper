from app.repositories.db.db_utils import *
from app.services.scrap_utils import *
from app.repositories.elastic_search.elastic_utils import *
from app.core.config import *
from concurrent.futures import ThreadPoolExecutor
import time
from app.utils.utils import create_s3_client
from app.utils.logger_setup import logger
import random


# def newUserPostDownloader():
def new_user_post_downloader():
    """
    Download recent posts for new users.

    This function retrieves new users from a database, downloads recent posts
    for each user using multiple threads, and logs the progress and statistics.

    Returns:
        None

    Notes:
        - This function assumes that the necessary connections to databases and external services
          (e.g., Elasticsearch, S3) have already been established.
        - It uses a ThreadPoolExecutor to parallelize the download process, with the maximum
          number of worker threads determined by the number of Instagram accounts available.

    Example:
        >>> new_user_post_downloader()
    """
    logger.info(f"new_user_post_downloader has Started.....")

    try:

        db_connection = establish_connection()
        # L = login_instagram()
        elastic_search_connection = es_connection()
        s3_connection = create_s3_client()

        ensure_history_table_exists(db_connection)

        new_users = get_new_users(db_connection)

        if new_users:
            user_count = len(new_users)

            post_count = 0
            image_count = 0
            execution_id = insert_history(db_connection, "newUserPosts")

            processing_date = str(datetime.now())[:10]
            instagram_accounts = get_instagram_accounts()

            with ThreadPoolExecutor(max_workers=len(instagram_accounts)) as executor:
                parallel_tasks = []

                for instagram_account in instagram_accounts:
                    parallel_tasks.append(
                        executor.submit(
                            new_user_post_downloader_worker,
                            new_users,
                            instagram_account,
                            db_connection,
                            elastic_search_connection,
                            s3_connection,
                            processing_date,
                        )
                    )

                for parallel_task in parallel_tasks:
                    new_post_count, new_image_count = parallel_task.result()
                    post_count += new_post_count
                    image_count += new_image_count

            update_history(
                db_connection,
                execution_id,
                end_time=datetime.now(),
                user_count=user_count,
                post_count=post_count,
                update_count=0,
                image_count=image_count,
                is_completed=True,
            )

            logger.info(
                f"New Users Downloader Finished...users: {user_count}, posts: {post_count}, images: {image_count} "
            )

            print(
                f"New Users Downloader Finished...users: {user_count}, posts: {post_count}, images: {image_count} "
            )

        else:
            logger.info(f"No new users...")

        close_connection(db_connection)
    except Exception as e:
        logger.critical(f"new_user_post_downloader error: {e}")


def new_user_post_downloader_worker(
    new_users,
    instagram_account,
    db_connection,
    elastic_search_connection,
    s3_connection,
    processing_date,
):
    """
    Manage the download of new posts for multiple users using Instagram accounts.

    This function iterates through a list of users, downloads new posts for each user,
    and updates the database with the last download timestamp and user status.

    Parameters:
        users (list): A list of tuples containing user information (username, since_date).
        account (tuple): A tuple containing the Instagram account credentials (username, password).
        db_connection: The database connection object.
        elastic_search_connection: The Elasticsearch connection object.
        s3_connection: The S3 connection object.
        processing_date (str): The timestamp of the last download.

    Returns:
        tuple: A tuple containing the total number of downloaded posts and images.

    Notes:
        - This function assumes that the Instagram account credentials are valid and can be used for login.
        - It handles errors gracefully, logger any failures and attempting to recover from login issues.

    Example:
        >>> manage_new_post_downloader(users, ('username', 'password'), conn, es, s3, '2024-03-20')
    """
    bot_username = instagram_account[0]
    bot_password = instagram_account[1]
    try:
        logger.info(f"Logging in to {bot_username}")
        logged_in_instagram_loader = login_instagram(bot_username, bot_password, True)
        
    except Exception as e:
        error_msg = str(e)
        if "Checkpoint required" in error_msg or "challenge" in error_msg:
            logger.critical(f"INSTAGRAM CHECKPOINT REQUIRED for {bot_username}!")
            logger.critical(f"Please visit the challenge URL in browser and complete verification:")
            logger.critical(f"Checkpoint URL: {error_msg}")
            logger.critical(f"After completing verification, restart the application.")
        else:
            logger.critical(
                f"Failed to Login at {bot_username}.... CHECK THE ACCOUNT.. error: {e}"
            )
        return 0, 0

    post_count = 0
    image_count = 0
    while new_users:
        
        try:
            new_user = new_users.pop()
            username = new_user[0]
            data_download_start_date = new_user[1]

            new_post_count, new_image_count = download_new_user_posts(
                logged_in_instagram_loader,
                db_connection,
                s3_connection,
                username,
                data_download_start_date,
                today_date(),
            )  # change until date

            post_count += new_post_count
            image_count += new_image_count

            update_user_processing_date(
                db_connection, username, data_download_start_date
            )
            make_user_old(db_connection, username)

            logger.info(f"{username} completed download.")

        except Exception as e:
            logger.warning(
                f"couldn't download {username} using {bot_username}. error: {e}"
            )
            try:
                waiting_period = random.randint(600, 2400)
                logger.info(
                    f"Sleeping for {waiting_period//60} mins for  {bot_username}"
                )
                time.sleep(waiting_period)
                if "logged out" in e.__repr__():
                    new_waiting_period = random.randint(600, 2400)
                    print(
                        f" {bot_username} is logged out...Sleeping for {new_waiting_period//60} mins and then Logging in again"
                    )
                    time.sleep(new_waiting_period)
                    logged_in_instagram_loader = login_instagram(
                        bot_username, bot_password, withCred=True
                    )
                    new_users.append(new_user)
                else:
                    logger.critical("Check error at post newUserPostDownloadWorker.")

            except Exception as e:
                logger.warning(f"Faild to download {username}. error: {e}")

    # return postCount, imageCount
    return post_count, image_count
