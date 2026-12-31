import asyncio
import os

from dotenv import load_dotenv
from groq import AsyncGroq


async def main() -> None:
    load_dotenv()
    client = AsyncGroq(api_key=os.environ["GROQ_API_KEY"])
    try:
        models = await client.models.list()
        for model in models.data:
            print(model.id)
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
