"""JSON responses serialized with meteorjson.

meteorjson is the Trail of Bits fork of orjson 3.13. FastAPI's ORJSONResponse
imports the orjson package directly, so the app must not use that class.
"""

from typing import Any

import meteorjson as orjson
from fastapi.responses import JSONResponse


class MeteorJSONResponse(JSONResponse):
    """Same options as FastAPI's ORJSONResponse, backed by meteorjson."""

    def render(self, content: Any) -> bytes:
        return orjson.dumps(
            content, option=orjson.OPT_NON_STR_KEYS | orjson.OPT_SERIALIZE_NUMPY
        )
