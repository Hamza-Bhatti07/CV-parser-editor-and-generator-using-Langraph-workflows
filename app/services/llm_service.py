import os

from pydantic import BaseModel
from dotenv import load_dotenv
from google import genai
from google.genai import types, errors
import time
import random



# Load environment variables
load_dotenv()


# Get configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)


# Validate API key
if not GEMINI_API_KEY:
    raise ValueError(
        "GEMINI_API_KEY is missing from the environment, .env, "
        "or Streamlit secrets."
    )


# Initialize Gemini client
client = genai.Client(
    api_key=GEMINI_API_KEY
)

def generate_structured_response(
    prompt: str,
    response_schema: type[BaseModel],
    max_retries: int = 3
) -> BaseModel:

    for attempt in range(max_retries):

        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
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