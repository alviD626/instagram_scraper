import sys
import requests
import os
import json
from instaloader import Instaloader, Profile, Hashtag
from itertools import dropwhile, takewhile
import argparse
from datetime import datetime, timedelta
from app.repositories.elastic_search.elastic_utils import *
import shutil
import time
from app.utils.utils import create_s3_client
from app.repositories.db.db_utils import *
from app.services.tagging import *
from app.repositories.db.process_utils import *
import random

from app.utils.logger_setup import logger
from app.ml_models.deepseek_utils import get_deepseek_response


s3_configuration = S3Configs()
instagram_credentials = InstaCreds()


def today_date():
    return datetime.now()


def get_instagram_accounts():
    """
    Retrieve Instagram account credentials from configuration.

    Returns:
        list: A list of tuples, where each tuple contains an Instagram username
              and its corresponding password.

    Notes:
        This function retrieves Instagram account credentials from a configuration
        file or environment variables. It assumes that the usernames and passwords
        are stored as comma-separated values in separate variables.

        For example, if `instaCreds.insta_usernames` contains "user1,user2,user3",
        and `instaCreds.insta_passwords` contains "password1,password2,password3",
        this function will return a list of tuples [('user1', 'password1'), ('user2', 'password2'), ('user3', 'password3')].

    Example:
        >>> get_instagram_accounts()
        [('user1', 'password1'), ('user2', 'password2'), ('user3', 'password3')]
    """
    account_credential_pairs = []
    instagram_usernames = [
        instagram_username.strip()
        for instagram_username in instagram_credentials.insta_usernames.split(",")
    ]
    instagram_passwords = [
        instagram_password.strip()
        for instagram_password in instagram_credentials.insta_passwords.split(",")
    ]
    for i in range(len(instagram_usernames)):
        account_credential_pairs.append(
            (instagram_usernames[i], instagram_passwords[i])
        )
    print("Available Accounts: ", account_credential_pairs)
    return account_credential_pairs


def login_instagram(user: str, password: str, withCred=False):
    """
    Login to Instagram with session handling and fallback.
    Tries loading session first unless withCred is True.
    """
    logger.info(f"{user} attempting login...")

    try:
        # Step 1: Try to create Instaloader object
        try:
            # Get the project root directory (3 levels up from services folder)
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            userposts_dir = os.path.join(project_root, "userposts")

            instagram_loader = Instaloader(
                filename_pattern="{shortcode}",
                download_pictures=False,
                download_videos=False,
                download_video_thumbnails=False,
                save_metadata=True,
                compress_json=False,
                dirname_pattern=os.path.join(userposts_dir, "{target}"),
            )
        except Exception as e:
            logger.critical(f"Failed to initialize Instaloader: {e}")
            raise

        # Step 2: Login logic
        if withCred:
            try:
                instagram_loader.login(user, password)
                logger.info(f"{user} logged in using credentials.")
                try:
                    instagram_loader.save_session_to_file()
                    logger.info(f"{user}'s session saved successfully.")
                except Exception as e:
                    logger.warning(f"Failed to save session for {user}: {e}")
            except Exception as e:
                logger.critical(f"Login with credentials failed for {user}: {e}")
                raise
        else:
            try:
                instagram_loader.load_session_from_file(user)
                if not instagram_loader.context.is_logged_in:
                    raise Exception("Session loaded but not authenticated")
                logger.info(f"{user} session loaded successfully.")
            except Exception as session_err:
                logger.warning(
                    f"{user} session failed: {session_err} — Trying login with credentials"
                )
                try:
                    instagram_loader.login(user, password)
                    logger.info(f"{user} logged in successfully.")
                    try:
                        instagram_loader.save_session_to_file()
                        logger.info(f"{user}'s session saved successfully.")
                    except Exception as save_err:
                        logger.warning(f"Failed to save session for {user}: {save_err}")
                except Exception as login_err:
                    logger.critical(
                        f"Login after session failure failed for {user}: {login_err}"
                    )
                    raise

        return instagram_loader

    except Exception as e:
        logger.critical(f"Login process failed for {user}: {e}")
        raise



