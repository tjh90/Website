"""Blackboard HTTP routes (specs/004-public-blackboard/contracts/http.md)."""

import logging
import time
from typing import Annotated, Final

import httpx2
from authlib.common.errors import AuthlibBaseError
from authlib.integrations.starlette_client import StarletteOAuth2App
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from joserfc.errors import JoseError
from pydantic import BaseModel

from website.blackboard.auth import (
    EditorStatus,
    approved_email,
    current_editor,
    editor_status,
    require_same_site,
)
from website.blackboard.board import BoardError, Colour, new_stroke
from website.blackboard.store import BoardStore
from website.blackboard.view import BoardView, RenderedBoard
from website.templating import render

_LOGGER: Final = logging.getLogger(__name__)

_PATH: Final = "/blackboard"
# Messages carried across a redirect. The URL holds only the code, never the text.
_NOTICES: Final[dict[str, str]] = {
    "not-approved": "That Google account isn't approved to edit this board.",
    "sign-in-failed": "Sign-in didn't finish. Please try again.",
    "imported": "Your photo is on the board.",
}

router: Final[APIRouter] = APIRouter(include_in_schema=False)


class AddStrokeForm(BaseModel):
    """A new stroke as submitted by the drawing module.

    Attributes:
        points: The path, as ``x,y`` pairs separated by spaces.
        colour: Palette name; blank means white.
    """

    points: str = ""
    colour: str = ""


def board_store(request: Request) -> BoardStore:
    """Get the application's board.

    Args:
        request: The current request.

    Returns:
        The store.
    """
    return request.app.state.board


def _render_board(request: Request, editor: str | None) -> RenderedBoard:
    """Get the current board as markup.

    Args:
        request: The current request.
        editor: The address of the editor making the request, if any.

    Returns:
        The board; only editors can erase items on it.
    """
    view: BoardView = request.app.state.board_view
    return view.render(editing=editor is not None)


def uncached(response: Response) -> Response:
    """Stop a response that depends on the session or the board from being reused.

    Args:
        response: The response.

    Returns:
        The same response.
    """
    response.headers["Cache-Control"] = "no-store"
    return response


def _board_response(request: Request, *, status_code: int = 200, message: str = "") -> Response:
    """Send the current board and a message to a page that is already open.

    Args:
        request: The current request.
        status_code: HTTP status code.
        message: Text for the status line; blank leaves the line as it is.

    Returns:
        Out-of-band fragments for htmx.
    """
    context: dict[str, object] = {
        "board": _render_board(request, current_editor(request)),
        "message": message,
    }
    return uncached(render(request, "blackboard/_fragments.html", context, status_code=status_code))


def sign_in_message(request: Request) -> str | None:
    """Explain why a request may not change the board.

    Args:
        request: The current request.

    Returns:
        The explanation, or ``None`` if the request comes from an editor.
    """
    match editor_status(request):
        case EditorStatus.APPROVED:
            return None
        case EditorStatus.EXPIRED:
            return "Your sign-in has expired. Reload the page to sign in again."
        case EditorStatus.NOT_SIGNED_IN:
            return "Sign in to change the board."


@router.api_route(_PATH, methods=["GET", "HEAD"], name="blackboard", response_class=HTMLResponse)
def blackboard(request: Request, notice: str = "") -> Response:
    """Render the Blackboard.

    Args:
        request: The current request.
        notice: Code of a message to show.

    Returns:
        The page.
    """
    editor = current_editor(request)
    context: dict[str, object] = {
        "board": _render_board(request, editor),
        "editor": editor,
        "sign_in_enabled": request.app.state.settings.sign_in_enabled,
        "message": _NOTICES.get(notice, ""),
        "colours": list(Colour),
    }
    return uncached(render(request, "blackboard.html", context))


@router.get(f"{_PATH}/board", response_class=HTMLResponse)
def board_update(request: Request, version: str = "") -> Response:
    """Send the board to an open page if it has changed.

    Args:
        request: The current request.
        version: The version the page shows.

    Returns:
        The new board, or an empty 204 response if the page is up to date.
    """
    if version == str(board_store(request).version()):
        return uncached(Response(status_code=204))
    return _board_response(request)


