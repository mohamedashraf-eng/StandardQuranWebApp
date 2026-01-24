from fastapi import HTTPException # Add this import
import os
import json
import hashlib
from functools import wraps
from redis import asyncio as aioredis

# Use the environment variable set in docker-compose, fallback to localhost for local dev
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Initialize the async redis client
redis_client = aioredis.from_url(REDIS_URL, encoding="utf-8", decode_responses=True)

def cache_response(expire: int = 3600):
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            key_content = f"{func.__name__}:{args}:{kwargs}"
            cache_key = hashlib.md5(key_content.encode()).hexdigest()
            
            try:
                cached_val = await redis_client.get(cache_key)
                if cached_val:
                    return json.loads(cached_val)
            except Exception:
                pass # Redis error? Just ignore and fetch fresh data

            try:
                # IMPORTANT: If func raises HTTPException, it will bubble up 
                # correctly and NOT be caught by 'except Exception' below.
                result = await func(*args, **kwargs)
                
                # Only cache if successful
                data = result.model_dump() if hasattr(result, "model_dump") else result
                await redis_client.setex(cache_key, expire, json.dumps(data))
                return result

            except HTTPException:
                raise  # Let FastAPI handle 404s/400s
            except Exception as e:
                # Only log real system crashes
                print(f"System Error: {e}")
                raise e
        return wrapper
    return decorator