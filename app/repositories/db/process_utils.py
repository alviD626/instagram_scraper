import json
import uuid
from datetime import datetime
from app.repositories.db.db_utils import get_data_by_post_ref

from app.repositories.db.database import get_session, insert_record
from app.repositories.db.db_utils import set_tagged_data_processed_true
from app.services.library import (
    CATEGORY_ID_MAP,
    CATEGORY_TAG_MAP,
    COLOR_HEX_MAP,
    COLOR_ID_MAP,
    COLOR_TAG_MAP,
    GRAPHICS_TAG_MAP,
    GRAPHICS_TYPE_MAP,
    MARKET_ID_MAP,
    MARKET_TAG_MAP,
    THEMES_TAG_MAP,
)
from app.utils.logger_setup import logger
from app.repositories.db.process_text import process_text
from app.repositories.db.schema import InstagramDataProcessed


def process_url(ref: str) -> str:
    return f"https://instagram.com/p/{ref}"


def process_numeric(data) -> int | None:
    """
    Robust numeric coercion for likes/comments counters.
    """
    try:
        if data is None:
            return None

        if isinstance(data, dict):
            numeric_values = []
            for val in data.values():
                if isinstance(val, (int, float)):
                    numeric_values.append(val)
                elif isinstance(val, str) and val.isdigit():
                    numeric_values.append(int(val))
            return int(sum(numeric_values)) if numeric_values else None

        if isinstance(data, (int, float)):
            return int(data)

        if isinstance(data, str):
            if data.isdigit():
                return int(data)
            try:
                return int(float(data))
            except ValueError:
                return None

        return None

    except Exception:
        return None


def process_keywords(keywords: list | str | dict) -> list | dict | None:
    """
    Changed: now accepts dict and passes it through unchanged so we can store
    the consolidated children bundle directly in the JSON column.
    Backwards compatible with list/str.
    """
    if isinstance(keywords, dict):
        return keywords
    if isinstance(keywords, list):
        return json.loads(json.dumps(keywords).lower())
    return [process_text(keyword) for keyword in keywords.split(",")]


def map_keyword(key: str, mapping_dict: dict) -> str | None:
    if not key:
        return None
    try:
        processed = process_text(key)
        result = mapping_dict.get(processed, None)
        if result is None:
            logger.warning(f"Unmapped keyword: '{processed}' in {mapping_dict}")
        else:
            logger.debug(f"Mapped keyword: '{processed}' → {result}")
        return result
    except Exception as e:
        logger.error(f"Error processing key '{key}': {e}")
        return None


def process_trend(trend: str) -> list | None:
    filtered = list(
        filter(
            None,
            set(map(lambda x: THEMES_TAG_MAP.get(process_text(x)), trend.split(","))),
        )
    )
    return None if not filtered else filtered


def process_tags_and_insert(conn, raw_data, tags):
    """
    Inserts exactly one processed row using the provided tags.
    If tags['feature'] is a dict, it will be stored as-is in keywords JSON.
    """
    try:
        data = {}

        data["id"] = str(uuid.uuid4())
        data["timestamp"] = datetime.now()
        data["is_error"] = False
        data["post_ref"] = raw_data["post_ref"]
        data["post_url"] = process_url(raw_data["post_ref"])
        data["upload_date"] = raw_data["upload_date"]
        data["username"] = raw_data["username"]
        data["location"] = raw_data["location"]
        data["caption"] = raw_data["caption"]
        data["hashtags"] = raw_data["hashtags"]
        data["mentions"] = raw_data["mentions"]
        data["likes_count"] = process_numeric(raw_data.get("likes_count"))
        data["comments_count"] = process_numeric(raw_data.get("comments_count"))

        # Item/Image specifics
        data["name"] = tags.get("name")
        data["keywords"] = process_keywords(tags.get("feature"))
        data["item_no"] = tags.get("item_no")
        data["image_no"] = tags.get("image_no")
        data["image_url"] = tags.get("image_link")
        data["all_image_url"] = raw_data.get("image_links", [])

        # Parent category & mapped fields
        data["market"] = map_keyword(tags.get("gender"), MARKET_TAG_MAP)
        data["base_color"] = map_keyword(tags.get("color"), COLOR_TAG_MAP)
        data["category"] = map_keyword(tags.get("category"), CATEGORY_TAG_MAP)
        data["graphics_content"] = map_keyword(tags.get("graphic"), GRAPHICS_TAG_MAP)
        data["graphics_type"] = map_keyword(data.get("graphics_content"), GRAPHICS_TYPE_MAP)
        data["themes"] = process_trend(tags.get("trend") or "")

        # IDs / hex
        data["market_id"] = map_keyword(data["market"], MARKET_ID_MAP)
        data["color_id"] = map_keyword(data["base_color"], COLOR_ID_MAP)
        data["category_id"] = map_keyword(data["category"], CATEGORY_ID_MAP)
        data["color_hex_code"] = map_keyword(data["base_color"], COLOR_HEX_MAP)

        record = InstagramDataProcessed(**data)
        session = get_session()
        insert_record(session, record=record)
        session.close()
        set_tagged_data_processed_true(conn, data["id"])

    except Exception as e:
        logger.error(f"Error processing data: {e}")
        logger.error(
            f"Raw data keys: {list(raw_data.keys()) if isinstance(raw_data, dict) else 'Not a dict'}"
        )
        logger.error(
            f"Tags keys: {list(tags.keys()) if isinstance(tags, dict) else 'Not a dict'}"
        )
        logger.error(f"Tags type: {type(tags)}")


