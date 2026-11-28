"""
Adaptador ASGI para ejecutar la aplicación FastAPI dentro de AWS SAM CLI / Docker
mediante Mangum (PackageType: Image).
"""

import os
from mangum import Mangum

_target_app = os.getenv("SAM_TARGET_APP", "main").strip().lower()
if _target_app == "fastapi_auth":
    from fastapi_auth import app
else:
    from main import app

handler = Mangum(app, lifespan="auto")
