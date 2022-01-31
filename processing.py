#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""""Provides processing utilities for the VideoDataStore project.
"""


import functools
from pathlib import Path


import utils
from utils import pref      # used often enough to benefit from a shorter synonym.


def schedule_deprecated_recontainerizing(which_store: 'MetadataStore') -> None:
    """Take any Flash videos with the .flv extension and transfer their data to an
    .mp4 container. Also do the same for containers in other deprecated formats, as
    defined in the deprecated_containers'  prefs key.

    On the first pass, we just try copying the internal codec data, though of course
    if that doesn't work a second pass with re-encoding will be scheduled.
    """
    @functools.lru_cache(maxsize=None)
    def decide_if_deprecated(extension: str) -> bool:
        """Utility function: decide, based on extension, if this file needs to be
        recontainerized.
        """
        extension = extension.strip().lstrip('.').strip().lower()
        if len(extension) > 7:
            return True
        return extension.lower().strip() in [c.lower().strip() for c in pref('deprecated_containers')]

    total = 0
    for p in which_store:
        p = Path(p)
        if decide_if_deprecated(p.suffix):
            which_store._ensure_next_processing(p)
            which_store.validate_codec_specs(p)
            which_store.set_argument_parameter(p, '-acodec', 'copy', only_if_absent=True)
            which_store.set_argument_parameter(p, '-vcodec', 'copy', only_if_absent=True)
            total += 1
    if total:
        print("Scheduled %d videos in deprecated formats for recontainerization!" % total)


def schedule_large_downsizing(which_store: 'MetadataStore') -> None:
    """Convenience function: Go through videos with cached metadata and schedule those
    that are large for downsampling on the next processing run.
    """
    l1 = which_store.select_videos_from_movie_metadata(lambda p, rec: (int(rec['frame height']) > pref('max_video_height')),
                                                       'frame height', int, True)
    l2 = which_store.select_videos_from_movie_metadata(lambda p, rec: (int(rec['frame width']) > pref('max_video_width')),
                                                       'frame width', int, True)
    large_videos = sorted([i for i in list(set(l1 + l2)) if i.exists()])
    for i, f in enumerate(large_videos):
        which_store.schedule_video_resize(f, suppress_write=True)
        if ((i + 1) % 100 == 0) or ((i + 1) >= len(large_videos) - 3):
            if i > 0:
                which_store.write_data()
            print("Scheduled %d of %d videos for downsampling!" % (i + 1, len(large_videos)))
    which_store.write_data()


def schedule_hi_bitrate_downsizing(which_store: 'MetadataStore') -> None:
    """Convenience function: Go through videos with cached metadata and schedule those
    that use a high bitrate for downsampling on the next processing run.
    """
    def find_hi_bitrate(p: Path, rec: dict) -> bool:
        """Evaluates whether a given video, based on its metadata, is exceeding its target
        bitrate by a large enough amount to be worth re-encoding for space savings.

        Sanity checks: if we don't know the height or width, or can't make integers of
        them, we shouldn't touch  the video. This is obviously not nearly enough error-
        checking, and yet it's all we're currently doing.
        """
        if ('frame height' not in rec) or ('frame width' not in rec) or ('bitrate' not in rec):
            return False
        try:
            _ = int(rec['frame height'])
            _ = int(rec['frame width'])
            _ = int(rec['bitrate'])
        except (ValueError,):
            return False
        if (utils.kush_gauge(rec['frame width'], rec['frame height']) * pref('max_kush_gauge_leeway')) <= int(rec['bitrate']):
            return True
        return False

    hi_bitrate_videos = which_store.select_videos_from_movie_metadata(find_hi_bitrate, exclude_recompressed_files=True)
    for i, f in enumerate(hi_bitrate_videos):
        which_store.schedule_video_resize(f, suppress_write=True)  # 'resize' works as well as if it were 'recompress' here.
        if ((i + 1) % 100 == 0) or ((i + 1) >= len(hi_bitrate_videos) - 3):
            if i > 0:
                which_store.write_data()
            print("Scheduled %d of %d videos for recompression!" % (i + 1, len(hi_bitrate_videos)))
    which_store.write_data()


def schedule_spurious_stream_elimination(which_store: 'MetadataStore') -> None:
    """Most of the time, what we want is for a video file to have a single audio stream
    and a single video stream. This goes through metadata for all known video files
    and asks the user what to do about files that have more streams than that.

    #FIXME: Needs to be able to interact with the user from a GUI! (Currently
    """
    def find_polyploid_videos(p: Path, rec: dict) -> bool:
        try:
            if len(rec['all_streams']) > 2:
                return True
            if len(rec['video_streams']) > 1:
                return True
            if len(rec['audio_streams']) > 1:
                return True
            if len(rec['all_streams']) > (len(rec['video_streams']) + len(rec['audio_streams'])):
                return True
        except (KeyError,):
            return False  # Don't schedule for recompression if we can't interpret the data
        return False  # If none of the criteria above are met, the video file is not polyploid.

    polyploid_videos = which_store.select_videos_from_movie_metadata(find_polyploid_videos, exclude_recompressed_files=False)
    polyploid_videos = [v for v in polyploid_videos if '-map' not in which_store[v]['next_processing']]
    for i, f in enumerate(sorted(polyploid_videos)):
        which_store._ensure_next_processing(f)
        if '-map' not in which_store[f]['next_processing']:  # If we've already scheduled stream mapping, leave it alone.
            print("\nSpurious streams: %s (%d of %d)" % (f, i, len(polyploid_videos)))
            for s in which_store[f]['movie_metadata']['all_streams']:
                print(s)
            if input("Keep just first two? ").strip().lower().startswith('y'):
                keepers = "0, 1"
            else:
                keepers = input("Enter comma-separated list of zero-indexed streams to keep: ")
            for stream in [k.strip() for k in keepers.split(',')]:
                which_store[f]['next_processing'].extend(['-map', '0:' + stream])   # Not .set_argument_parameter(), which would only allow one mapping
        if ((i % 50) == 0) or (len(polyploid_videos) == i + 1):
            which_store.write_data()


def schedule_audio_recompression(which_store: 'MetadataStore') -> None:
    """Finds "wasteful" audio and schedules the audio for recompression.

    FIXME: constants for what constitutes "wasteful" are hard-coded!

    FIXME: BROKEN: this sometimes results in re-encoded audio being silent!
    """
    print("WARNING! This scheduler is broken: it damages audio streams!")
    def find_wasteful_audio(p: Path, rec: dict) -> bool:
        if ('audio stream count' in rec) and (isinstance(rec['audio stream count'], int)) and (
                rec['audio stream count'] > 1):
            print("WARNING: %s has multiple audio streams, not touching audio ..." % p)
            return False
        try:
            if int(rec['audio sample rate']) > 48000:
                return True
        except (KeyError, IndexError, ValueError, TypeError):
            pass
        try:
            if rec['audio channels'] > 2:
                return True
        except (KeyError, TypeError, ValueError):
            pass
        try:
            if (rec['audio bitrate'] / rec[
                'audio channels']) > 96:  # Chances are, we've already caught this with the tests above, but check anyway.
                return True
        except(KeyError, TypeError, ValueError):
            pass
        return False

    wasteful_audio_videos = which_store.select_videos_from_movie_metadata(find_wasteful_audio, exclude_recompressed_files=False)
    for i, f in enumerate(wasteful_audio_videos):
        which_store._ensure_next_processing(f)
        if int(which_store[f]['movie_metadata']['audio channels']) > 2:
            # do "nightmode" downsampling, see https://superuser.com/questions/852400/properly-downmix-5-1-to-stereo-using-ffmpeg
            which_store[f]['next_processing'].extend(
                ['-acodec', 'dca', '-af', "pan=stereo|FL=FC+0.30*FL+0.30*BL|FR=FC+0.30*FR+0.30*BR"])
        if int(which_store[f]['movie_metadata']['audio sample rate']) > 48000:
            which_store[f]['next_processing'].extend(['-ar', '48000'])
        if (which_store[f]['movie_metadata']['audio bitrate'] / which_store[f]['movie_metadata']['audio channels']) > 96:
            which_store[f]['next_processing'].extend(['-ab', str(round(96 * which_store[f]['movie_metadata']['audio channels']))])
    which_store.write_data()
