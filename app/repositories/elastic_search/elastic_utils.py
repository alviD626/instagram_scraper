from datetime import datetime
from elasticsearch import Elasticsearch
from app.core.config import *
from app.utils.logger_setup import logger


elasticConfigs = ElasticConfigs()


def es_connection():
    """Establishes a connection to Elasticsearch.

    Returns:
        Elasticsearch: An Elasticsearch client object for interacting with the Elasticsearch cluster.

    Raises:
        ConnectionError: If the connection to the Elasticsearch cluster fails.
    """

    try:
        es = Elasticsearch(
            hosts=[elasticConfigs.ELASTIC_ADDRESS],
            basic_auth=[
                elasticConfigs.ELASTIC_USERNAME,
                elasticConfigs.ELASTIC_PASSWORD,
            ],
            verify_certs=False,
            ssl_show_warn=False,
        )
        return es

    except Exception as e:
        logger.critical(f"Failed to connect with Elastic Search..., error: {e}")
        raise ConnectionError


def insert_into_es(es, data):
    """Inserts data into Elasticsearch.

    Args:
        es (Elasticsearch): An Elasticsearch client object.
        data (dict): The data to be inserted into Elasticsearch.

    Returns:
        None
    """
    try:
        data["extraction_time"] = datetime.now()
        resp = es.index(index="instagram_data", id=data["post_ref"], body=data)
        logger.info(f"inserted {data['post_ref']} of {data['username']} to ES..")
    except:
        logger.critical("Failed to insert data to Elastic Search!!")


def get_all_data_from_index(es, index):
    page_size = 1000  # Adjust the page size as needed
    page = es.search(
        index=index,
        query={"match_all": {}},
        size=page_size,
        scroll="2m",  # Keep the search context alive for 2 minutes
    )
    sid = page["_scroll_id"]
    scroll_size = page["hits"]["total"]["value"]

    all_data = []
    while scroll_size > 0:
        all_data.extend([hit["_source"] for hit in page["hits"]["hits"]])
        page = es.scroll(scroll_id=sid, scroll="2m")
        sid = page["_scroll_id"]
        scroll_size = len(page["hits"]["hits"])

    return all_data


if __name__ == "__main__":
    pass
