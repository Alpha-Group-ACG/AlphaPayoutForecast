from fastapi.security.api_key import APIKeyHeader
from fastapi import Security, HTTPException, status
from decouple import config

api_key = APIKeyHeader(name="x-api-key")

async def Authenticate(api_key:str = Security(api_key)):
    if api_key == config("API_KEY"):
        return api_key
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate API KEY"
        )