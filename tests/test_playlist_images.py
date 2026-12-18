"""Playlist covers and the banners and portraits served through Kalinka."""

import httpx
import pytest

import kalinka_plugin_qobuz.qobuz as qz
from kalinka_plugin_qobuz.auth import QobuzAuth, TokenHolder
from kalinka_plugin_sdk.inputmodule import SourceUnavailableError

from conftest import assert_no_secrets, uat

BANNER = "6297595_0837491bcfafee492601093f83d60d01_rectangle.jpg"
PORTRAIT = "d3fc6ca1a79deff42212b63a10437341.jpg"
PORTRAIT_BASE = "https://static.qobuz.com/images/artists/covers/"


def _image(**pictures):
    module = qz.QobuzInputModule.__new__(qz.QobuzInputModule)
    playlist = {
        "id": 1,
        "name": "Jazz Classics",
        "owner": {"name": "Qobuz", "id": 2},
        "description": "",
        "tracks_count": 3,
        **pictures,
    }
    return module._qobuz_playlist_to_playlist(playlist).image


def test_an_editorial_playlist_shows_its_banner_and_says_its_shape():
    image = _image(
        images150=["cover-150"],
        images300=["cover-300"],
        image_rectangle=["banner"],
        image_rectangle_mini=["banner-mini"],
    )
    assert image.large == "banner"
    assert image.aspect_ratio == qz.PLAYLIST_BANNER_RATIO
    # A row leads with a square, never the banner's mini copy.
    assert image.thumbnail == image.small == "cover-150"


def test_a_banner_qobuz_keeps_from_browsers_is_linked_through_the_server():
    image = _image(image_rectangle=[qz.PLAYLIST_BANNER_BASE + BANNER])
    assert image.large == f"/content/qobuz/banner-{BANNER}"
    assert image.aspect_ratio == qz.PLAYLIST_BANNER_RATIO


def test_a_playlist_without_a_banner_is_square():
    image = _image(images150=["cover-150"], images300=["cover-300"])
    assert image.large == "cover-300"
    assert image.aspect_ratio == 1.0
    assert image.thumbnail == "cover-150"


def test_a_playlist_without_pictures_states_no_shape():
    image = _image()
    assert image.large is None
    assert image.aspect_ratio is None


def _module(answer):
    requests = []

    def handle(request):
        requests.append(request)
        return answer(request)

    holder = TokenHolder()
    holder.install(uat())
    client = qz.QobuzClient(
        auth=QobuzAuth(holder), transport=httpx.MockTransport(handle)
    )
    module = qz.QobuzInputModule.__new__(qz.QobuzInputModule)
    module.qobuz_client = client
    return module, requests


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "asset_id, url",
    [
        (f"banner-{BANNER}", qz.PLAYLIST_BANNER_BASE + BANNER),
        (f"artist-small-{PORTRAIT}", f"{PORTRAIT_BASE}small/{PORTRAIT}"),
        (f"artist-medium-{PORTRAIT}", f"{PORTRAIT_BASE}medium/{PORTRAIT}"),
        (f"artist-large-{PORTRAIT}", f"{PORTRAIT_BASE}large/{PORTRAIT}"),
    ],
)
async def test_images_are_served_from_qobuz_without_the_account(asset_id, url):
    module, requests = _module(lambda r: httpx.Response(200, content=b"jpeg"))

    info = await module.get_content_info(asset_id)

    assert info.mime_type == "image/jpeg"
    assert info.size == 4
    assert info.reader().read() == b"jpeg"
    (request,) = requests
    assert str(request.url) == url
    assert "X-User-Auth-Token" not in request.headers
    assert "Authorization" not in request.headers
    assert_no_secrets(*request.headers.values())
    await module.qobuz_client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "asset_id",
    [
        BANNER,
        "banner-../../covers/x.jpg",
        "banner-1_abc_rectangle.jpg",
        "dash-1",
        f"artist-original-{PORTRAIT}",
        f"artist-small-../{PORTRAIT}",
        f"artist-medium-{PORTRAIT}?extra=1",
        f"artist-large-{BANNER}",
        f"artist-large-{PORTRAIT_BASE}large/{PORTRAIT}",
    ],
)
async def test_unrecognised_image_assets_are_rejected_without_a_fetch(asset_id):
    module, requests = _module(lambda r: httpx.Response(200, content=b"jpeg"))

    assert await module.get_content_info(asset_id) is None
    assert requests == []


@pytest.mark.asyncio
async def test_a_banner_qobuz_no_longer_holds_is_absent():
    module, _ = _module(lambda r: httpx.Response(403))

    assert await module.get_content_info(f"banner-{BANNER}") is None


@pytest.mark.asyncio
async def test_an_unreachable_store_is_a_passing_failure():
    def refuse(request):
        raise httpx.ConnectError("refused")

    for answer in (refuse, lambda r: httpx.Response(503)):
        module, _ = _module(answer)
        with pytest.raises(SourceUnavailableError):
            await module.get_content_info(f"banner-{BANNER}")
