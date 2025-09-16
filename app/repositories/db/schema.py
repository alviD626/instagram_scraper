from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    Text,
    Boolean,
    UUID,
    JSON,
    Numeric,
    text,
)

from app.repositories.db.database import Base


class InstagramDataRaw(Base):
    __tablename__ = "instagram_data_raw"
    post_ref = Column(String, nullable=False, primary_key=True)
    id = Column(UUID(as_uuid=True), nullable=False)
    is_tagged = Column(Boolean, default=False)
    data = Column(JSON, default=None)


class InstagramDataTagged(Base):
    __tablename__ = "instagram_data_tagged"
    id = Column(String, primary_key=True, nullable=False)
    uid = Column(UUID(as_uuid=True), nullable=False)
    is_processed = Column(Boolean, default=False)
    data = Column(JSON, default=None)

class InstagramDataProcessed(Base):
    __tablename__ = "instagram_data_processed"

    # identity / lifecycle
    id = Column(UUID(as_uuid=True), primary_key=True, nullable=False)
    timestamp = Column(DateTime, nullable=False)
    is_error = Column(Boolean, default=False, nullable=False)

    # post-level
    post_ref = Column(String, nullable=False)
    post_url = Column(String)
    upload_date = Column(DateTime)
    username = Column(String)
    location = Column(String)
    caption = Column(Text)
    hashtags = Column(JSON)
    mentions = Column(JSON)
    likes_count = Column(Numeric)
    comments_count = Column(Numeric)

    # item/image-level
    name = Column(String)
    keywords = Column(JSON)
    item_no = Column(Integer)
    image_no = Column(Integer)
    image_url = Column(String)
    all_image_url = Column(JSON)

    # normalized attributes
    market = Column(String)
    base_color = Column(String)
    category = Column(String)
    graphics_content = Column(String)
    graphics_type = Column(String)
    themes = Column(String)
    market_id = Column(Integer)
    color_id = Column(Integer)
    category_id = Column(Integer)
    color_hex_code = Column(String)

    # NEW: self-reference
    parent_id = Column(UUID(as_uuid=True), nullable=True)  # NULL => parent row