@router.post(
    f"{_PATH}/strokes", response_class=PlainTextResponse, dependencies=[Depends(require_same_site)]
)
def add_stroke(request: Request, form: Annotated[AddStrokeForm, Form()]) -> PlainTextResponse:
    """Add a stroke to the board, for the drawing module.

    Args:
        request: The current request.
        form: The submitted values.

    Returns:
        The new item's id, or the reason it was refused.
    """
    if problem := sign_in_message(request):
        return PlainTextResponse(problem, status_code=401)
    try:
        item = board_store(request).add(new_stroke(points=form.points, colour=form.colour))
    except BoardError as error:
        return PlainTextResponse(error.message, status_code=422)
    return PlainTextResponse(str(item.id), status_code=201)


@router.post(
    f"{_PATH}/items/{{item_id}}/erase",
    response_class=HTMLResponse,
    dependencies=[Depends(require_same_site)],
)
def erase_item(request: Request, item_id: int) -> Response:
    """Erase one item.

    Args:
        request: The current request.
        item_id: The item's id.

    Returns:
        The updated board, or a refusal.
    """
    if problem := sign_in_message(request):
        return _board_response(request, status_code=401, message=problem)
    if not board_store(request).remove(item_id):
        message = "That drawing has already been erased."
        return _board_response(request, status_code=404, message=message)
    return _board_response(request, message="Erased.")


@router.post(
    f"{_PATH}/erase-all", response_class=HTMLResponse, dependencies=[Depends(require_same_site)]
)
def erase_all(request: Request) -> Response:
    """Erase everything on the board.

    Args:
        request: The current request.

    Returns:
        The empty board, or a refusal.
    """
    if problem := sign_in_message(request):
        return _board_response(request, status_code=401, message=problem)
    board_store(request).clear()
    return _board_response(request, message="Erased everything.")


def back_to_board(notice: str | None = None) -> RedirectResponse:
    """Return to the board from another page.

    Args:
        notice: Code of a message to show.

    Returns:
        The redirect.
    """
    return RedirectResponse(f"{_PATH}?notice={notice}" if notice else _PATH, status_code=303)


def _google(request: Request) -> StarletteOAuth2App:
    """Get the Google client.

    Args:
        request: The current request.

    Returns:
        The client.

    Raises:
        HTTPException: With status 404, if sign-in is not configured.
    """
    client: StarletteOAuth2App | None = request.app.state.google
    if client is None:
        raise HTTPException(status_code=404)
    return client


def _sign_in_failed(request: Request, error: Exception) -> RedirectResponse:
    """Abandon a sign-in.

    Args:
        request: The current request.
        error: What went wrong. Only its type is logged, as its text may hold personal details.

    Returns:
        The redirect back to the board.
    """
    _LOGGER.warning("Google sign-in did not finish: %s", type(error).__name__)
    request.session.clear()
    return back_to_board("sign-in-failed")


@router.get(f"{_PATH}/sign-in")
async def sign_in(
    request: Request, google: Annotated[StarletteOAuth2App, Depends(_google)]
) -> Response:
    """Send the visitor to Google to sign in.

    Args:
        request: The current request.
        google: The Google client.

    Returns:
        The redirect to Google, or back to the board if Google cannot be reached.
    """
    callback = str(request.url_for("blackboard_sign_in_callback"))
    try:
        return uncached(await google.authorize_redirect(request, callback))
    except (AuthlibBaseError, httpx2.HTTPError, ValueError) as error:
        return _sign_in_failed(request, error)


@router.get(f"{_PATH}/sign-in/callback", name="blackboard_sign_in_callback")
async def sign_in_callback(
    request: Request, google: Annotated[StarletteOAuth2App, Depends(_google)]
) -> RedirectResponse:
    """Finish signing in when Google sends the visitor back.

    Args:
        request: The current request.
        google: The Google client.

    Returns:
        The redirect to the board. Only an approved person is signed in.
    """
    try:
        token = await google.authorize_access_token(request)
    except (AuthlibBaseError, JoseError, httpx2.HTTPError, ValueError) as error:
        return _sign_in_failed(request, error)
    email = approved_email(
        token.get("userinfo") or {}, request.app.state.settings.blackboard_editors
    )
    request.session.clear()
    if email is None:
        return back_to_board("not-approved")
    request.session.update(email=email, signed_in_at=int(time.time()))
    return back_to_board()


@router.post(f"{_PATH}/sign-out", dependencies=[Depends(require_same_site), Depends(_google)])
def sign_out(request: Request) -> RedirectResponse:
    """Sign out.

    Args:
        request: The current request.

    Returns:
        The redirect to the board.
    """
    request.session.clear()
    return back_to_board()
