import os


def _convert_style_enabled():
    return os.environ.get("PERSONAPALETTE_SEEDVC_CONVERT_STYLE", "0") == "1"


def show_seedvc_eta():
    return _convert_style_enabled()


def show_seedvc_tqdm():
    return True
