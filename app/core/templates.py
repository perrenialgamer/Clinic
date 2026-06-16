"""Shared Jinja2 templates environment with sensible globals/filters."""

from __future__ import annotations

import os

from fastapi.templating import Jinja2Templates

from app.core.config import settings

_TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web", "templates")

templates = Jinja2Templates(directory=_TEMPLATE_DIR)
templates.env.globals["clinic_name"] = settings.clinic_name
templates.env.globals["app_version"] = "1.0.0"


def money(value) -> str:
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError):
        return "0.00"


templates.env.filters["money"] = money
