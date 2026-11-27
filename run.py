import uvicorn
import logging
from app.config import settings

if __name__ == "__main__":
    print("="*65)
    print("  CLINICAL MULTI-AGENT DISCHARGE WORKFLOW SYSTEM")
    print("  Sequential Pipeline Architecture with Doctor Sign-off Gate")
    print(f"  Starting Uvicorn server on http://{settings.HOST}:{settings.PORT}")
    print("="*65)

    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=False,
        log_level="info"
    )
