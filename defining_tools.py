from paths import get_workspace
from codegyaan_agent.tools import basic_tools

tools = basic_tools(get_workspace())
# The decorator turns the docstring and type hints into the schema the model sees.
for t in tools:
    print(f"{t.name}: {t.description}")
    print(f"  schema: {t.args_schema.model_json_schema()['properties']}\n")

# Open codegyaan_agent/tools.py to read the three functions. Every path is resolved
# against workspace/ and an escape comes back as an "Error: ..." string.