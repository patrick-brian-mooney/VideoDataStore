#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""""Provides a test harness for the VideoDataStore project.

This module is part of VideoDataStore, a video database/processing utility.
VideoDataStore is copyright 2022 by Patrick Mooney. It is free software
released under the GNU GPL, either version 3 or (at your option) any later
version. See the file LICENSE.md for details.
"""


import functools

from pathlib import Path

import re
import signal
import sys


from vds.metadata_handling import MetadataStore

import utils
from utils import pref


def preclean_incoming(import_path: Path=Path("""/media/patrick/b42ae87d-c564-4aaf-957d-23f0072ac43d/.oubliette""")) -> None:        # FIXME
    """Cleans up files in the IMPORT_PATH directory, repeatedly (case-insensitively)
    removing strings occurring in the STRIPS file, whitespace, and the characters in
    STRIPPABLE_SEPARATORS from the name of each file. Then it ensures that the
    cleaned name of the file is unique before renaming it.

    This function does not actually move the files from IMPORT PATH into any
    directory tracked by any particular metadata store: it leaves them in place
    after renaming.
    """
    @functools.lru_cache(maxsize=None)
    def lower(what: str) -> str:
        "Convenience function wrapping str.lower() with unlimited lru_cache."
        return what.lower()

    assert isinstance(import_path, Path)
    assert import_path.exists()
    assert import_path.is_dir()
    strips_list = [l.strip() for l in (import_path / """strips.txt""").read_text(encoding='utf-8').split('\n') if (l.strip() and l.strip() and not l.strip().startswith('#'))]

    incoming_files = [fi for fi in import_path.glob('*') if fi.is_file()]
    for count, f in enumerate(sorted(incoming_files)):      # Go through, file by file, finding a cleaned, unique name for each
        suffix = f.suffix
        t_name = f.name[:len(f.name)-len(suffix)].strip().strip(pref('strippable_separators')).strip()
        t_name = re.sub(r'\-[\d]*$', '', t_name).strip().strip(pref('strippable_separators')).strip()       # Eliminate endings of -1, -2, etc.

        if (t_name + suffix) != f.name:
            new_name = utils.clean_name(f.with_name(t_name + suffix), strips_list)
            f.rename(f.with_name(new_name))


def update_stored_data(f: MetadataStore) -> None:
    """Removes stored metadata for files no longer stored, and reads metadata as
    necessary for any new files that have appeared.
    """
    f.prune_missing_files()
    f.populate_all_data(Path("/media/patrick/b42ae87d-c564-4aaf-957d-23f0072ac43d/.oubliette/movies"))                              # FIXME
    print()


def test() -> None:
    # preclean_incoming(); sys.exit(0)
    # any debugging unit tests go here; modify as necessary during debugging
    d = MetadataStore(Path("/media/patrick/b42ae87d-c564-4aaf-957d-23f0072ac43d/.oubliette") / utils.metadata_name)
    print("MetadataStore opened!")
    #d.export_metadata()

    def processUSR1(signum, frame) -> None:
        """Handle the USR1 signal by saving the data store."""
        print("Updating metadata. Please wait ...")
        d.write_data()
        if d.writer:
            d.writer.join()
        print("Finished updating metadata!")
        sys.exit()
    signal.signal(signal.SIGUSR1, processUSR1)

    #update_stored_data(d)
    #d.schedule_hi_bitrate_downsizing()
    #d.schedule_large_downsizing()
    # d.schedule_deprecated_recontainerizing()
    # d.import_metadata(import_location=Path('/media/patrick/b42ae87d-c564-4aaf-957d-23f0072ac43d1/.oubliette/changed.json'))      # FIXME
    d.schedule_audio_recompression()
    # d.schedule_spurious_stream_elimination()
    d.process_videos()

    strips_list = [l.strip() for l in Path("/media/patrick/b42ae87d-c564-4aaf-957d-23f0072ac43d/.oubliette/strips.txt").read_text(encoding='utf-8').split('\n') if (l.strip() and l.strip() and not l.strip().startswith('#'))]
    for count, f in enumerate(d):      # Go through, file by file, finding a cleaned, unique name for each
        f = Path(f)
        suffix = f.suffix
        t_name = f.name[:len(f.name)-len(suffix)].strip().strip(pref('strippable_separators')).strip()
        t_name = re.sub(r'\-[\d]*$', '', t_name).strip().strip(pref('strippable_separators')).strip()       # Eliminate endings of -1, -2, etc.

        if (t_name + suffix) != f.name:
            new_name = utils.clean_name(f.with_name(t_name + suffix), strips_list)
            d.rename_file(f, f.with_name(str(new_name.name)), suppress_write=True)
    d.write_data()

    if d.writer:
        try:
            d.writer.join()
        except (AttributeError,):   # If another thread makes d.writer into None, just move along: writing is finished.
            pass
    sys.exit(0)


def new_file_test() -> None:
    d = MetadataStore(file_location=Path('/home/patrick/Photos/') / utils.metadata_name)
    d.write_data()
    d.populate_all_data(Path('/home/patrick/Photos/'), recurse=True, include_audio_files=True, suppress_write=True)
    d.write_data()
    d.export_metadata()


if __name__ == "__main__":
    new_file_test()

