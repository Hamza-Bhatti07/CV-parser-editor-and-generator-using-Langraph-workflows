import os

from pydantic import BaseModel
from dotenv import load_dotenv
from google import genai
from google.genai import types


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
        "GEMINI_API_KEY is missing from .env"
    )


# Initialize Gemini client
client = genai.Client(
    api_key=GEMINI_API_KEY
)

def generate_structured_response(
    prompt: str,
    response_schema: type[BaseModel]
) -> BaseModel:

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