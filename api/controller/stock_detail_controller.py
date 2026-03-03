from fastapi import HTTPException

import api.service.stock_detail_service as stock_detail_service
from api.validator.stock_detail_validator import StockDetailRequest


async def get_stock_details(query_param: dict):
    try:
        validated_request = StockDetailRequest(**query_param)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Invalid request data: {str(e)}")

    print(validated_request)
    # Business logic (mock response)
    return await stock_detail_service.get_stock_details(validated_request.dict())
