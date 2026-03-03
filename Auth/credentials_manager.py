import json

from utils.queueLogger import logger


def load_credentials(key=None):
    """
    Load credentials from a JSON file.

    Args:
        key (str, optional): Specific key to retrieve credentials for.
        If None, all credentials are returned.

    Returns:
        dict: All credentials if key is None.
        dict: Specific credentials if key is provided.

    Raises:
        FileNotFoundError: If the credentials.json file is not found.
        json.JSONDecodeError: If the credentials.json file is not a valid JSON file.
        KeyError: If the specified key is not found in the credentials file.
    """
    try:
        with open("config/credentials.json", "r") as file:
            credentials = json.load(file)

        if not isinstance(credentials, dict) or not credentials:
            raise ValueError(
                "The credentials file is empty "
                + "or not properly formatted as a dictionary."
            )

        if key:
            if key not in credentials:
                raise KeyError(f"The key '{key}' was not in the credentials file.")
            return credentials[key]

        return credentials

    except FileNotFoundError:
        logger.info("Error: The credentials.json file was not found.")
        raise

    except json.JSONDecodeError:
        logger.info("Error: The credentials.json file is not a valid JSON file.")
        raise

    except (KeyError, ValueError) as e:
        logger.info(f"Error: {e}")
        raise


# Example usage
if __name__ == "__main__":
    try:
        all_credentials = load_credentials()
        logger.info("All Credentials:", all_credentials)

        specific_key = "user1"
        specific_credentials = load_credentials(key=specific_key)
        logger.info(f"Credentials for '{specific_key}': ", specific_credentials)

    except Exception as e:
        logger.info("An error occurred while loading credentials:", e)
