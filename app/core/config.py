import os
from dotenv import load_dotenv
from typing import Union
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv(".env", override=True)

"""Defines settings and models for the application.

Loads environment variables from a .env file and provides settings for connecting to Elasticsearch,
S3, and the database. Also defines the application's configurations and response model.

Attributes:
    ELASTIC_ADDRESS (str): The address of the Elasticsearch instance.
    ELASTIC_USERNAME (str): The username for connecting to Elasticsearch.
    ELASTIC_PASSWORD (str): The password for connecting to Elasticsearch.
    ACCESS_KEY (str): The access key for connecting to S3.
    SECRET_KEY (str): The secret key for connecting to S3.
    S3_BUCKET_ADDRESS (str): The address of the S3 bucket.
    host (str): The host address for the database.
    dbname (str): The name of the database.
    user (str): The username for connecting to the database.
    password (str): The password for connecting to the database.
    port (str): The port number for the database.
    title (str): The title of the application.
    version (str): The version of the application.
    service_host (str): The host address for the service.
    service_port (str): The port number for the service.
"""


class ElasticConfigs(BaseSettings):
    ELASTIC_ADDRESS: str = os.getenv("ELASTIC_ADDRESS")
    ELASTIC_USERNAME: str = os.getenv("ELASTIC_USERNAME")
    ELASTIC_PASSWORD: str = os.getenv("ELASTIC_PASSWORD")


class S3Configs(BaseSettings):
    ACCESS_KEY: str = os.getenv("S3_ACCESS_KEY")
    SECRET_KEY: str = os.getenv("S3_SECRET_KEY")
    S3_BUCKET_ADDRESS: str = os.getenv("S3_BUCKET_ADDRESS")


class DbConfigs(BaseSettings):

    host: str = os.getenv("db_host")
    dbname: str = os.getenv("db_dbname")
    dbuser: str = os.getenv("db_user")
    password: str = os.getenv("db_password")
    port: str = os.getenv("db_port")


class AppConfigs(BaseSettings):
    title: str = "Instagram Scrapper"
    version: str = "0.1"
    service_host: str = os.getenv("service_host")
    service_port: str = os.getenv("service_port")


class InstaCreds(BaseSettings):
    insta_usernames: str = os.getenv("insta_usernames")
    insta_passwords: str = os.getenv("insta_passwords")


class TaggingConfigs(BaseSettings):
    model_config = SettingsConfigDict(protected_namespaces=("settings_",))
    deepseek_api: str = os.getenv("deepseek_api")
    deepseek_api_key: str = os.getenv("deepseek_api_key")
    model_name: str = os.getenv("model_name")
    source_table: str = os.getenv("source_table")
    dest_table: str = os.getenv("dest_table")
    

class ScrapingConfigs(BaseSettings):
    keep_temp_folders: bool = os.getenv("KEEP_TEMP_FOLDERS", "false").lower() == "true"