
from fastapi import FastAPI
import os, shutil, uuid
from fastapi import UploadFile, File, Form
import orchestrator

from agents.weather.routes import router as weather_router

app = FastAPI(title="Shamba-Hai")


@app.get("/health")
def health():
    return{"status":"ok"}



@app.post("/ask")
async def ask(question: str = Form(...), photo: UploadFile | None = File(None)):
    path = None
    if photo:
        os.makedirs("uploads", exist_ok=True)
        path = f"uploads/{uuid.uuid4().hex}.jpg"
        with open(path, "wb") as f:
            shutil.copyfileobj(photo.file, f)
    farm = {"crop": "tomato", "location": "Rongo"}  # temporary, replace with the saved profile
    return await orchestrator.run(question, farm, path)

    return {"status": "ok"}


app.include_router(weather_router)


