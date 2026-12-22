"""HTTP routes to import a photo.

See specs/005-blackboard-photo-import/contracts/http.md and
specs/006-mobile-camera-crop/contracts/http.md.
"""

import logging
import sqlite3
from dataclasses import replace
from threading import Lock
from typing import Final

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import ValidationError
from starlette.datastructures import UploadFile

from website.blackboard.auth import current_editor, require_same_site
from website.blackboard.board import Item
from website.blackboard.photo import Crop, PhotoError, PhotoProblem, read_photo
from website.blackboard.previews import Preview, Previews
from website.blackboard.routes import back_to_board, board_store, sign_in_message, uncached
from website.blackboard.tracing import TracingError, TracingProblem, trace
from website.templating import render

MAX_PHOTO_BYTES: Final = 20_000_000
# The form's own text around the file.
_MAX_FORM_BYTES: Final = MAX_PHOTO_BYTES + 64 * 1024

_LOGGER: Final = logging.getLogger(__name__)
_PATH: Final = "/blackboard/import"
_TOO_LARGE: Final = "That photo is too large. Choose one of up to 20 MB and 50 megapixels."
_REFUSALS: Final[dict[PhotoProblem | TracingProblem, tuple[int, str]]] = {
    PhotoProblem.TOO_LARGE: (413, _TOO_LARGE),
    PhotoProblem.UNSUPPORTED: (
        415,
        "That file isn't a photo this page can read. Choose a JPEG, PNG or WebP.",
    ),
    PhotoProblem.DAMAGED: (
        422,
        "That photo is damaged and can't be read. Try taking or saving it again.",
    ),
    TracingProblem.NOTHING_FOUND: (
        422,
        "No writing or drawing was found in that photo. Try a closer or better-lit one.",
    ),
    TracingProblem.TOO_DETAILED: (
        422,
        "There's too much detail in that photo for the board. Crop it to a smaller area and try "
        "again.",
    ),
}
# Messages carried across a redirect. The URL holds only the code, never the text.
_NOTICES: Final[dict[str, str]] = {
    "preview-gone": ("That preview has expired or has already been used. Upload the photo again."),
}
# Tracing uses a lot of memory and every processor, so photos take turns.
_TRACING: Final = Lock()

# The form's file fields: a new photo from a phone's camera, and an existing one.
_PHOTO_FIELDS: Final = ("camera", "photo")

router: Final[APIRouter] = APIRouter(prefix=_PATH, include_in_schema=False)


class _FormError(ValueError):
    """A form that was not filled in properly. Its text is the message for the editor."""


def _previews(request: Request) -> Previews:
    """Get the application's previews.

    Args:
        request: The current request.

    Returns:
        The previews.
    """
    return request.app.state.previews


def _upload_page(request: Request, *, status_code: int = 200, message: str = "") -> Response:
    """Render the page to upload a photo.

    Args:
        request: The current request.
        status_code: HTTP status code.
        message: Why the last photo was refused, if it was.

    Returns:
        The page.
    """
    context: dict[str, object] = {"message": message}
    return uncached(render(request, "blackboard/import.html", context, status_code=status_code))


def _preview_page(
    request: Request, preview: Preview, *, status_code: int = 200, message: str = ""
) -> Response:
    """Render the page to accept or reject an imported drawing.

    Args:
        request: The current request.
        preview: The drawing.
        status_code: HTTP status code.
        message: Why replacing the board failed, if it did.

    Returns:
        The page.
    """
    context: dict[str, object] = {
        "token": preview.token,
        # The template needs ids that differ, which these items do not have until they are stored.
        "items": [replace(item, id=number) for number, item in enumerate(preview.items, 1)],
        "editing": False,
        "message": message,
    }
    return uncached(render(request, "blackboard/preview.html", context, status_code=status_code))


def _preview_gone() -> Response:
    """Send the editor to upload again, because their preview cannot be used.

    Returns:
        The redirect.
    """
    return RedirectResponse(f"{_PATH}?notice=preview-gone", status_code=303)


def _convert(data: bytes, crop: Crop) -> tuple[Item, ...]:
    """Turn an uploaded file into a drawing.

    Args:
        data: The contents of the file.
        crop: The part of the photo to use.

    Returns:
        The items.
    """
    with _TRACING:
        return trace(read_photo(data, crop))


