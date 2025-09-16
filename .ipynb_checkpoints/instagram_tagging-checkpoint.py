from logger_setup import logger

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
    "gender": "male or female or child",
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