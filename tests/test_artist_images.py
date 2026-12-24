"""Artist search rows and full artist pages use the same portrait links."""

import pytest
from kalinka_plugin_sdk.inputmodule import SearchType

from kalinka_plugin_qobuz.qobuz import artist_id

from conftest import fake_module

BASE = "https://static.qobuz.com/images/artists/covers/"
PHOTO = "d3fc6ca1a79deff42212b63a10437341.jpg"
ARTIST = {"id": 7, "name": "Nina Simone", "albums_count": 3}


@pytest.mark.asyncio
async def test_rows_take_the_small_photo_and_pages_the_medium_one():
    pictures = {size: f"{BASE}{size}/{PHOTO}" for size in ("small", "medium", "large")}
    artist = {**ARTIST, "image": pictures}
    search, _ = fake_module({"artists": {"items": [artist], "total": 1}})
    detail, _ = fake_module(artist)

    (match,) = (await search.search(SearchType.artist, "Nina Simone")).items
    page = await detail.get(artist_id("7"))
    image = match.artist.image
    assert image == page.artist.image
    assert image.thumbnail == f"/content/qobuz/artist-small-{PHOTO}"
    assert image.small == f"/content/qobuz/artist-small-{PHOTO}"
    assert image.large == f"/content/qobuz/artist-medium-{PHOTO}"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "sizes,row,page",
    [
        (("small",), "small", "small"),
        (("medium",), "medium", "medium"),
        (("large",), "large", "large"),
        (("small", "large"), "small", "small"),
        (("medium", "large"), "medium", "medium"),
    ],
)
async def test_large_is_used_only_where_there_is_no_other_size(sizes, row, page):
    pictures = {"small": "", "medium": {}, "large": None}
    pictures |= {size: f"{BASE}{size}/{PHOTO}" for size in sizes}
    module, _ = fake_module({**ARTIST, "image": pictures})
    image = (await module.get(artist_id("7"))).artist.image
    assert image.small == f"/content/qobuz/artist-{row}-{PHOTO}"
    assert image.large == f"/content/qobuz/artist-{page}-{PHOTO}"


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
    assert image.small == image.large == other

    module, _ = fake_module({**ARTIST, "image": {"large": unknown}})
    assert (await module.get(artist_id("7"))).artist.image.large == unknown
