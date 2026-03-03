from fastapi import HTTPException

import api.service.strategies_service as strategies_service
import api.validator.validator as validator


async def get_strategy_backtest_status(strategy_name: str, query_param: dict):
    # Get the correct request model based on strategy_name
    RequestModel = validator.get_strategy_request_validator(strategy_name)

    try:
        validated_request = RequestModel(**query_param)  # Validate dynamically
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Invalid request data: {str(e)}")

    # print(validated_request)
    # Business logic (mock response)
    return await strategies_service.get_strategy_backtest_status(
        strategy_name, validated_request.dict()
    )
