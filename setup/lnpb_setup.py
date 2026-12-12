"""Serve only the one-time framing sheet using Moonraker's own authorization."""

from pathlib import Path

from ..common import RequestType, TransportType


def load_component(config):
    page = Path(__file__).resolve().with_name("plate.html").read_text(encoding="utf-8")

    async def setup(request):
        return page

    config.get_server().register_endpoint(
        "/server/lnpb/setup", RequestType.GET, setup, transports=TransportType.HTTP,
        wrap_result=False, content_type="text/html; charset=utf-8"
    )
    return setup
