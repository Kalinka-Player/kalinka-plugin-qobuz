"""Artist search rows and full artist pages use the same portrait links."""

import pytest
from kalinka_plugin_sdk.inputmodule import SearchType

from kalinka_plugin_qobuz.qobuz import artist_id

from conftest import fake_module

BASE = "https://static.qobuz.com/images/artists/covers/"
PHOTO = "d3fc6ca1a79deff42212b63a10437341.jpg"
ARTIST = {"id": 7, "name": "Nina Simone", "albums_count": 3}


@pytest.mark.asyncio
async def test_search_and_artist_detail_link_each_size_through_kalinka():
    pictures = {size: f"{BASE}{size}/{PHOTO}" for size in ("small", "medium", "large")}
    artist = {**ARTIST, "image": pictures}
    search, _ = fake_module({"artists": {"items": [artist], "total": 1}})
    detail, _ = fake_module(artist)

    (match,) = (await search.search(SearchType.artist, "Nina Simone")).items
    page = await detail.get(artist_id("7"))
    image = match.artist.image
    assert image == page.artist.image
    assert image.thumbnail == f"/content/qobuz/artist-small-{PHOTO}"
    assert image.small == f"/content/qobuz/artist-medium-{PHOTO}"
    assert image.large == f"/content/qobuz/artist-large-{PHOTO}"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "pictures,expected",
    [
        ({"small": f"{BASE}small/{PHOTO}"}, "small"),
        ({"medium": "", "large": f"{BASE}large/{PHOTO}"}, "large"),
        ({"medium": {}, "small": f"{BASE}small/{PHOTO}"}, "small"),
    ],
)
async def test_row_uses_an_available_size_when_medium_is_missing(pictures, expected):
    module, _ = fake_module({**ARTIST, "image": pictures})
    item = await module.get(artist_id("7"))
    assert item.artist.image.small == f"/content/qobuz/artist-{expected}-{PHOTO}"


@pytest.mark.asyncio
async def test_unusable_art_does_not_drop_an_artist_or_break_the_search():
    artists = [ARTIST, {**ARTIST, "image": None}, {**ARTIST, "image": "bad"}]
    module, _ = fake_module({"artists": {"items": artists, "total": len(artists)}})
    results = await module.search(SearchType.artist, "Nina Simone")
    assert [item.artist.image for item in results.items] == [None] * len(artists)


@pytest.mark.asyncio
async def test_unknown_portrait_urls_are_left_alone():
    other = f"https://example.org/images/artists/covers/medium/{PHOTO}"
    unknown = f"{BASE}large/other.jpg"
    module, _ = fake_module({**ARTIST, "image": {"medium": other, "large": unknown}})
    image = (await module.get(artist_id("7"))).artist.image
    assert image.thumbnail is None
    assert image.small == other
    assert image.large == unknown
