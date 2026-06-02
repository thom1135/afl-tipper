import os
from dotenv import load_dotenv

load_dotenv()

DB_PATH = './db/afl.db'
OPENCAGE_API_KEY = os.getenv('OPENCAGE_API_KEY')