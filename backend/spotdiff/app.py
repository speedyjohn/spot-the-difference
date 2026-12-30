from base64 import b64encode
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .picture import BadPicture, load_picture, to_jpeg, to_png
from .puzzle import make_puzzle

FRONTEND = Path(__file__).parents[2] / "frontend" / "dist"
# Vercel rejects bodies over 4.5 MB before they get here.
MAX_BYTES = 4_000_000

app = FastAPI(title="Spot the Difference", docs_url=None, redoc_url=None, openapi_url=None)


class DifferenceOut(BaseModel):
    kind: str
    x: int
    y: int
    width: int
    height: int
    clarity: float
    image: str


class PuzzleOut(BaseModel):
    width: int
    height: int
    original: str
    differences: list[DifferenceOut]


@app.post("/api/puzzle")
def create_puzzle(
    picture: Annotated[UploadFile, File()],
    seed: Annotated[int, Form(ge=0)] = 0,
    mono: Annotated[bool, Form()] = False,
) -> PuzzleOut:
    data = picture.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The photo is larger than 4 MB.")
    try:
        original = to_jpeg(load_picture(data, mono))
    except BadPicture as error:
        raise HTTPException(422, str(error)) from error
    # The patches have to fit the pixels the player sees, so they are made from the compressed photo.
    pixels = load_picture(original)
    return PuzzleOut(
        width=pixels.shape[1],
        height=pixels.shape[0],
        original=_data_url("jpeg", original),
        differences=[
            DifferenceOut(
                kind=difference.kind,
                x=difference.x,
                y=difference.y,
                width=difference.pixels.shape[1],
                height=difference.pixels.shape[0],
                clarity=round(difference.clarity, 4),
                image=_data_url("png", to_png(difference.pixels)),
            )
            for difference in make_puzzle(pixels, seed)
        ],
    )


def _data_url(kind: str, data: bytes) -> str:
    return f"data:image/{kind};base64,{b64encode(data).decode()}"


if FRONTEND.is_dir():
    # Locally the server hosts the frontend itself, on Vercel the CDN does it.
    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str) -> FileResponse:
        file = (FRONTEND / path).resolve()
        is_asset = file.is_relative_to(FRONTEND.resolve()) and file.is_file()
        return FileResponse(file if is_asset else FRONTEND / "index.html")
