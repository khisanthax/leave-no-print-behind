"""Leave No Print Behind, Klipper extra entry point."""

RELEASE = "0.1.0-rc.1"


def load_config(config):
    from .gate import Gate
    return Gate(config)
