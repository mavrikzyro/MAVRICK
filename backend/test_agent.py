import asyncio
import httpx

from app.agent import decide_research

async def main():
    async with httpx.AsyncClient(timeout=120) as client:

        questions = [
            "What are the latest developments in artificial intelligence this week?",
            "Explain how DNS works.",
        ]

        for question in questions:
            decision = await decide_research(
                client,
                "qwen3:1.7b",
                question,
            )

            print("\nQuestion:", question)
            print("Decision:", decision)

asyncio.run(main())
