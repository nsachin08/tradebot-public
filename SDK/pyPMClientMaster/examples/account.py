import logging

from Auth.credentials_manager import load_credentials
from Auth.login import open_browser
from SDK.pyPMClientMaster.pmClient.pmClient import PMClient
from utils.queueLogger import logger

pm = PMClient(
    api_key=load_credentials("api_key"), api_secret=load_credentials("api_secret")
)

url = pm.login("state_value1")

request_token = open_browser(url)

tokens = pm.generate_session(request_token)

# token-payload
# tokens = {
#     'merchant_id': "",
#     'channel_id': "",
#     'api_key': "",
#     'access_token': "",
#     'public_access_token': "",
#     'read_access_token': ""
# }

logger.info(f"tokens : {tokens}")
pm.set_access_token(tokens["access_token"])
pm.set_public_access_token(tokens["public_access_token"])
pm.set_read_access_token(tokens["read_access_token"])

try:
    user_detail = pm.get_user_details()
    logger.info(f"user_detail : {user_detail}")
except Exception as e:
    logging.error("Error : {}".format(e))
