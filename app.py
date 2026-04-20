"""
Main entry point - combines backend API + UI
"""

from fastapi.responses import FileResponse
from backend.api_simple import app
import os

# Add root endpoint that serves the voice interface
@app.get("/", tags=["UI"], include_in_schema=False)
async def serve_voice_interface():
    """Serve the main voice interface"""
    return FileResponse("voice_interface.html", media_type="text/html")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
