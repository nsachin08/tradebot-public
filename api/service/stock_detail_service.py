from api.helper.helper import convert_stock_data_json, fetch_stock_data


async def get_stock_details(query_param: dict):
    stock_name = query_param.get("stock_name")
    start_date = query_param.get("start_date")
    end_date = query_param.get("end_date")

    stock_data = await fetch_stock_data(stock_name, start_date, end_date)

    return await convert_stock_data_json(stock_data, stock_name)