def upload_photo(s3_storage, image_url, post_data, image_index=1):
    """Uploads a photo to Amazon S3 after checking if it contains clothing.

    Args:
        s3_storage: An S3 client object.
        image_url (str): The URL of the photo to be uploaded.
        post_data (dict): Additional data related to the photo, such as upload date, username, and post reference.
        image_index (int): An optional index to differentiate between multiple photos. Defaults to 1.

    Returns:
        str or bool: The S3 link of the uploaded photo if successful, False otherwise.
    """

    # First check if the image contains clothing
    clothing_prompt = "Classify image, cloth if main subject is a wearable garment then Yes, otherwise NO."
    
    try:
        logger.info(f"Checking if image contains clothing: {image_url}")
        clothing_response = get_deepseek_response(clothing_prompt, image_url)
        
        if clothing_response and clothing_response.strip().lower() in ["yes", "cloth"]:
            logger.info(f"Image contains clothing - proceeding with upload: {image_url}")
        else:
            logger.info(f"Image does not contain clothing - skipping upload: {image_url}")
            return False
            
    except Exception as e:
        logger.warning(f"Failed to check clothing in image {image_url}: {e}")
        # If clothing detection fails, skip upload to avoid non-clothing images
        logger.info(f"Skipping upload due to clothing detection failure: {image_url}")
        return False

    response = requests.get(image_url)

    if response.status_code == 200:
        year = post_data["upload_date"].split("-")[0]
        month = post_data["upload_date"].split("-")[1]
        key = f'instagram/posts/{year}/{month}/{post_data["username"]}/{post_data["post_ref"]}_{image_index}.jpg'

        s3_storage.put_object(
            Bucket="trend-analysis-data",
            Key=key,
            Body=response.content,
            ContentType="image/jpeg",
            ACL="public-read",
        )  # Set the content type accordingly
        s3_link = f"{s3_configuration.S3_BUCKET_ADDRESS}/{key}"

        logger.info(f"Image uploaded to S3 successfully to {s3_link}")
        return s3_link
    else:
        logger.warning(
            f"Failed to download image. {image_url}  Status code: {response.status_code}"
        )
        return False


# real code starts here
def process_and_upload_post(
    post, db_connection, s3_storage
):
    """Processes and uploads a post to Elasticsearch and S3.

    Args:
        post: The Instagram post object.
        instagram_loader: An Instaloader instance.
        db_connection: An Elasticsearch client object.
        s3_storage: An S3 client object.
        output_directory (str): The directory to save downloaded JSON metadata files.

    Returns:
        int: The number of images successfully uploaded.
    """

    post_data = {
        "likes_count": {str(datetime.today())[:10]: post.likes},
        "post_ref": post.shortcode,
        "hashtags": post.caption_hashtags,
        "comments_count": {str(datetime.today())[:10]: post.comments},
        "mentions": post.caption_mentions,
        "caption": post.caption,
        "location": None,
        "image_links": [],
        "extraction_time": datetime.now().isoformat(),
        "username": post.owner_username,
        "upload_date": post.date.isoformat(),
    }
    try:
        post_data["location"] = post.location
    except:
        post_data["location"] = None

    # real code
    image_count = 0
    node = post._node

    if "edge_sidecar_to_children" in node:
        for image_index, edge in enumerate(node["edge_sidecar_to_children"]["edges"]):
            s3_link = upload_photo(
                s3_storage,
                edge["node"]["display_url"],
                post_data,
                image_index=image_index,
            )
            if s3_link:
                post_data["image_links"].append(s3_link)
                image_count += 1
            else:
                logger.info(f"Skipped image {image_index} from post {post_data['post_ref']} - no clothing detected")
    else:
        s3_link = upload_photo(s3_storage, node["display_url"], post_data)
        if s3_link:
            post_data["image_links"].append(s3_link)
            image_count += 1
        else:
            logger.info(f"Skipped single image from post {post_data['post_ref']} - no clothing detected")

    # Only process posts that have at least one clothing image
    if image_count > 0:
        try:
            insert_insta_raw_post(db_connection, post_data)
            tagging_successful = tag_and_insert(db_connection, post_data)
            if tagging_successful:
                logger.info(f"Successfully processed tags for post {post_data['post_ref']}")
            # tag_and_insert already calls process_tags_and_insert internally with the correct parameters
        except Exception as e:
            logger.error(f"Processing error: {str(e)}")
    else:
        logger.info(f"Skipping post {post_data['post_ref']} - no clothing images found")

    return image_count


