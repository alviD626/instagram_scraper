from app.ml_models.deepseek_utils import *
from app.repositories.db.db_utils import *
from app.repositories.db.process_utils import *
from app.utils.logger_setup import logger
import json
import uuid
import re

# NOTE: Prompt unchanged as requested
query = """

Is any clothing item visible? If not then send an empty list response. Otherwise-

detect the clothing items. Then  exclude footwear, shoes and accessories. for each clothing item
return following values as json for clothing items only:
{
"isClothingPresent": "is any clothing item except footware, shoes and accessories detected? yes/no",
"total items" : total number of items detected?,
"items_list": [{
"category": what is the main category of this cloth?,
"color": "color of the item?",
"gender": "men or women or child",
"graphic": "what is the main graphic/print/emboidary of this item?",
"feature": "keywords for main feature of the item, Special feature, Design Language, Style",
"silhouette": "silhouette of the item?"
"trend": "What are the fashion trends keyword in the clothing item? ",
"keywords": ["give keywords as a comma seperated list that can be used to describe the item and use in search"],
"name": "give a name to the product"
""
}]

}


Output: JSON file

"""

query_prompt = query


def _strip_code_fences(text: str) -> str:
    if not text:
        return text
    s = re.sub(r"^\s*```(?:json)?\s*", "", text.strip(), flags=re.IGNORECASE)
    s = re.sub(r"\s*```\s*$", "", s)
    return s.strip()


def _loose_json_cleanup(text: str) -> str:
    if not text:
        return text
    s = text.encode("utf-8", "ignore").decode("utf-8", "ignore").strip()
    # If already valid, return
    try:
        json.loads(s)
        return s
    except Exception:
        pass
    # Heuristic fixes: single-quoted keys/values and trailing commas
    s = re.sub(r'([{\[,]\s*)\'([^\'"]+)\'\s*:', r'\1"\2":', s)      # keys
    s = re.sub(r':\s*\'([^\'"]*)\'', r': "\1"', s)                  # values
    s = re.sub(r",\s*([}\]])", r"\1", s)                            # trailing commas
    return s


def _parse_deepseek_json(raw_text: str):
    if not raw_text:
        return None
    cleaned = _strip_code_fences(raw_text)
    try:
        return json.loads(cleaned)
    except Exception:
        pass
    cleaned2 = _loose_json_cleanup(cleaned)
    try:
        return json.loads(cleaned2)
    except Exception:
        return None

def tag_and_insert(db_connection, post_data, query_prompt=query_prompt):
    """
    Behavior:
    - For each image:
      * Insert every detected item into instagram_data_tagged (audit, unchanged).
      * Create ONE parent from the first detected item, and treat remaining items as children.
      * Persist to instagram_data_processed by calling insert_parent_and_children(...),
        which writes one parent row (parent_id=NULL) and N child rows (parent_id=<parent>).

    No schema or prompt changes.
    """
    any_image_processed = False

    for image_no, image_link in enumerate(post_data.get("image_links", [])):
        try:
            # 1) Model call
            try:
                response_text = get_deepseek_response(query_prompt, image_link)

                # Optional: debug logging
                print(f"\nDEEPSEEK RESPONSE for Image {image_no}")
                print(f"Image URL: {image_link}")
                print(f"Response: {response_text}")
                print("\n \n")

            except Exception as e:
                logger.warning(f"Failed to get model response: {e}")
                continue

            # 2) Parse robustly
            response = _parse_deepseek_json(response_text)
            if not isinstance(response, dict):
                logger.warning("Model response is not a JSON object (or unparseable); skipping image")
                continue

            # 3) If clothing present, collect per-item tags and aggregate
            if str(response.get("isClothingPresent", "no")).strip().lower() == "yes":
                items = response.get("items_list", []) or []

                # Per-image collections for consolidated insight (optional to keep)
                all_categories = []
                all_colors = []
                all_graphics = []
                all_silhouettes = []
                all_trends = []
                all_names = []
                all_keywords = []  # flattened keywords from items
                all_features = []

                parent_item = None
                children_items = []

                for cloth_no, cloth in enumerate(items):
                    try:
                        # Normalize fields
                        category = str(cloth.get("category", "")).lower()
                        color = str(cloth.get("color", "")).lower()
                        gender = str(cloth.get("gender", "")).lower()
                        graphic = str(cloth.get("graphic", "")).lower()
                        feature = str(cloth.get("feature", "")).lower()
                        silhouette = str(cloth.get("silhouette", "")).lower()
                        trend = str(cloth.get("trend", "")).lower()
                        name = str(cloth.get("name", "")).lower()

                        keywords = cloth.get("keywords", [])
                        if isinstance(keywords, list):
                            flattened_keywords = [str(k).lower() for k in keywords if str(k).strip()]
                        else:
                            flattened_keywords = [s.strip().lower() for s in str(keywords).split(",") if s.strip()]

                        # Accumulate for optional analytics/debug
                        if category: all_categories.append(category)
                        if color: all_colors.append(color)
                        if graphic: all_graphics.append(graphic)
                        if silhouette: all_silhouettes.append(silhouette)
                        if trend: all_trends.append(trend)
                        if name: all_names.append(name)
                        if feature: all_features.append(feature)
                        if flattened_keywords: all_keywords.extend(flattened_keywords)

                        # First item → parent; others → children
                        normalized_item = {
                            "category": category,
                            "color": color,
                            "gender": gender,
                            "graphic": graphic,
                            "feature": feature,
                            "silhouette": silhouette,
                            "trend": trend,
                            "name": name,
                            "keywords": flattened_keywords,
                        }
                        if cloth_no == 0:
                            parent_item = normalized_item
                        else:
                            children_items.append(normalized_item)

                        # Insert per-item into instagram_data_tagged (unchanged, for audit)
                        tags = {
                            "id": f"{post_data['post_ref']}_{image_no}_{cloth_no}",
                            "uid": str(uuid.uuid4()),
                            "post_ref": post_data["post_ref"],
                            "image_no": image_no,
                            "item_no": cloth_no,
                            "name": name,
                            "gender": gender,
                            "category": category,
                            "color": color,
                            "graphic": graphic,
                            "feature": feature,
                            "silhouette": silhouette,
                            "trend": trend,
                            "styles": " , ".join(flattened_keywords),
                            "image_link": image_link,
                            "user_id": post_data.get("username", "unknown"),
                            "is_processed": False,
                        }
                        try:
                            insert_insta_tagged_data(db_connection, tags)
                        except Exception as e:
                            logger.warning(f"Failed inserting to tagged DB: {e}")
                            continue

                    except Exception as e:
                        logger.warning(f"Unexpected error in cloth processing: {e}")
                        continue

                # 4) After iterating items of this image, write ONE parent row + children
                if parent_item:
                    try:
                        insert_parent_and_children(
                            db_connection,
                            raw_data=post_data,
                            parent_item=parent_item,
                            children_items=children_items,
                            image_no=image_no,
                            image_link=image_link,
                        )
                        any_image_processed = True
                    except Exception as e:
                        logger.warning(f"Failed writing parent/children rows: {e}")

                # Mark the raw post tagged once per post_ref (even if no children)
                try:
                    set_raw_data_tagged_true(db_connection, post_data["post_ref"])
                except Exception as e:
                    logger.warning(f"Failed to set raw data tagged true: {e}")

            # if not clothing → just skip the image
        except Exception as e:
            logger.warning(f"Unexpected error in image processing: {e}")
            continue

    return any_image_processed