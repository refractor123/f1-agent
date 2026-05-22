from dotenv import load_dotenv
import os
load_dotenv()
key = os.getenv("ANTHROPIC_API_KEY")
print("Key loaded:", key[:12], "...") if key else print("ERROR: key not found")
print("All good!")
