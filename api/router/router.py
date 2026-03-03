from fastapi import APIRouter, Request

import api.controller.controller as controller
from api.middleware.exception import BadRequestException

router = APIRouter(prefix="/tradebot/v1", tags=["process-data"])
router_without_prefix = APIRouter(tags=["process-data"])


@router_without_prefix.get("/")
async def get_status():
    """
    Health API
    """
    return {"status": "Ok"}


@router_without_prefix.get("/health")
async def get_status_health():
    """
    Health API
    """
    return {"status": "Ok"}


# @router.get("/strategies/{strategy_name}")
# async def fetch_strategy_all_stock(strategy_name: str, request_data: dict):
#     if not request_data:
#         raise BadRequestException(detail="Request body cannot be empty.")
#     return await controller.get_strategy_backtest_status(strategy_name, request_data)


@router.get("/strategies/{strategy_name}")
async def fetch_strategy_all_stock(strategy_name: str, request: Request):
    query_params = dict(request.query_params)
    if not query_params:
        raise BadRequestException(detail="Query parameters cannot be empty.")
    return await controller.get_strategy_backtest_status(strategy_name, query_params)


@router.get("/status/{strategy_name}")
async def fetch_strategy_status_stock(strategy_name: str, request: Request):
    query_params = dict(request.query_params)
    if not query_params:
        raise BadRequestException(detail="Query parameters cannot be empty.")
    return await controller.get_strategy_status_stock(strategy_name, query_params)


@router.get("/bulkstatus/{strategy_name}")
async def fetch_strategy_status_all_stock(strategy_name: str, request: Request):
    query_params = dict(request.query_params)
    if not query_params:
        raise BadRequestException(detail="Query parameters cannot be empty.")
    return await controller.get_strategy_status_all_stock(strategy_name, query_params)


@router.get("/stockdetails")
async def fetch_stock_details(request: Request):
    query_params = dict(request.query_params)
    print("Query params: ", query_params)
    if not query_params:
        raise BadRequestException(detail="Query parameters cannot be empty.")
    return await controller.get_stock_details(query_params)
