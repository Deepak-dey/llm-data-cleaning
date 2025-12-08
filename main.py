from fastapi import FastAPI
import routes


app = FastAPI()


app.include_router(routes.router)

@app.get("/")
def read_root():
    return{"status":"ok","message":"LLM Data Cleaning Service is running"}
