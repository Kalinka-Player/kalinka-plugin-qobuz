"""A listed track says the format Qobuz will be asked for it in."""

import pytest
from kalinka_plugin_sdk.datamodel import Track

from kalinka_plugin_qobuz.config_model import QobuzAudioFormat, QobuzConfig
from kalinka_plugin_qobuz.qobuz import QobuzInputModule, metadata_from_track
from kalinka_plugin_qobuz.track_format import (
    CD,
    HI_RES_96,
    HI_RES_192,
    MP3,
    listed_format,
)

FLAC = {"mime_type": "audio/flac", "audio_codec": "flac"}


def _flac(rate, bits):
    return {**FLAC, "sample_rate": rate, "bits_per_sample": bits}


def _stated(bits, khz, **more):
    return {"maximum_bit_depth": bits, "maximum_sampling_rate": khz, **more}


@pytest.mark.parametrize(
    "track, format_id, stored",
    [
        (_stated(24, 192), HI_RES_192, _flac(192000, 24)),
        (_stated(24, 176.4), HI_RES_192, _flac(176400, 24)),
        (_stated(24, 192), HI_RES_96, _flac(96000, 24)),
        (_stated(24, 176.4), HI_RES_96, _flac(88200, 24)),
        (_stated(24, 96), HI_RES_96, _flac(96000, 24)),
        (_stated(24, 44.1), HI_RES_96, _flac(44100, 24)),
        (_stated(24, 96), CD, _flac(44100, 16)),
        (_stated(16, 44.1), HI_RES_192, _flac(44100, 16)),
        # A CD-quality track is one file, whatever the format asked for.
        (_stated(16, 48), CD, _flac(48000, 16)),
        (_stated(24, 96, hires_streamable=False), HI_RES_192, _flac(44100, 16)),
        (_stated(24, 96, hires_streamable=True), HI_RES_192, _flac(96000, 24)),
        (_stated(24, 96), MP3, {"mime_type": "audio/mpeg", "audio_codec": "mp3"}),
        ({}, MP3, {"mime_type": "audio/mpeg", "audio_codec": "mp3"}),
    ],
)
def test_a_track_is_listed_as_it_streams_in_the_format_asked_for(
    track, format_id, stored
):
    assert listed_format(track, format_id) == stored


@pytest.mark.parametrize(
    "track",
    [
        {},
        _stated(None, None),
        _stated(24, None),
        _stated(None, 96),
        _stated(0, 0),
        _stated("24", "96"),
        _stated(True, 96),
    ],
)
def test_a_track_qobuz_states_no_resolution_for_is_flac_and_no_more(track):
    assert listed_format(track, HI_RES_192) == FLAC


@pytest.mark.parametrize("format_id", [None, 0, 99])
def test_an_unknown_format_says_nothing(format_id):
    assert listed_format(_stated(24, 96), format_id) == {}


def _api_track(**stated) -> dict:
    return {
        "id": 999,
        "title": "More Than This",
        "duration": 260,
        "performer": {"id": 7, "name": "Roxy Music"},
        "album": {
            "id": "alb1",
            "title": "Avalon",
            "artist": {"id": 7, "name": "Roxy Music"},
            "image": {"small": "https://img.qobuz.test/s.jpg"},
            "label": {"id": 3, "name": "Label"},
            "genre": {"id": 4, "name": "Rock"},
        },
        **stated,
    }


needs_track_format = pytest.mark.skipif(
    "audio_codec" not in Track.model_fields, reason="Track has no format before SDK 3.28"
)


@needs_track_format
@pytest.mark.parametrize(
    "chosen, stored",
    [
        (QobuzAudioFormat.HIRES_192, ("audio/flac", "flac", 192000, 24)),
        (QobuzAudioFormat.HIRES_96, ("audio/flac", "flac", 96000, 24)),
        (QobuzAudioFormat.CD, ("audio/flac", "flac", 44100, 16)),
        (QobuzAudioFormat.MP3, ("audio/mpeg", "mp3", None, None)),
    ],
)
def test_the_chosen_format_reaches_browse_and_playback_metadata(chosen, stored):
    module = QobuzInputModule(QobuzConfig(format=chosen), object())
    track = _api_track(**_stated(24, 192))

    listed = module._tracks_to_browse_categories([track])[0].track
    queued = module._track_to_track_info(track).metadata

    for metadata in (listed, queued):
        assert (
            metadata.mime_type,
            metadata.audio_codec,
            metadata.sample_rate,
            metadata.bits_per_sample,
        ) == stored


@needs_track_format
def test_a_track_played_from_the_qobuz_app_says_the_format_it_was_asked_in():
    track = _api_track(**_stated(24, 192))

    cast = metadata_from_track(track, format_id=HI_RES_96)

    assert (cast.sample_rate, cast.bits_per_sample) == (96000, 24)


def test_a_track_built_without_a_format_is_built_all_the_same():
    plain = metadata_from_track(_api_track(**_stated(24, 192)))

    assert plain.title == "More Than This"
    assert plain.model_dump().get("audio_codec") is None
