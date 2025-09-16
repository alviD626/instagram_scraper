from sqlalchemy import Column, Numeric, text
from app.core.config import *
import boto3


s3_configuration = S3Configs()


def create_s3_client():
    """Creates an S3 client.

    Returns:
        boto3.client: An S3 client object for interacting with Amazon S3.
    """

    s3_client = boto3.client(
        "s3",
        aws_access_key_id=s3_configuration.ACCESS_KEY,
        aws_secret_access_key=s3_configuration.SECRET_KEY,
    )
    return s3_client


def get_random_code():
    random_code = Column(
        Numeric(precision=14, scale=0),
        server_default=text("(FLOOR(RANDOM() * 9 * 1e13) + 1e13)"),
        unique=True,
    )
    return random_code
