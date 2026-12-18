from app.errors import ToolError


def parse_args(args: dict, required=(), optional=()) -> dict:
    """Validate tool arguments. All current tool arguments are strings."""
    unknown = set(args) - set(required) - set(optional)
    if unknown:
        raise ToolError("invalid_request", f"Unknown argument(s): {', '.join(sorted(unknown))}.")

    out = {}
    for key in (*required, *optional):
        value = args.get(key)
        if value is not None and not isinstance(value, str):
            raise ToolError("invalid_request", f"'{key}' must be a string.")
        value = value.strip() if value is not None else None
        if not value:
            if key in required:
                raise ToolError("invalid_request", f"'{key}' is required.")
            value = None
        out[key] = value
    return out