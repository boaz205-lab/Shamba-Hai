from fastapi import FastAPI

app = FastAPI(title="Shamba-Hai")

@app.get("/health")
def health():
    return{"status":"ok"}