"""Standalone ASGI entrypoint for clients/deployments that split REST from Reflex."""

from specora.api.routes import api as app