def download_new_user_posts(
    instagram_loader, db_connection, s3_storage, target_username, start_date, end_date
):
    """Downloads and processes new posts from a user.

    Args:
        instagram_loader: An Instaloader instance.
        db_connection: An Elasticsearch client object.
        s3_storage: An S3 client object.
        target_username (str): The username of the target user.
        start_date (datetime): The start date from which to download posts.
        end_date (datetime): The end date until which to download posts.

    Returns:
        Tuple[int, int]: A tuple containing the counts of downloaded posts and uploaded images, respectively.
    """

    # Set target Instagram username
    logger.info("downloading new user: %s", target_username)
    profile = Profile.from_username(instagram_loader.context, target_username)
    output_directory = os.path.join(os.getcwd(), "userposts", profile.username)
    os.makedirs(output_directory, exist_ok=True)
    # Retrieve and process posts
    posts = profile.get_posts()
    post_count = 0
    image_count = 0
    for post in takewhile(lambda p: p.date > start_date, posts):

        if post.date < end_date:
            if check_raw_post_exists(db_connection, post.shortcode):
                logger.info(
                    f"{target_username}: {post.shortcode} of {post.date} exits...."
                )
                time.sleep(random.randint(30, 180))
                pass
            else:
                image_count += process_and_upload_post(
                    post, db_connection, s3_storage
                )
                post_count += 1
                time.sleep(random.randint(60, 600))

    delete_dir(output_directory)

    return post_count, image_count


def delete_dir(dir):
    try:
        # Attempt to remove the folder
        shutil.rmtree(dir)
        logger.info(f"Folder '{dir}' successfully deleted.")
    except OSError as e:
        # If an error occurs (e.g., folder not found or not empty), handle it here
        logger.warning(f"delete_dir Error: {dir} : {e.strerror}")


def download_recent_posts(
    instagram_loader,
    db_connection,
    s3_storage,
    target_username,
    start_date=today_date() - timedelta(days=7),
    end_date=today_date(),
):
    """Downloads and processes recent posts from a user.

    Args:
        instagram_loader: An Instaloader instance.
        db_connection: An Elasticsearch client object.
        s3_storage: An S3 client object.
        target_username (str): The username of the target user.
        start_date (datetime): The start date from which to download posts. Defaults to 7 days ago.
        end_date (datetime): The end date until which to download posts. Defaults to today.

    Returns:
        Tuple[int, int, int]: A tuple containing the counts of downloaded posts, uploaded images, and updated posts, respectively.
    """
    # First check session is still valid
    if not instagram_loader.context.is_logged_in:
        logger.error("Session expired or invalid.")
        raise RuntimeError("Invalid session. Re-login required.")
    # First check session is still valid

    # Set target Instagram username
    profile = Profile.from_username(instagram_loader.context, target_username)
    output_directory = os.path.join(os.getcwd(), "userposts", profile.username)
    os.makedirs(output_directory, exist_ok=True)

    # Retrieve and process posts
    posts = profile.get_posts()
    post_count = 0
    image_count = 0
    update_count = 0
    for post in takewhile(lambda p: p.date > start_date, posts):
        logger.info(f"username: {target_username}, post: {post.shortcode}")
        if post.date < end_date:
            if check_raw_post_exists(db_connection, post.shortcode):
                doc = get_data_by_post_ref(db_connection, post.shortcode)
                doc["likes_count"][str(datetime.today())[:10]] = post.likes
                doc["comments_count"][str(datetime.today())[:10]] = post.comments
                update_data_by_post_ref(db_connection, post.shortcode, doc)
                update_count += 1
            else:
                post_count += 1
                image_count += process_and_upload_post(
                    post, db_connection, s3_storage
                )
        time.sleep(random.randint(40, 120))

    delete_dir(output_directory)
    logger.info("Waiting for next user...")
    time.sleep(random.randint(50, 180))
    return post_count, image_count, update_count