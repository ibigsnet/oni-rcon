import os as _os
# Tests never query a real review service.
_os.environ.setdefault("ONI_FORGE_HOLDS_URL", "")
_os.environ.setdefault("ONI_FORGE_REPORT_URL", "")
