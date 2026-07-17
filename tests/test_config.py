"""Tests for central app configuration helpers."""

from __future__ import annotations

from app import config


def test_virtual_port_name_uses_fallback_without_controller():
    assert config.virtual_port_name(None) == "PixelPilot Controller"
    assert config.VIRTUAL_PORT_NAME == "PixelPilot Controller"


def test_virtual_port_name_includes_controller_name():
    assert config.virtual_port_name("8BitDo 2C") == "PixelPilot 8BitDo 2C"