def create_ordered_output(raw_data):
    return {
        "likes_count": process_numeric(raw_data.get("likes_count")),
        "post_ref": raw_data.get("post_ref"),
        "hashtags": raw_data.get("hashtags", []),
        "comments_count": process_numeric(raw_data.get("comments_count")),
        "mentions": raw_data.get("mentions", []),
        "caption": raw_data.get("caption"),
        "location": raw_data.get("location"),
        "image_links": raw_data.get("image_links", []),
        "extraction_time": raw_data.get("extraction_time"),
        "username": raw_data.get("username"),
        "upload_date": raw_data.get("upload_date"),
    }


def process_single_tag_and_insert(conn, tag_data):
    """
    Legacy helper used by the maintenance endpoint.
    (Unchanged)
    """
    try:
        post_ref = tag_data.get("post_ref")
        raw_data = get_data_by_post_ref(conn, post_ref)
        if not raw_data:
            logger.error(f"No raw data found for post_ref: {post_ref}")
            return

        data = {}

        data["id"] = str(uuid.uuid4())
        data["timestamp"] = datetime.now()
        data["post_ref"] = tag_data.get("post_ref")
        data["post_url"] = process_url(tag_data.get("post_ref", ""))
        data["upload_date"] = raw_data.get("upload_date")
        data["username"] = raw_data.get("username")
        data["location"] = raw_data.get("location")
        data["caption"] = raw_data.get("caption")
        data["hashtags"] = raw_data.get("hashtags")
        data["mentions"] = raw_data.get("mentions")
        data["likes_count"] = process_numeric(raw_data.get("likes_count"))
        data["comments_count"] = process_numeric(raw_data.get("comments_count"))

        data["item_no"] = tag_data.get("item_no")
        data["image_no"] = tag_data.get("image_no")
        data["image_url"] = tag_data.get("image_link")
        data["all_image_url"] = raw_data.get("image_links", [])
        data["name"] = tag_data.get("name")
        data["keywords"] = process_keywords(tag_data.get("feature"))

        data["market"] = map_keyword(tag_data.get("gender"), MARKET_TAG_MAP)
        data["base_color"] = map_keyword(tag_data.get("color"), COLOR_TAG_MAP)
        data["category"] = map_keyword(tag_data.get("category"), CATEGORY_TAG_MAP)
        data["graphics_content"] = map_keyword(tag_data.get("graphic"), GRAPHICS_TAG_MAP)
        data["graphics_type"] = map_keyword(data.get("graphics_content"), GRAPHICS_TYPE_MAP)
        data["themes"] = process_trend(tag_data.get("trend") or "")

        data["market_id"] = map_keyword(data["market"], MARKET_ID_MAP)
        data["color_id"] = map_keyword(data["base_color"], COLOR_ID_MAP)
        data["category_id"] = map_keyword(data["category"], CATEGORY_ID_MAP)
        data["color_hex_code"] = map_keyword(data["base_color"], COLOR_HEX_MAP)
        data["is_error"] = False

        record = InstagramDataProcessed(**data)
        session = get_session()
        insert_record(session, record=record)
        session.close()
        set_tagged_data_processed_true(conn, data["id"])
    except Exception as e:
        logger.error(f"Error processing single tag data: {e}")




# process_utils.py

