class ToolError(Exception):
    """code: forbidden | not_found | invalid_request | needs_clarification"""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)
        