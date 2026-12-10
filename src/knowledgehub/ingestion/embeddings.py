from langchain_google_genai import GoogleGenerativeAIEmbeddings

from knowledgehub.config.settings import get_settings


def get_embeddings(settings=None):
    cfg = settings or get_settings()
    return GoogleGenerativeAIEmbeddings(
        model=cfg.gemini_embedding_model,
        google_api_key=cfg.gemini_api_key,
    )
