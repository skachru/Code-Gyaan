from orion_agent.llm import FAST, get_llm
from orion_agent.llm import structured
from orion_agent.schemas import CodeOutput

import os
from dotenv import load_dotenv
load_dotenv()

print("API key loaded" if os.getenv("OPENROUTER_API_KEY") else "API key NOT found: copy .env.example to .env")

llm = get_llm(FAST)

result = llm.invoke("Write a Python function that checks if a number is prime")
print("111111"+result.content)

structured_llm = structured(llm, CodeOutput)
result = structured_llm.invoke("Write a Python function that checks if a number is prime")
print(result)
