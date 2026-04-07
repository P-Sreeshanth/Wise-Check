import asyncio
import sys
sys.path.insert(0, '/home/user/Projec HAN')

from app.pipeline import check_claim

async def test():
    try:
        result = await check_claim("Water is wet")
        print("Success!")
        print(result)
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

asyncio.run(test())
