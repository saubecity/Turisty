from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from log import log_err, log_ok, log_info
import parser

from database import connection
from database import dataset
from api import attractions

def main_cli():
    parser.run()
    main_backend()

def main_backend():
    connection.init_schema()
    dataset.sync()

@asynccontextmanager
async def lifespan(app: FastAPI):
    main_backend()
    yield

app = FastAPI(title="Turisty", version="1.0", lifespan=lifespan)
app.include_router(attractions.router, prefix="/api")

webapp_dir = Path(__file__).resolve().parent / "app"
app.mount("/", StaticFiles(directory=webapp_dir, html=True), name="root")

if __name__ == "__main__": main_cli()
