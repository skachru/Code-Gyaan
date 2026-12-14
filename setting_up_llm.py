import os
from dotenv import load_dotenv
load_dotenv()


print("API key loaded" if os.getenv("OPENROUTER_API_KEY") else "API key NOT found: copy .env.example to .env")

from orion_agent.llm import FAST, get_llm

llm = get_llm(FAST)
print(llm.invoke("Say hello in one sentence.").content)