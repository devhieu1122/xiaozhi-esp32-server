import os
from config.config_loader import read_config, get_project_dir, load_config


default_config_file = "config.yaml"
config_file_valid = False


def check_config_file():
    global config_file_valid
    if config_file_valid:
        return
    """
    Simplified configuration check, only prompts the user about configuration file usage
    """
    custom_config_file = get_project_dir() + "data/." + default_config_file
    if not os.path.exists(custom_config_file):
        raise FileNotFoundError(
            "Cannot find data/.config.yaml file, please check according to the tutorial whether this config file exists"
        )

    # Check whether configuration is read from API
    config = load_config()
    if config.get("read_config_from_api", False):
        print("Reading configuration from API")
        old_config_origin = read_config(custom_config_file)
        if old_config_origin.get("selected_module") is not None:
            error_msg = "Your configuration file seems to contain both control panel config and local config:\n"
            error_msg += "\nRecommended actions:\n"
            error_msg += "1. Copy config_from_api.yaml from root directory to data folder and rename it to .config.yaml\n"
            error_msg += "2. Configure the API endpoint and secret key according to the tutorial\n"
            raise ValueError(error_msg)

    config_file_valid = True
