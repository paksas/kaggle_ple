"""Tools the model can call. Each one runs against the task container.

Add a tool by appending its schema to TOOLS and a handler to HANDLERS.
A handler returns either a string or a list of Anthropic content blocks
(text and image blocks), which become the tool_result content.
"""

import base64
import io

from PIL import Image

from eval import taskbridge

RESULT_CHARS = 20_000  # longer text results lose their middle
IMAGE_MAX_EDGE = 1568  # long edge of an image sent to the model, in pixels
IMAGE_MAX_BYTES = 3_500_000  # above this, re-encode as JPEG
Image.MAX_IMAGE_PIXELS = 400_000_000  # engineering sheets can be large

TOOLS = [
    {
        "name": "bash",
        "description": "Run a bash command in the task container and return its exit code and output.",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string"},
                "timeout_sec": {
                    "type": "integer",
                    "description": "Time limit in seconds (default 120, max 600).",
                },
            },
            "required": ["command"],
        },
    },
    {
        "name": "read_file",
        "description": "Read a text file from the task container.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Create or overwrite a text file in the task container; parent folders are created.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
            "required": ["path", "content"],
        },
    },
    {
        "name": "view_image",
        "description": (
            "Look at an image file (PNG, JPG, ...). Optionally crop to a region given in "
            "the original image's pixels to zoom in. The reply states the original size "
            "and the scale it is shown at."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "x0": {"type": "integer"},
                "y0": {"type": "integer"},
                "x1": {"type": "integer"},
                "y1": {"type": "integer"},
            },
            "required": ["path"],
        },
    },
]


def clip(text: str) -> str:
    if len(text) <= RESULT_CHARS:
        return text
    half = RESULT_CHARS // 2
    return f"{text[:half]}\n[... {len(text) - RESULT_CHARS} characters cut ...]\n{text[-half:]}"


async def bash(session, args):
    limit = session.limits.get("exec_timeout_sec") or 600
    timeout = max(1, min(int(args.get("timeout_sec") or 120), int(limit)))
    result = await session.exec(args["command"], timeout_sec=timeout)
    note = " (timed out)" if result.get("timed_out") else ""
    return clip(f"exit code {result['exit_code']}{note}\n{result['output']}")


async def read_file(session, args):
    data = await session.read_file(args["path"])
    if data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff":
        return "error: this is an image; use view_image"
    return clip(data.decode("utf-8", "replace"))


async def write_file(session, args):
    size = await session.write_file(args["path"], args["content"])
    return f"wrote {size} bytes to {args['path']}"


async def view_image(session, args):
    img = Image.open(io.BytesIO(await session.read_file(args["path"])))
    img.load()
    width, height = img.size
    box = None
    if any(k in args for k in ("x0", "y0", "x1", "y1")):
        x0 = max(0, int(args.get("x0", 0)))
        y0 = max(0, int(args.get("y0", 0)))
        x1 = min(width, int(args.get("x1", width)))
        y1 = min(height, int(args.get("y1", height)))
        if x1 <= x0 or y1 <= y0:
            return f"error: empty crop; the image is {width}x{height}"
        box = (x0, y0, x1, y1)
        img = img.crop(box)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    scale = min(1.0, IMAGE_MAX_EDGE / max(img.size))
    if scale < 1.0:
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    media = "image/png"
    if buf.tell() > IMAGE_MAX_BYTES:
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=90)
        media = "image/jpeg"

    where = f"region {box}" if box else "whole image"
    note = f"{args['path']}: original {width}x{height} px; showing {where} at scale {scale:.3f}"
    return [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": media,
                "data": base64.b64encode(buf.getvalue()).decode(),
            },
        },
        {"type": "text", "text": note},
    ]


HANDLERS = {
    "bash": bash,
    "read_file": read_file,
    "write_file": write_file,
    "view_image": view_image,
}


async def run(session, name, args):
    """Runs one tool call; any failure comes back as an error string for the model."""
    handler = HANDLERS.get(name)
    if handler is None:
        return f"error: there is no tool named {name}"
    try:
        return await handler(session, args)
    except (taskbridge.TaskError, KeyError, ValueError, OSError) as exc:
        return f"error: {type(exc).__name__}: {exc}"