def insert_parent_and_children(conn, raw_data, parent_item, children_items, image_no, image_link):
    """
    Inserts exactly ONE parent processed row for the image, and then one child row per extra item.
    Children rows reference the parent row via parent_id.

    Returns: parent_id (uuid string)
    """
    # --- Parent payload (mirrors your consolidated parent logic) ---
    parent_data = {}
    parent_data["id"] = str(uuid.uuid4())
    parent_data["timestamp"] = datetime.now()
    parent_data["is_error"] = False
    parent_data["post_ref"] = raw_data["post_ref"]
    parent_data["post_url"] = process_url(raw_data["post_ref"])
    parent_data["upload_date"] = raw_data["upload_date"]
    parent_data["username"] = raw_data["username"]
    parent_data["location"] = raw_data["location"]
    parent_data["caption"] = raw_data["caption"]
    parent_data["hashtags"] = raw_data["hashtags"]
    parent_data["mentions"] = raw_data["mentions"]
    parent_data["likes_count"] = process_numeric(raw_data.get("likes_count"))
    parent_data["comments_count"] = process_numeric(raw_data.get("comments_count"))

    parent_data["item_no"] = 0
    parent_data["image_no"] = image_no
    parent_data["image_url"] = image_link
    parent_data["all_image_url"] = raw_data.get("image_links", [])
    parent_data["name"] = parent_item.get("name", "")
    parent_data["keywords"] = process_keywords(parent_item.get("feature"))

    parent_data["market"] = map_keyword(parent_item.get("gender"), MARKET_TAG_MAP)
    parent_data["base_color"] = map_keyword(parent_item.get("color"), COLOR_TAG_MAP)
    parent_data["category"] = map_keyword(parent_item.get("category"), CATEGORY_TAG_MAP)
    parent_data["graphics_content"] = map_keyword(parent_item.get("graphic"), GRAPHICS_TAG_MAP)
    parent_data["graphics_type"] = map_keyword(parent_data.get("graphics_content"), GRAPHICS_TYPE_MAP)
    parent_data["themes"] = process_trend(parent_item.get("trend") or "")

    parent_data["market_id"] = map_keyword(parent_data["market"], MARKET_ID_MAP)
    parent_data["color_id"] = map_keyword(parent_data["base_color"], COLOR_ID_MAP)
    parent_data["category_id"] = map_keyword(parent_data["category"], CATEGORY_ID_MAP)
    parent_data["color_hex_code"] = map_keyword(parent_data["base_color"], COLOR_HEX_MAP)

    # IMPORTANT: it's a parent row → parent_id stays NULL
    parent_record = InstagramDataProcessed(**parent_data)
    session = get_session()
    insert_record(session, record=parent_record)
    session.close()

    # --- Child rows (one per extra item) ---
    for idx, child in enumerate(children_items, start=1):
        child_data = {}
        child_data["id"] = str(uuid.uuid4())
        child_data["timestamp"] = datetime.now()
        child_data["is_error"] = False
        child_data["post_ref"] = raw_data["post_ref"]
        child_data["post_url"] = process_url(raw_data["post_ref"])
        child_data["upload_date"] = raw_data["upload_date"]
        child_data["username"] = raw_data["username"]
        child_data["location"] = raw_data["location"]
        child_data["caption"] = raw_data["caption"]
        child_data["hashtags"] = raw_data["hashtags"]
        child_data["mentions"] = raw_data["mentions"]
        child_data["likes_count"] = process_numeric(raw_data.get("likes_count"))
        child_data["comments_count"] = process_numeric(raw_data.get("comments_count"))

        child_data["item_no"] = idx  # children numbered 1..N
        child_data["image_no"] = image_no
        child_data["image_url"] = image_link
        child_data["all_image_url"] = raw_data.get("image_links", [])
        child_data["name"] = child.get("name", "")
        child_data["keywords"] = process_keywords(child.get("feature"))

        child_data["market"] = map_keyword(child.get("gender"), MARKET_TAG_MAP)
        child_data["base_color"] = map_keyword(child.get("color"), COLOR_TAG_MAP)
        child_data["category"] = map_keyword(child.get("category"), CATEGORY_TAG_MAP)
        child_data["graphics_content"] = map_keyword(child.get("graphic"), GRAPHICS_TAG_MAP)
        child_data["graphics_type"] = map_keyword(child_data.get("graphics_content"), GRAPHICS_TYPE_MAP)
        child_data["themes"] = process_trend(child.get("trend") or "")

        child_data["market_id"] = map_keyword(child_data["market"], MARKET_ID_MAP)
        child_data["color_id"] = map_keyword(child_data["base_color"], COLOR_ID_MAP)
        child_data["category_id"] = map_keyword(child_data["category"], CATEGORY_ID_MAP)
        child_data["color_hex_code"] = map_keyword(child_data["base_color"], COLOR_HEX_MAP)

        # Link child → parent
        child_data["parent_id"] = parent_data["id"]

        child_record = InstagramDataProcessed(**child_data)
        session = get_session()
        insert_record(session, record=child_record)
        session.close()

    # Optional: mark the tagged doc “processed” using the parent id
    set_tagged_data_processed_true(conn, parent_data["id"])

    return parent_data["id"]
