import os
import random
import time
from functools import lru_cache

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

# Load environment variables
load_dotenv()


@lru_cache(maxsize=1)
def _client_for_key(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key)


def generate_structured_response(
    prompt: str,
    response_schema: type[BaseModel],
    max_retries: int = 3
) -> BaseModel:
    if max_retries < 1:
        raise ValueError("max_retries must be at least 1.")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY is missing from the environment, .env, "
            "or Streamlit secrets."
        )

    client = _client_for_key(api_key)
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    for attempt in range(max_retries):

        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                    response_schema=response_schema
                )
            )

            if not response.text:
                raise ValueError("Gemini returned an empty response.")

            return response_schema.model_validate_json(response.text)

        except errors.ServerError as e:

            # Retry temporary server errors (such as HTTP 503).
            if e.code not in (500, 502, 503, 504):
                raise

            if attempt == max_retries - 1:
                raise

            wait_time = (2 ** attempt) + random.uniform(0, 1)

            print(
                f"Gemini server temporarily unavailable. "
                f"Retrying in {wait_time:.1f} seconds..."
            )

            time.sleep(wait_time)