async def _read_upload(request: Request) -> tuple[bytes, Crop]:
    """Receive the uploaded photo, from whichever field was used, and the part of it to use.

    Args:
        request: The current request.

    Returns:
        The contents of the file, and the area to crop it to.

    Raises:
        _FormError: If no file was chosen, or two were, or the area is not valid.
        PhotoError: If the file is too large.
    """
    # Leaving this block deletes the temporary file that holds a large upload.
    async with request.form(
        max_files=len(_PHOTO_FIELDS), max_fields=len(Crop.model_fields)
    ) as form:
        # Browsers also send the fields that were left empty, without a file name.
        photos = [
            value
            for value in map(form.get, _PHOTO_FIELDS)
            if isinstance(value, UploadFile) and value.filename
        ]
        if not photos:
            msg = "Choose a photo to import."
            raise _FormError(msg)
        if len(photos) > 1:
            msg = "Choose one photo, not two."
            raise _FormError(msg)
        try:
            crop = Crop.model_validate(dict(form))
        except ValidationError:
            msg = "That crop area can't be used. Choose the photo again."
            raise _FormError(msg) from None
        photo = photos[0]
        if photo.size is None or photo.size > MAX_PHOTO_BYTES:
            raise PhotoError(PhotoProblem.TOO_LARGE)
        return await photo.read(), crop


@router.get("", response_class=HTMLResponse)
def upload_page(request: Request, notice: str = "") -> Response:
    """Show the page to upload a photo.

    Args:
        request: The current request.
        notice: Code of a message to show.

    Returns:
        The page, or a redirect to the board for anyone who may not change it.
    """
    if current_editor(request) is None:
        return back_to_board()
    return _upload_page(request, message=_NOTICES.get(notice, ""))


@router.post("", response_class=HTMLResponse, dependencies=[Depends(require_same_site)])
async def upload(request: Request) -> Response:
    """Turn a photo into a preview.

    The form is not declared as a parameter, because FastAPI would then receive the whole upload
    before anything could refuse it.

    Args:
        request: The current request.

    Returns:
        A redirect to the preview, or the upload page with the reason for refusing.
    """
    problem = sign_in_message(request)
    editor = current_editor(request)
    if problem or editor is None:
        return _upload_page(request, status_code=401, message=problem or "")
    # The server never lets a body be longer than it declares.
    length = request.headers.get("content-length", "")
    if not length.isdecimal():
        return _upload_page(request, status_code=411, message=_TOO_LARGE)
    if int(length) > _MAX_FORM_BYTES:
        return _upload_page(request, status_code=413, message=_TOO_LARGE)
    try:
        data, crop = await _read_upload(request)
        items = await run_in_threadpool(_convert, data, crop)
    except _FormError as error:
        return _upload_page(request, status_code=422, message=str(error))
    except (PhotoError, TracingError) as error:
        status_code, message = _REFUSALS[error.problem]
        return _upload_page(request, status_code=status_code, message=message)
    preview = _previews(request).add(editor, items)
    return RedirectResponse(f"{_PATH}/{preview.token}", status_code=303)


@router.get("/{token}", response_class=HTMLResponse)
def preview_page(request: Request, token: str) -> Response:
    """Show an imported drawing before it goes on the board.

    Args:
        request: The current request.
        token: The preview's token.

    Returns:
        The page, or a redirect if the preview has gone or the visitor may not change the board.
    """
    editor = current_editor(request)
    if editor is None:
        return back_to_board()
    preview = _previews(request).get(token, editor)
    return _preview_gone() if preview is None else _preview_page(request, preview)


@router.post(
    "/{token}/replace", response_class=HTMLResponse, dependencies=[Depends(require_same_site)]
)
def replace_board(request: Request, token: str) -> Response:
    """Replace everything on the board with a previewed drawing.

    Args:
        request: The current request.
        token: The preview's token.

    Returns:
        A redirect to the board, or the reason that nothing was changed.
    """
    problem = sign_in_message(request)
    editor = current_editor(request)
    if problem or editor is None:
        return _upload_page(request, status_code=401, message=problem or "")
    preview = _previews(request).take(token, editor)
    if preview is None:
        return _preview_gone()
    try:
        board_store(request).replace(preview.items)
    except sqlite3.Error:
        _LOGGER.exception("The board could not be replaced")
        _previews(request).put_back(preview)
        message = "The board couldn't be replaced. Nothing has changed. Please try again."
        return _preview_page(request, preview, status_code=500, message=message)
    return back_to_board("imported")


@router.post(
    "/{token}/cancel", response_class=HTMLResponse, dependencies=[Depends(require_same_site)]
)
def cancel(request: Request, token: str) -> Response:
    """Discard a preview.

    Args:
        request: The current request.
        token: The preview's token.

    Returns:
        A redirect to the board, whether or not the preview still existed.
    """
    problem = sign_in_message(request)
    editor = current_editor(request)
    if problem or editor is None:
        return _upload_page(request, status_code=401, message=problem or "")
    _previews(request).take(token, editor)
    return back_to_board()
