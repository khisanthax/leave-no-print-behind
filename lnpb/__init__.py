"""Leave No Print Behind, Klipper extra entry point."""

RELEASE = "0.1.0-sampling.dev"


def load_config(config):
    from .gate import Gate
    return Gate(config)
