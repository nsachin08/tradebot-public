from fastapi import HTTPException

import api.service.bulk_status_service as bulk_status_service
import api.validator.validator as validator


async def get_strategy_status_all_stock(strategy_name: str, query_param: dict):
    # Get the correct request model based on strategy_name
    RequestModel = validator.get_bulk_strategy_request_validator(strategy_name)

    try:
        validated_request = RequestModel(**query_param)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Invalid request data: {str(e)}")

    # Business logic (mock response)
    return await bulk_status_service.get_strategy_status_all_stock(
        strategy_name, validated_request.dict()
    )
