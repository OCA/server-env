# Based on Florent Xicluna original code. Copyright Wingo SA
# Adapted by Nicolas Bessi. Copyright Camptocamp SA
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl.html)

import configparser
import logging
import os

from odoo.tools.config import config as system_base_config

_logger = logging.getLogger(__name__)

try:
    from odoo.addons import server_environment_files

    _dir = os.path.dirname(server_environment_files.__file__)
except ImportError:
    _logger.info(
        "not using server_environment_files for configuration, no directory found"
    )
    _dir = None

ENV_VAR_NAMES = ("SERVER_ENV_CONFIG", "SERVER_ENV_CONFIG_SECRET")
# section of the Odoo configuration file for the options of this module: from
# Odoo 20.0, unknown keys in [options] are reported with a warning
RCFILE_SECTION = "server_environment"

# Same dict as RawConfigParser._boolean_states
_boolean_states = {
    "1": True,
    "yes": True,
    "true": True,
    "on": True,
    "0": False,
    "no": False,
    "false": False,
    "off": False,
}


def _read_running_env_from_rcfile():
    rcfile = system_base_config.get("config")
    if not rcfile:
        return None
    parser = configparser.RawConfigParser()
    parser.read(rcfile)
    return parser.get(RCFILE_SECTION, "running_env", fallback=None)


def _load_running_env():
    running_env = _read_running_env_from_rcfile()
    if running_env:
        system_base_config["running_env"] = running_env
    elif not system_base_config.get("running_env"):
        env_running_env = os.environ.get("RUNNING_ENV", os.environ.get("ODOO_STAGE"))
        if env_running_env:
            system_base_config["running_env"] = env_running_env
        else:
            _logger.info(
                "`running_env` or `RUNNING_ENV`, `ODOO_STAGE` not found. "
                "Using default = `test`."
            )
            _logger.info(
                "We strongly recommend against using the rc file but instead use an "
                "explicit config file or env variable."
            )
            # safe default
            system_base_config["running_env"] = "test"


_load_running_env()


ck_path = None
if _dir:
    ck_path = os.path.join(_dir, system_base_config["running_env"])

    if not os.path.exists(ck_path):
        raise FileNotFoundError(
            f"Provided server environment does not exist, please add a folder {ck_path}"
        )


def setboolean(obj, attr, _bool=None):
    """Replace the attribute with a boolean."""
    if _bool is None:
        _bool = dict(_boolean_states)
    res = _bool[getattr(obj, attr).lower()]
    setattr(obj, attr, res)
    return res


def _listconf(env_path):
    """List configuration files in a folder."""
    files = [
        os.path.join(env_path, name)
        for name in sorted(os.listdir(env_path))
        if name.endswith(".conf")
    ]
    return files


def _load_config_from_server_env_files(config_p):
    default = os.path.join(_dir, "default")
    running_env = os.path.join(_dir, system_base_config["running_env"])
    if os.path.isdir(default):
        conf_files = _listconf(default) + _listconf(running_env)
    else:
        conf_files = _listconf(running_env)

    try:
        config_p.read(conf_files)
    except Exception as e:
        e.add_note(f'Cannot read config files "{conf_files}"')
        raise


def _load_config_from_rcfile(config_p):
    config_p.read(system_base_config["config"])
    config_p.remove_section("options")
    config_p.remove_section(RCFILE_SECTION)


def _load_config_from_env(config_p):
    for varname in ENV_VAR_NAMES:
        env_config = os.getenv(varname)
        if env_config:
            try:
                config_p.read_string(env_config)
            except configparser.Error as err:
                err.add_note(f"{varname} content could not be parsed")
                raise


def _load_config():
    """Load the configuration and return a ConfigParser instance."""
    config_p = configparser.ConfigParser()
    # options are case-sensitive
    config_p.optionxform = str

    if _dir:
        _load_config_from_server_env_files(config_p)
    _load_config_from_rcfile(config_p)
    _load_config_from_env(config_p)
    return config_p


serv_config = _load_config()
