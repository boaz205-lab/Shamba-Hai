import os
from dotenv import load_dotenv

load_dotenv()
LLM_API_KEY = os.getenv("LLM_API_KEY")
JWT_SECRET = os.getenv("JWT_SECRET")