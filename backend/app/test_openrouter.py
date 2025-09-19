# test_openrouter.py
import asyncio
import traceback
from openrouter_client import query_model

async def run():
    try:
        prompt = "test prompt"
        r = await query_model(prompt)
        print("RESULT:", r)
    except Exception as e:
        print("EXCEPTION:")
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(run())