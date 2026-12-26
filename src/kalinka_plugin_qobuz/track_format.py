"""The format Qobuz streams a track in, as far as a listing says it."""

from typing import Any, Dict, Optional

MP3, CD, HI_RES_96, HI_RES_192 = 5, 6, 7, 27


def _stated(value: Any) -> bool:
    return type(value) in (int, float) and value > 0


def stream_rate(track: dict) -> Optional[int]:
    """Return the rate of the selected stream, independent of the catalog master."""
    value = track.get("sampling_rate")
    if not isinstance(value, (str, int, float)):
        return None
    try:
        rate = float(value)
    except (ValueError, OverflowError):
        return None
    if 8 <= rate <= 768:
        rate *= 1000
    return round(rate) if 8000 <= rate <= 768000 else None


def listed_format(track: dict, format_id: Optional[int]) -> Dict[str, Any]:
    """What Qobuz says of a track's audio, within the format asked for.

    @param track A track as Qobuz's API gives it.
    @param format_id The Qobuz format streams are asked in, or None where
        none is known.
    @return ``Track``'s format fields by name. A rate and depth are given
        only where Qobuz states the track's own; nothing for an unknown format.
    """
    if format_id == MP3:
        return {"mime_type": "audio/mpeg", "audio_codec": "mp3"}
    if format_id not in (CD, HI_RES_96, HI_RES_192):
        return {}
    stored: Dict[str, Any] = {"mime_type": "audio/flac", "audio_codec": "flac"}
    bits, khz = track.get("maximum_bit_depth"), track.get("maximum_sampling_rate")
    if type(bits) is not int or bits <= 0 or not _stated(khz):
        return stored
    rate = round(khz * 1000)
    above_cd = bits > 16 or rate > 48000
    if above_cd and (format_id == CD or track.get("hires_streamable") is False):
        # Qobuz keeps a 16-bit / 44.1 kHz copy of everything above CD quality.
        bits, rate = 16, 44100
    elif format_id == HI_RES_96:
        # A 176.4 or 192 kHz master is served at half its rate.
        while rate > 96000:
            rate //= 2
    return {**stored, "sample_rate": rate, "bits_per_sample": bits}
