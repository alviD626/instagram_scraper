# routes.py
import time
import random
from fastapi import APIRouter, HTTPException, BackgroundTasks
from psycopg2 import IntegrityError
from app.repositories.db.db_utils import (
    establish_connection,
    close_connection,
    insert_user,
    create_table,
)
from app.repositories.db.process_utils import (
    process_tags_and_insert,
    process_single_tag_and_insert,
)
from app.services.new_post_downloader import new_user_post_downloader
from app.services.recent_post_downloader import recent_post_downloader
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from app.schemas.instagram_models import InstagramUser
from app.utils.logger_setup import logger

router = APIRouter()
scheduler = BackgroundScheduler()
scheduler.start()


@router.post("/add-instagram-user")
async def add_instagram_user(instagram_user_data: InstagramUser):
    """Defines an endpoint for adding an Instagram user.

    Args:
        instagram_user_data (InstagramUser): An InstagramUser object containing the influencer_username and infulner_adding_time timestamp of the user to add.

    Returns:
        dict: A dictionary containing a detail message indicating the user was added.

    Raises:
        HTTPException: If there is an error during database connection or user insertion.
    """
    user_data = instagram_user_data.model_dump()
    influencer_username = user_data["influencer_username"]
    infulner_adding_time = user_data["infulner_adding_time"]

    # Step 1: Establish database connection
    try:
        db_connection = establish_connection()
    except ConnectionError as ce:
        logger.error("DB ConnectionError: %s", str(ce))
        raise HTTPException(status_code=500, detail=str(ce))
    except Exception as e:
        logger.error("Unexpected DB error: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))

    # Step 2: Create table if it doesn't exist
    try:
        create_table(db_connection)
    except Exception as e:
        logger.warning(f"Could not create table: {e}")

    # Step 3: Attempt user insertion with retry on unexpected error
    try:
        return insert_user(
            db_connection,
            influencer_username,
            last_download=infulner_adding_time,
            downloaded_since=infulner_adding_time,
        )

    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    except IntegrityError as ie:
        raise HTTPException(status_code=400, detail=str(ie))

    except Exception as e:
        logger.warning(
            "Unexpected insertion error for %s: %s", influencer_username, str(e)
        )
        wait_seconds = random.randint(
            600, 1200
        )  # Random wait time between 10 to 20 minutes
        logger.info(
            f"Waiting for {wait_seconds//60} minutes before retrying insertion for {influencer_username}..."
        )
        time.sleep(wait_seconds)
        try:
            logger.info(f"Retrying insertion for {influencer_username} after wait...")
            return insert_user(
                db_connection,
                influencer_username,
                last_download=infulner_adding_time,
                downloaded_since=infulner_adding_time,
            )
        except Exception as retry_err:
            logger.critical(
                "Retry insertion failed for %s: %s", influencer_username, str(retry_err)
            )
            raise HTTPException(status_code=500, detail=[{"msg": str(retry_err)}])


@router.get("/start-new-user-post-downloader")
async def start_post_downloader(post_download_tasks: BackgroundTasks):
    """Defines an endpoint for starting a new user post downloader.

    Args:
        post_download_tasks (BackgroundTasks): A background task manager for running tasks asynchronously.

    Returns:
        dict: A dictionary containing a detail message indicating the post download has started.
    """

    post_download_tasks.add_task(new_user_post_downloader)
    logger.info("Post Downloader has started!!!")
    return {"detail": "New Users Post Download has started."}


@router.get("/start-recent-post-downloader")
async def start_recent_post_downloader(post_download_tasks: BackgroundTasks):
    """Defines an endpoint for starting a recent post downloader.

    Args:
        post_download_tasks (BackgroundTasks): A background task manager for running tasks asynchronously.

    Returns:
        dict: A dictionary containing a detail message indicating the recent post download has started.
    """
    post_download_tasks.add_task(recent_post_downloader)
    logger.info("Recent Post Downloader has started!!!")
    return {"detail": "Recent Post Download has started."}


"""Defines a cron trigger to start a task daily at time in the Asia/Dhaka timezone.

Attributes:
    hour (str): The hour at which the task triggers.
    minute (str): The minute at which the task triggers.
    second (str): The second at which the task triggers.
    timezone (str): The timezone in which the trigger operates.
"""


def start_new_user_post_downloader():
    """Starts the new user post downloader function.

    Returns:
        None
    """
    # requests.get(f"{app_config.host}:{app_config.port}/start_new_user_post_downloader")
    new_user_post_downloader()
    logger.info("New User's Post Download Started at %s", time.time())


def start_recent_post_downloader():
    """
    Starts the recent post downloader function.

    Returns:
        None
    """

    recent_post_downloader()
    logger.info("User's new post downloader started at %s", time.time())


scheduler = BackgroundScheduler()
scheduler.start()


@router.post("/schedule-new-users-posts-downloader")
def schedule_recent_posts(day="*", hour="9", minute="31", second="0"):
    """
    Schedule a job to download new user posts at a specified time.

    Parameters:
        hour (int): The hour at which the job should be scheduled.
        minute (int): The minute at which the job should be scheduled.
        second (int): The second at which the job should be scheduled.

    Returns:
        dict: A dictionary containing a detail message confirming the scheduling of the job.

    Raises:
        Exception: Any exception that might occur during the scheduling process.

    Notes:
        This function removes any existing job with the ID 'download_new_user_posts_job'
        before scheduling a new job with the provided time parameters. The new job is
        scheduled using a CronTrigger based on the provided hour, minute, and second,
        with year, month, and day set to '*'. The timezone used for scheduling is 'Asia/Dhaka'.
        After scheduling the new job, the current list of jobs is printed.

    Example:
        >>> schedule_recent_posts(10, 30, 0)
        {'detail': 'New User Post Download has been scheduled.'}
    """
    try:
        scheduler.remove_job("download_new_user_posts_job")
    except:
        pass

    download_new_user_posts_tigger = CronTrigger(
        year="*",
        month="*",
        day="*",
        hour=hour,
        minute=minute,
        second=second,
        timezone="Asia/Dhaka",
    )
    scheduler.add_job(
        start_new_user_post_downloader,
        download_new_user_posts_tigger,
        id="download_new_user_posts_job",
    )
    scheduler.print_jobs()

    return {"detail": "New User Post Download has been scheduled."}


@router.post("/process-existing-tagged-data")
async def process_existing_tagged_data():
    """Process existing tagged data that hasn't been processed yet"""
    try:
        db_connection = establish_connection()
        cur = db_connection.cursor()

        # Get all unprocessed tags
        cur.execute("SELECT data FROM instagram_data_tagged WHERE is_processed = FALSE")
        rows = cur.fetchall()

        if not rows:
            close_connection(db_connection)
            return {"message": "No unprocessed tagged data found."}

        for row in rows:
            try:
                tag_data = row[0]
                # For backward compatibility, we'll use the legacy function
                # since we only have tag data, not raw data
                process_single_tag_and_insert(db_connection, tag_data)
            except Exception as tag_err:
                logger.warning(f"Failed to process one tag: {tag_err}")

        close_connection(db_connection)
        return {"message": "Successfully processed existing tagged data"}

    except Exception as e:
        logger.error(f"Error processing existing tagged data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/schedule-recent-posts-downloader")
def schedule_recent_posts(day="*", hour="9", minute="30", second="0"):
    """
    Schedule a job to download recent posts at a specified time.

    Parameters:
        hour (int): The hour at which the job should be scheduled.
        minute (int): The minute at which the job should be scheduled.
        second (int): The second at which the job should be scheduled.

    Returns:
        dict: A dictionary containing a detail message confirming the scheduling of the job.

    Raises:
        Exception: Any exception that might occur during the scheduling process.

    Notes:
        This function removes any existing job with the ID 'download_recent_posts_job'
        before scheduling a new job with the provided time parameters. The new job is
        scheduled using a CronTrigger based on the provided hour, minute, and second,
        with year, month, and day set to '*'. The timezone used for scheduling is 'Asia/Dhaka'.
        After scheduling the new job, the current list of jobs is printed.

    Example:
        >>> schedule_recent_posts(10, 30, 0)
        {'detail': 'Recent Post Download has been scheduled.'}
    """

    try:
        scheduler.remove_job("download_recent_posts_job")
    except:
        pass

    download_recent_posts_tigger = CronTrigger(
        year="*",
        month="*",
        day="*",
        hour=hour,
        minute=minute,
        second=second,
        timezone="Asia/Dhaka",
    )
    scheduler.add_job(
        start_recent_post_downloader,
        download_recent_posts_tigger,
        id="download_recent_posts_job",
    )
    scheduler.print_jobs()
    return {"detail": "Recent Post Download has been scheduled."}






# testing endpoints
import json
@router.post("/migrate-duplicate-data")
async def migrate_duplicate_data():
    """Migrate existing duplicate records to aggregated format"""
    try:
        db_connection = establish_connection()
        cur = db_connection.cursor()
        
        # Find duplicate images (same post_ref + image_no, different item_no)
        cur.execute("""
            SELECT post_ref, image_no, COUNT(*) as count
            FROM instagram_data_processed 
            GROUP BY post_ref, image_no 
            HAVING COUNT(*) > 1
        """)
        
        duplicates = cur.fetchall()
        migrated_count = 0
        
        for post_ref, image_no, count in duplicates:
            # Get all records for this image
            cur.execute("""
                SELECT * FROM instagram_data_processed 
                WHERE post_ref = %s AND image_no = %s
            """, (post_ref, image_no))
            
            records = cur.fetchall()
            if len(records) <= 1:
                continue
                
            # Aggregate the data
            categories = []
            colors = []
            names = []
            
            for record in records:
                if record['category']: categories.append(record['category'])
                if record['base_color']: colors.append(record['base_color'])
                if record['name']: names.append(record['name'])
            
            # Update first record with aggregated data
            first_record = records[0]
            cur.execute("""
                UPDATE instagram_data_processed 
                SET category = %s, base_color = %s, name = %s
                WHERE id = %s
            """, (
                json.dumps(list(set(categories))),
                json.dumps(list(set(colors))),
                " + ".join(set(names)),
                first_record['id']
            ))
            
            # Delete duplicate records
            for record in records[1:]:
                cur.execute("""
                    DELETE FROM instagram_data_processed WHERE id = %s
                """, (record['id'],))
            
            migrated_count += len(records) - 1
        
        db_connection.commit()
        close_connection(db_connection)
        
        return {"message": f"Successfully migrated {migrated_count} duplicate records"}
        
    except Exception as e:
        logger.error(f"Error migrating duplicate data: {e}")
        raise HTTPException(status_code=500, detail=str(e))