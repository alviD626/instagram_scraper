import re

import nltk
from nltk.corpus import stopwords
from nltk.stem import PorterStemmer
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize


nltk.download("stopwords", quiet=True)
nltk.download("wordnet", quiet=True)

stop_words = set(stopwords.words("english"))
lemmatizer = WordNetLemmatizer()
stemmer = PorterStemmer()


def lemmatize(text: str) -> str:
    return lemmatizer.lemmatize(text.lower())


def stem(text: str) -> str:
    return stemmer.stem(text.lower())


def remove_stopwords(text: str) -> str:
    words = word_tokenize(text.lower())
    filtered_words = [word for word in words if word not in stop_words]
    return " ".join(filtered_words)


def remove_punctuation(text: str) -> str:
    return re.sub(r"[^\w\d\s\/\-\_]", "", text)


def remove_whitespace(text: str) -> str:
    return re.sub(r"\s{2,}", " ", text).strip()


def process_text(text: str) -> str:
    """Remove punctuations, redundant whitespace, lowercase, and lemmatize the text."""
    try:
        return lemmatize(remove_whitespace(remove_punctuation(text.lower())))
    except AttributeError:
        return ""
