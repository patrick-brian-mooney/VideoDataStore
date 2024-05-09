#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""""Provides basic GUI functionality for the VideoDataStore project.

This module is part of VideoDataStore, a video database/processing utility.
VideoDataStore is copyright 2022 by Patrick Mooney. It is free software
released under the GNU GPL, either version 3 or (at your option) any later
version. See the file LICENSE.md for details.
"""

try:
    import pyximport; pyximport.install()           # FIXME! decide whether we actually want to do this
except ImportError:
    pass

import argparse
import bisect
import datetime
import io
import os
from pathlib import Path
import pprint
import re
import shlex
import shutil
import subprocess
import sys
import time

from typing import Callable, Generator, Iterable, List, Optional, Tuple, Union

import tkinter as tk
from tkinter import ttk
import tkinter.filedialog as filedialog
import tkinter.simpledialog as simpledialog
from tkinter.dialog import Dialog

import vds.gui_utils as gu
import vds.metadata_handling as mh

import vds.utils as utils
from vds.utils import pref              # Used frequently enough that the short alias is worthwhile

import vds.plugins as plugins


# Next, definitions of tKinter-based classes used to construct the main window.
class FlexibleTreeview(ttk.Treeview):
    """A Treeview with a set of methods to help implement flexible column behavior.
    """
    def __init__(self, master = None, *pargs, **kwargs):
        ttk.Treeview.__init__(self, master=master, selectmode='extended', *pargs, **kwargs)
        self.default_sort = None
        self.filtered = list()
        self.make_popups()

    def get_children(self, item=None) -> Tuple[str]:
        """Gatekeeper function, checking that we are in fact dealing with a Treeview
        having the expected zero-depth tree-hidden structure, or at least that the
        caller is not trying to do something incompatible with that assumption, before
        delegating to the superclass.
        """
        assert item is None
        return ttk.Treeview.get_children(self, item)

    def _children(self, item = None) -> List:      # FIXME: list of what?
        """Returns all children of the Treeview, including those currently filtered out.
        Mimics the syntax of get_children, but makes sure the user isn't trying to get
        the children of an individual item.
        """
        assert item is None
        return list(ttk.Treeview.get_children(self, item)) + self.filtered      # FIXME: annotate types

    def filter(self, filter_proc: Optional[Callable] = None) -> None:
        """Filter this Treeview using FILTER_PROC, a function which takes the ID of a
        row in the Treeview and returns False if the line should appear in the
        Treeview's visible list (i.e., if if should not be filtered out), or True if
        the Node should not appear (i.e, if it should be filtered out). Lines that are
        filtered out are detached from the tree and saved in the FlexibleTreeView's
        .filtered list.

        This function filters the top-level list by applying FILTER_PROC to ALL items
        in the database, including those that have previously been filtered out:
        calling .filter() on an already-filtered list applies a new filter to the whole
        list, not a secondary filter to a list that has already been filtered. There is
        no need to call .filter(None) manually before re-filtering, because this
        function already looks at all elements of the list, even if they're
        disconnected.

        If FILTER_PROC is None (the default), all lines are restored to the top level
        of the list, i.e. the list is now entirely unfiltered.
        """
        for i in self.filtered:
            try:
                self.reattach(i, '', -1)
            except Exception as errrrrrr:
                print(f"Warning! Could not reattach {i}! The system said: {errrrrrr}")
        self.filtered = list()

        if not filter_proc:
            self.re_sort_list()
            return

        # If we're actually filtering things out, start by clearing the list.
        for i in self.get_children():
            if filter_proc(i):
                self.detach(i)
                self.filtered.append(i)

        self.re_sort_list()

    def empty_list(self) -> None:
        """Empty the list by deleting all the children.
        """
        self.delete(*self.get_children())

    def re_sort_list(self, new_sort: Optional[Tuple[str, bool]] = None) -> None:
        """Method that re-sorts the TreeView. If NEW_SORT is None, the previous default
        sort is used again; if there has never been a previous default sort, a sensible
        one is chosen and becomes the default sort for the future. If NEW_SORT *is*
        specified, that sorting method is used, and it also becomes the default sort for
        future sorts.

        If specified, NEW_SORT should be a 2-tuple: (column name, True or False),
        where the second parameter is a bool that is passed to the REVERSE parameter
        of the underlying list's .sort() method.
        """
        if len(self['columns']) < 1:                # No columns? There's no data loaded, & no point sorting.
            return
        if new_sort:                                # If a new sort is specified, use it (and make it the default)
            assert isinstance(new_sort, tuple)
            assert len(new_sort) == 2
            assert isinstance(new_sort[0], str)
            assert isinstance(new_sort[1], bool)
            self.sort_by_column(col=new_sort[0], reverse=new_sort[1])
        elif self.default_sort:                     # Otherwise, use the default sort, if there is one.
            self.sort_by_column(col=self.default_sort[0], reverse=self.default_sort[1])
        else:                                       # Otherwise, figure out a sensible default: first displayed column.
            try:
                new_sort = self['displaycolumns'][0]
            except (IndexError,):                   # Nothing displayed? Yeesh. Use first column found.
                new_sort = self['columns'][0]
            self.sort_by_column(col=new_sort, reverse=False)

    def sort_by_column(self, col: str, reverse: bool = False) -> None:
        """Sort the Treeview in COL order. If REVERSE is True, sort it in reversed COL
        order. Based partly on https://stackoverflow.com/a/1967793/5562328.
        """
        try:
            assert col in self['displaycolumns']
        except AssertionError:
            if len(self['displaycolumns']) > 0:
                col = self['displaycolumns'][0]
            else:
                col = self['columns'][0]
        self.default_sort = (col, reverse)              # Make this the new default sort for the list.

        l = [(self.set(k, col), k) for k in self.get_children()]
        if not l:           # If we're dealing with an empty database, don't bother trying to sort, which will throw errors anyway.
            return
        l.sort(key=lambda t: utils.default_sort(t[0]), reverse=reverse)

        for index, (_, k) in enumerate(l):                                                  # rearrange items in sorted positions
            self.move(k, '', index)

        self.heading(col, command=lambda *args: self.sort_by_column(col, not reverse))      # next time, reverse sort

    def move_left(self) -> None:
        """Move the selected column to the left. Since this callback function doesn't get
        passed the column number, it relies on that number being stuffed into the
        Treeview widget as an attribute.
        """
        col_name = self.column(self._last_selected_column)['id']
        try:
            col_num = self['displaycolumns'].index(col_name)
            new_columns = list(self['displaycolumns'])
        except (ValueError,):
            new_columns = list(self['columns'])
            col_num = new_columns.index(col_name)
        if not col_num:     # If we can't find it, or it's column zero, do nothing
            return
        new_columns[col_num], new_columns[col_num-1] = new_columns[col_num-1], new_columns[col_num]
        self.config(displaycolumns=new_columns)
        utils.prefs.change_column_position_weight(col_name, -1)

    def move_right(self) -> None:
        """Move the selected column to the right. Since this callback function doesn't get
        passed the column number, it relies on that number being stuffed into the
        Treeview widget as an attribute.
        """
        col_name = self.column(self._last_selected_column)['id']
        try:
            col_num = self['displaycolumns'].index(col_name)
            new_columns = list(self['displaycolumns'])
        except (ValueError,):
            new_columns = list(self['columns'])
            col_num = new_columns.index(col_name)
        if col_num + 1 == len(new_columns):
            return              # If we got None, or were at the end of the list, do nothing.
        new_columns[col_num], new_columns[col_num+1] = new_columns[col_num+1], new_columns[col_num]
        self.config(displaycolumns=new_columns)
        utils.prefs.change_column_position_weight(col_name, 1)

    def hide_column(self, col_name: str) -> None:
        """Hide the column named COL_NAME. Also adjust column widths accordingly.
        """
        # First, get current widths of columns, and calculate total.
        widths = {c: self.column(c, 'width') for c in self['displaycolumns']}
        old_width = sum(widths.values())

        # change which columns are displayed.
        self['displaycolumns'] = [c for c in self['displaycolumns'] if c != col_name]

        # now enlarge each column, using new auto-width of widget to calculate enlargement ratio.
        new_width = sum([self.column(c, "width") for c in self['displaycolumns']])
        for c in self['displaycolumns']:
            self.column(c, width=round(widths[c] * (old_width/new_width)), stretch=True)
        utils.prefs.change_column_visibility(col_name, False)

    def show_column(self, col_name: str) -> None:
        """Show the column named COL_NAME, and adjust widths as appropriate.
        """
        # First, get current widths of columns, and calculate total.
        widths = {c: self.column(c, "width") for c in self['displaycolumns']}
        old_width = sum(widths.values())
        widths[col_name] = round(old_width / len(widths))

        self.column(col_name, width=widths[col_name])

        # change which columns are displayed
        self['displaycolumns'] = list(self['displaycolumns']) + [col_name]

        # now shrink each column, calculating shrink ratio.
        new_width = self.winfo_width()
        for c in self['displaycolumns']:
            self.column(c, width=round(widths[c] / (new_width/old_width)), stretch=True)
        utils.prefs.change_column_visibility(col_name, True)

    def toggle_column_visibility(self, col_name: str) -> None:
        """Show or hide the chosen column.

        The value in the StringVar associated with the column will already have been
        updated to indicate the current state of the menu item by the time this callback
        is executed.
        """
        if (self.column_header_popup.column_status[col_name].get() == '0'):
            self.hide_column(col_name)
        else:
            self.show_column(col_name)

    def rebuild_column_heading_popup_menu(self) -> None:
        """Build the varying part of the menu from the column labels in the Treeview."""
        if self.column_header_popup.index("end") >= 3:      # If we have existing column entries, remove them.
            self.column_header_popup.delete(3, "end")

        self.column_header_popup.column_status = {}
        for col in self['columns']:
            colvar = tk.StringVar()
            self.column_header_popup.column_status[col] = colvar
            self.column_header_popup.add_checkbutton(label=col, variable=colvar, onvalue=True, offvalue=False,
                                                     command=lambda _col=col: self.toggle_column_visibility(_col))
            self.column_header_popup.column_status[col].set(int(col in self['displaycolumns']))

    def make_popups(self) -> None:
        """Make a popup Menu associated with the column header of the Treeview, and save
        a reference to it in the Treeview's .column_header_popup attribute.

        If other popups are needed, this method should be overriden, and the overriding
        method should call this method to ensure that the column header popup is
        properly built and bound to the right-button event.
        """
        self.column_header_popup = tk.Menu(self, tearoff=False)
        self.column_header_popup.add_command(label="Move column left", command=self.move_left)
        self.column_header_popup.add_command(label="Move column right", command=self.move_right)
        self.column_header_popup.add_separator()
        self.rebuild_column_heading_popup_menu()
        self.column_header_popup.bind("<FocusOut>", lambda *args: self.column_header_popup.unpost())
        gu.right_click_bind(self, self.popup)

    def popup(self, event) -> None:
        """Handle popping up the column header menu if the click was in the column header.
        Otherwise, do nothing. Note that un-popping the menu is a separate task handled
        when the menu loses focus. #FIXME: we really need to test this on a non-Linux
        system. (All of the popup menu code needs to be tested on another OS, really.)
        """
        region = self.identify("region", event.x, event.y)
        if region == "heading":
            self._last_selected_column = self.identify_column(event.x)
            self.rebuild_column_heading_popup_menu()
            self.column_header_popup.post(event.x_root, event.y_root)
            self.column_header_popup.focus_set()


class FileInfoWindow(tk.Toplevel, gu.BasicWindowMessagingMixIn):
    """Window allowing for the display and editing of the info for a single file.
    """
    def __init__(self, which_file: Path,
                 which_database: mh.MetadataStore,
                 parent_window: Union[tk.Toplevel, tk.Tk], *pargs, **kwargs):
        assert isinstance(which_file, Path)
        tk.Toplevel.__init__(self, *pargs, **kwargs)
        self.which_file = which_file
        self.which_database = which_database
        self.parent_window = parent_window
        self.initial_tags = set(which_database.get_tags(which_file))
        self.initial_processing = which_database[which_file]['next_processing'] if 'next_processing' in which_database[which_file] else [][:]
        self.protocol("WM_DELETE_WINDOW", self.handle_cancel)
        self.make_widgets()

    def update_displayed_info(self) -> None:
        file_info = self.which_database[self.which_file]

        self.full_path_label._setval(self.which_file.resolve().parent)
        self.originally_cached_label._setval(utils.time_str_from_timestamp(file_info['file_metadata']['cache_time']))
        self.cached_info_updated_label._setval(utils.time_str_from_timestamp(file_info['original_mdate']))
        self.last_modification_label._setval(utils.time_str_from_timestamp(file_info['file_metadata']['st_mtime']))
        self.file_size_label._setval(f"{file_info['file_metadata']['st_size']} bytes")
        self.media_playtime_label._setval(file_info['movie_metadata']['length'])

        self.media_bitrate_label._setval(file_info['movie_metadata']['bitrate'])
        self.total_num_streams._setval(len(file_info['movie_metadata']['all_streams']))
        self.num_audio_streams._setval(file_info['movie_metadata']['audio stream count'])
        self.audio_sample_rate_label._setval(file_info['movie_metadata']['audio sample rate'])
        self.audio_channels_label._setval(file_info['movie_metadata']['audio channels'])
        self.num_video_streams_label._setval(file_info['movie_metadata']['video stream count'])
        self.vid_dimensions_label._setval(f"{file_info['movie_metadata']['frame width']} x {file_info['movie_metadata']['frame height']}")

        self.recompressed_label._setval(file_info['recompressed'] if 'recompressed' in file_info else False)
        inc_tagged_str = str(file_info['incrementally_tagged'] if 'incrementally_tagged' in file_info else False)
        if ('incremental_temp_skip' in file_info) and (file_info['incremental_temp_skip']):
            inc_tagged_str += " (skipped during this tagging pass)"
        self.incremental_tag_label._setval(inc_tagged_str)

        self.tags_pane.set_tags(self.which_database.get_tags(self.which_file))
        self.params_pane.set_params(self.which_database[self.which_file]['next_processing'])

        self.title(f"Details: {self.which_file.name}")

    def make_widgets(self) -> None:
        content = ttk.Frame(self, padding=5)

        ttk.Label(content, text="Full path: ").grid(row=0, column=0, sticky=tk.E)
        self.full_path_label = gu.WrappedLabel(content)
        self.full_path_label.grid(row=0, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Originally cached: ").grid(row=1, column=0, sticky=tk.E)
        self.originally_cached_label = gu.WrappedLabel(content)
        self.originally_cached_label.grid(row=1, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Cached info updated: ").grid(row=2, column=0, sticky=tk.E)
        self.cached_info_updated_label = gu.WrappedLabel(content)
        self.cached_info_updated_label.grid(row=2, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Last file modification: ").grid(row=3, column=0, sticky=tk.E)
        self.last_modification_label = gu.WrappedLabel(content)
        self.last_modification_label.grid(row=3, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="File size: ").grid(row=4, column=0, sticky=tk.E)
        self.file_size_label = gu.WrappedLabel(content)
        self.file_size_label.grid(row=4, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Media playtime: ").grid(row=10, column=0, sticky=tk.E)
        self.media_playtime_label = gu.WrappedLabel(content)
        self.media_playtime_label.grid(row=10, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Media bitrate: ").grid(row=11, column=0, sticky=tk.E)
        self.media_bitrate_label = gu.WrappedLabel(content)
        self.media_bitrate_label.grid(row=11, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Total number of streams: ").grid(row=12, column=0, sticky=tk.E)
        self.total_num_streams = gu.WrappedLabel(content)
        self.total_num_streams.grid(row=12, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Number of audio streams: ").grid(row=13, column=0, sticky=tk.E)
        self.num_audio_streams = gu.WrappedLabel(content)
        self.num_audio_streams.grid(row=13, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Audio sample rate: ").grid(row=14, column=0, sticky=tk.E)
        self.audio_sample_rate_label = gu.WrappedLabel(content)
        self.audio_sample_rate_label.grid(row=14, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Audio channels: ").grid(row=15, column=0, sticky=tk.E)
        self.audio_channels_label = gu.WrappedLabel(content)
        self.audio_channels_label.grid(row=15, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Number of video streams: ").grid(row=16, column=0, sticky=tk.E)
        self.num_video_streams_label = gu.WrappedLabel(content)
        self.num_video_streams_label.grid(row=16, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Video dimensions: ").grid(row=17, column=0, sticky=tk.E)
        self.vid_dimensions_label = gu.WrappedLabel(content)
        self.vid_dimensions_label.grid(row=17, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Recompressed: ").grid(row=20, column=0, sticky=tk.E)
        self.recompressed_label = gu.WrappedLabel(content)
        self.recompressed_label.grid(row=20, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Incrementally tagged: ").grid(row=21, column=0, sticky=tk.E)
        self.incremental_tag_label = gu.WrappedLabel(content)
        self.incremental_tag_label.grid(row=21, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Tags: ").grid(row=30, column=0, sticky=(tk.E + tk.N))
        self.tags_pane = gu.FileTaggerPane(content, suppress_label=True)
        self.tags_pane.grid(row=30, column=1, columnspan=3, sticky=(tk.E + tk.W))

        self.which_database._ensure_next_processing(self.which_file)
        ttk.Label(content, text="Parameters:").grid(row=40, column=0, sticky=(tk.E + tk.N))
        self.params_pane = gu.ProcessingParameterPane(content, suppress_label=True)
        self.params_pane.grid(row=40, column=1, columnspan=3, sticky=(tk.E + tk.W))

        buttons_pane = ttk.Frame(content)
        ttk.Button(buttons_pane, text="OK", command=self.handle_OK).pack(side=tk.RIGHT, expand=tk.NO)
        ttk.Button(buttons_pane, text="Cancel", command=self.handle_cancel).pack(side=tk.RIGHT, expand=tk.NO)
        buttons_pane.grid(row=100, column=2, columnspan=2, sticky=tk.E)

        content.columnconfigure(0, weight=1)
        content.grid(row=0, column=0, sticky=(tk.W + tk.N + tk.E + tk.S))
        self.columnconfigure(1, weight=1)

        self.update_displayed_info()

    def close_window(self) -> None:
        """Handles the window-destroying moment. Does not extract and update data. Does not
        ask the user if they want to cancel changes. Just destroys the window and
        updates the parent window's window list.
        """
        del self.parent_window.subwindows[self.which_file]
        self.destroy()

    @gu.trap_and_report_errors
    def handle_OK(self) -> None:
        """Handle the OK button in the dialog box.
        """
        # make sure both are extractable before assigning the value of either to the relevant database entry.
        tags = self.tags_pane.extract_tags()
        params = self.params_pane.extract_params()

        self.which_database.set_tags(self.which_file, tags)
        self.which_database[self.which_file]['next_processing'] = params
        self.close_window()

    def _needs_confirm_to_close(self) -> bool:
        """Check to see whether we need to bother the user asking if changes should be
        abandoned. If there have been no meaningful changes, return False; if there have
        been any meaningful changes, return True.
        """
        return (self.initial_tags != set(self.tags_pane.extract_tags())) or (self.initial_processing != self.params_pane.extract_params())

    def handle_cancel(self) -> None:
        """Handle the cancel button in the dialog box (or the close-window event).
        """
        if self._needs_confirm_to_close():
            if not not gu.confirm_prompt("Discard changes to file data?", "Discard changes?", self):
                return
        self.close_window()

    # And now, app event protocol handlers for the BasicWindowMessagingMixIn class.
    def EVENT_file_deleted(self, which_file: Path) -> None:
        """If the file whose window we're looking at disappears, close the info window.
        """
        assert isinstance(which_file, Path)

        which_file = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, which_file)
        if which_file == self.which_file:
            self.close_window()

    def EVENT_filename_changed(self, old_name: Union[str, Path],
                               new_name: Path) -> None:
        """If the name for the file we're currently displaying has changed, then update
        the displayed info. This includes updating the window title and its index in the
        main window's subwindow list.
        """
        assert isinstance(old_name, Path)
        assert isinstance(new_name, Path)

        old_name = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, old_name)
        new_name = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, new_name)

        if old_name == self.which_file:
            self.which_file = new_name
            self.update_displayed_info()
            self.parent_window.subwindows[new_name] = self.parent_window.subwindows[old_name]
            del self.parent_window.subwindows[old_name]

    def EVENT_file_tags_change(self, which_file: Path) -> None:
        """If the file's tags have changed, we need to update the tags displayed.

        This currently overwrites any changes made by the user in this window.
        """
        assert isinstance(which_file, Path)

        which_file = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, which_file)
        if which_file == self.which_file:
            self.update_displayed_info()

    def EVENT_file_change_on_disk(self, which_file: Union[str, Path]) -> None:
        """If the file has changed on disk, we need to update the info we're displaying.
        """
        assert isinstance(which_file, Path)

        which_file = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, which_file)
        if which_file == self.which_file:
            self.update_displayed_info()

    def EVENT_file_processing_parameters_change(self, which_file: Path) -> None:
        """If the file has changed on disk, we need to update the info we're displaying.
        """
        pass        # FIXME! Update displayed values!


class MultiFileTaggingWindow(tk.Toplevel, gu.BasicWindowMessagingMixIn):
    """Window that presents a UI for incrementally tagging files, one by one, handling
    user actions and putting changes into the underlying database.
    """
    def __init__(self, files_to_tag: Iterable[Union[str, Path]],
                 database_to_modify: mh.MetadataStore,
                 num_already_tagged_files: int,
                 parent_window: Union[tk.Tk, tk.Toplevel],
                 preferred_files: Iterable[Union[Path, str]] = (),
                 *pargs, **kwargs):
        tk.Toplevel.__init__(self, *pargs, **kwargs)
        self.protocol("WM_DELETE_WINDOW", self.done_tagging)
        self.title(f"Tagging {database_to_modify.file_location.name}")

        preferred_files = set(f if isinstance(f, str) else str(f) for f in preferred_files)
        self.files_to_skip = [f if (isinstance(f, str)) else str(f) for f in files_to_tag if (('incremental_temp_skip' in database_to_modify[f] and (database_to_modify[f]['incremental_temp_skip'])))]
        self.files_to_skip = sorted(self.files_to_skip, key=lambda i: i in preferred_files, reverse=True)
        # testing for inclusion is a set is much faster than in a list, so build a set to test
        files_to_skip = set(self.files_to_skip)

        # All right, put together the list of files to tag. Put any "preferred files" in first, then others.
        self.files_to_tag = sorted([f if isinstance(f, str) else str(f) for f in files_to_tag if f not in files_to_skip],
                                   key=lambda i: i in preferred_files, reverse=True)

        # Now replace both lists with Path() equivalents
        self.files_to_skip = [Path(p) for p in self.files_to_skip]
        self.files_to_tag = [Path(p) for p in self.files_to_tag]

        self.database_to_modify = database_to_modify
        self.current_file = None
        self.num_already_tagged_files = num_already_tagged_files
        self.parent_window = parent_window
        self.make_widgets()
        self.display_next_file()

    def make_widgets(self) -> None:
        """Set up the widgets in the dialog box.
        """
        self.make_window_menus()
        content = ttk.Frame(self, padding=5)

        top_pane = ttk.Frame(content)
        self.completion_label = ttk.Label(top_pane)
        self.completion_label.grid(row=0, column=0, sticky=tk.W)
        self.current_file_name_label = ttk.Label(top_pane)
        self.current_file_name_label.grid(row=1, column=0, sticky=tk.W)
        self.columnconfigure(0, weight=1)
        top_pane.pack(side=tk.TOP, expand=True, fill=tk.BOTH)

        self.tags_pane = gu.FileTaggerPane(content)
        self.tags_pane.pack(side=tk.TOP, expand=tk.YES, fill=tk.BOTH)
        bottom_pane = ttk.Frame(content)
        self.stop_button = ttk.Button(bottom_pane, text="Done tagging", command=self.done_tagging)
        self.stop_button.pack(side=tk.LEFT)
        self.skip_this_file_button = ttk.Button(bottom_pane, text="Skip this file", command=self.skip_this_file)
        self.skip_this_file_button.pack(side=tk.LEFT)
        self.next_file_button = ttk.Button(bottom_pane, text="Next file", command=self.display_next_file)
        self.next_file_button.pack(side=tk.LEFT)
        self.view_button = ttk.Button(bottom_pane, text="View file", command=self.view_current_file_button_handler)
        self.view_button.pack(side=tk.RIGHT)
        bottom_pane.pack(side=tk.BOTTOM, expand=True, fill=tk.BOTH)

        content.columnconfigure(0, weight=1)
        content.grid(row=0, column=0, sticky=(tk.W, tk.N, tk.E, tk.S))

    def make_window_menus(self) -> None:
        """Add utility menus to the top of the dialog, so the user can do various
        things with the file while in the middle of the tagging process.
        """
        base_menu = tk.Menu(self)
        self.config(menu=base_menu)

        file_menu = tk.Menu(base_menu, tearoff=pref('allow-tearoffs'))
        file_menu.add_command(label="Rename file ...", command=self.do_rename)
        file_menu.add_command(label="Delete file", command=self.do_delete)
        base_menu.add_cascade(label="File", menu=file_menu)

        schedule_menu = tk.Menu(base_menu, tearoff=pref('allow-tearoffs'))
        schedule_menu.add_command(label="Clear all processing plans for this file", command=self.clear_all_processing)
        schedule_menu.add_separator()
        schedule_menu.add_command(label="Schedule audio removal ...", command=self.schedule_audio_removal)
        schedule_menu.add_command(label="Schedule audio downsampling ...", command=self.schedule_audio_downsampling)
        schedule_menu.add_command(label="Schedule video resize ...", command=lambda: gu.schedule_video_resize(self.database_to_modify, self.current_file))
        schedule_menu.add_separator()

        menu_resize = tk.Menu(schedule_menu, tearoff=pref('allow-tearoffs'))
        schedule_menu.add_cascade(menu=menu_resize, label="Rotate and flip")

        menu_resize.add_command(label=" 90° clockwise", command=lambda: self.schedule_video_rotation(how_much=90))
        menu_resize.add_command(label="180° clockwise", command=lambda: self.schedule_video_rotation(how_much=180))
        menu_resize.add_command(label="270° clockwise", command=lambda: self.schedule_video_rotation(how_much=270))
        menu_resize.add_separator()
        menu_resize.add_command(label="Flip horizontally", command=lambda: self.schedule_video_flip(horizontal=True, vertical=False))
        menu_resize.add_command(label="Flip vertically", command=lambda: self.schedule_video_flip(horizontal=False, vertical=True))
        menu_resize.add_separator()
        menu_resize.add_command(label="Add raw FFmpeg parameters ...", command=self.schedule_raw_ffmpeg_params)

        schedule_menu.add_command(label="Change aspect ratio ...", command=self.schedule_aspect_ratio_change)

        schedule_menu.add_separator()
        schedule_menu.add_command(label="Cut beginning of video ...", command=self.schedule_beginning_cut)
        schedule_menu.add_command(label="Cut end of video ...", command=self.schedule_end_cut)

        schedule_menu.add_separator()
        schedule_menu.add_command(label="Trim video frame size ...", command=self.schedule_frame_trim)
        base_menu.add_cascade(label="Schedule processing", menu=schedule_menu)

    @gu.trap_and_report_errors
    def clear_all_processing(self) -> None:
        """Clear out any processing plans for the currently displayed file.
        """
        self.database_to_modify.clear_next_processing(self.current_file)
        gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', which_file=self.current_file,
                                              exception_windows=(self,))

    @gu.trap_and_report_errors
    def schedule_audio_removal(self) -> None:
        """Friendly wrapper for database functionality.
        """
        self.database_to_modify.schedule_audio_removal(self.current_file, suppress_write=True)

    @gu.trap_and_report_errors
    def schedule_audio_downsampling(self) -> None:
        """Wrapper for friendly interface to audio-downsampling code above.
        """
        gu.schedule_audio_downsampling(self.database_to_modify, self.current_file, suppress_write=False)
        gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', self.current_file,
                                              exception_windows=(self,))

    @gu.trap_and_report_errors
    def schedule_video_rotation(self, how_much: int) -> None:
        """Wrapper for friendly interface to video-rotation code above.
        """
        self.database_to_modify.schedule_video_rotation(self.current_file, how_much=how_much, suppress_write=False)
        gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', self.current_file,
                                              exception_windows=(self,))

    @gu.trap_and_report_errors
    def schedule_video_flip(self, horizontal: bool = False,
                            vertical: bool = False) -> None:
        """Wrapper for friendly interface to video-flipping code above.
        """
        self.database_to_modify.schedule_video_flip(self.current_file, horizontal=horizontal, vertical=vertical,
                                                    suppress_write=False)
        gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', self.current_file,
                                              exception_windows=(self,))

    @gu.trap_and_report_errors
    def schedule_raw_ffmpeg_params(self) -> None:
        """Wrapper for friendly interface to "add raw FFmpeg parameters" dialog, above.
        """
        gu.generic_add_ffmpeg_parameters(self.database_to_modify, self.current_file)
        self.database_to_modify.write_data()

    @gu.trap_and_report_errors
    def schedule_aspect_ratio_change(self) -> None:
        """Convenience wrapper for top-level function near beginning of this module.
        """
        gu.schedule_aspect_ratio_change(self.database_to_modify, [self.current_file])

    @gu.trap_and_report_errors
    def schedule_beginning_cut(self) -> None:
        """A convenience wrapper for the friendly version in gui_utils.
        """
        gu.schedule_beginning_cut(self.database_to_modify, [self.current_file])

    def schedule_end_cut(self) -> None:
        """A convenience wrapper for the friendly version in gui_utils.
        """
        gu.schedule_end_cut(self.database_to_modify, [self.current_file])

    def schedule_frame_trim(self) -> None:
        """A convenience wrapper for the friendly version in gui_utils.
        """
        gu.schedule_frame_trim(self, self.database_to_modify, [self.current_file])

    @gu.trap_and_report_errors
    def move_files_to_front(self, which_files: Iterable[Path]) -> None:
        """For each file in WHICH_FILES, move it to the front of the self.files_to_tag
        list, regardless of whether it is or is not (a) already incrementally tagged, or
        (b) in the already-incrementally-skipped list. If the file is already in self's
        files_to_tag or files_to_skip list, it is removed from those lists before being
        added to the front of the files_to_tag list.

        Any files that do not exist are silently skipped. Similarly, if any of
        WHICH_FILES are the file currently being tagged, that file is not added back
        into the files_to_tag list: that would be silly, since self.current_file is,
        from the user's standpoint "the first item in the list of files to tag." (Also,
        self.files_to_tag[0] is in fact the file currently being tagged, and other code
        expects that to be the case.)

        Note that this does NOT make the first (existing) file in WHICH_FILES into the
        file currently being tagged, largely because having to deal with whether the
        user wants partially tagged files to be interrupted is a pain.
        """
        assert isinstance(which_files, Iterable)
        for f in which_files:
            assert isinstance(f, Path), f"ERROR! {self.__class__.__name__}.move_files_to_front was passed {f}, but that is of type {f.__class__.__name__}, not a Path!"

        valid_files = [f for f in which_files if f.exists() and f.is_file() and not f.samefile(self.current_file)]
        valid_files_absolute = {f.resolve() for f in valid_files}

        if not valid_files:
            self._root().set_window_status("No existing files to add to front of queue!", immediate=True)
            return

        self.files_to_skip = [i for i in self.files_to_skip if not i.resolve() in valid_files_absolute]

        # If we currently have a list of files to tag, the first item (idx 0) is the file currently being tagged, and
        # we want to leave it in place, adding VALID_FILES after it, then any other files that were already in the
        # list of files to be tagged. If the list of files waiting to be tagged doesn't have anything other than
        # the current file, then just add VALID_FILES after that. (Building it from scratch helps if the list has
        # somehow become degenerate by eliminating self.current_file from its position at index zero.)
        if len(self.files_to_tag) > 2:
            self.files_to_tag = [self.files_to_tag[0]] + valid_files + \
                                [i for i in self.files_to_tag[1:] if not i.resolve() in valid_files_absolute]
        else:
            self.files_to_tag = [self.current_file] + valid_files

        self.update_status_labels()
        self._root().set_window_status(f"Added {len(valid_files)} file{'s' if (len(valid_files) > 1) else ''} to front of queue! Not displacing file currently being tagged.", immediate=True)


    @gu.trap_and_report_errors
    def do_rename(self) -> None:
        """Rename the file we're currently tagging.
        """
        old_name = self.current_file
        # CHECKED! This code path properly results in a call to change_item_iid
        new_name = gu.rename_video(self.current_file, self.database_to_modify, parent_window=self)
        if new_name:
            try:
                if len(self.files_to_tag) > 0:
                    new_name = utils.relative_to_with_name(self._root().displayed_database.file_location, new_name)
                    if self.files_to_tag[0] == self.current_file:
                        self.files_to_tag[0] = new_name
                else:
                    self.files_to_tag = [new_name]
            except (TypeError,):
                pass
            self.current_file = new_name
            self.update_status_labels()
        else:
            self.parent_window.set_window_status_to_canceled(True, True)

    @gu.trap_and_report_errors
    def do_delete(self, suppress_write: bool = False) -> None:
        """Delete the file we're currently tagging, then move on to the next file.
        """
        gu.delete_video(self.database_to_modify, self.current_file, parent_window=self, suppress_write=suppress_write)

        # Now move on to the next video that needs to be tagged: no point tagging a video that doesn't exist any more.
        self.skip_this_file()

    def update_status_labels(self) -> None:
        """Update the counts of tagged/untagged files in the dialog box, and also the
        name of the file currently being edited.
        """
        if self.current_file:
            self.current_file_name_label['text'] = f"Currently tagging: {self.current_file}"
        self.completion_label['text'] = f"Tagged / Remaining / Skipped: {self.num_already_tagged_files} / {len(self.files_to_tag)} / {len(self.files_to_skip)}"

    def _populate_tags(self, tags: List[str]) -> None:
        """Put the tags from TAGS into SELF's tags pane's editable tags field.
        """
        self.tags_pane.set_tags(tags)

    def _extract_tags(self) -> List[str]:
        """Just delegate to the tags pane's method
        """
        return self.tags_pane.extract_tags()

    def wrap_up(self) -> None:
        """Do any finalization that needs to happen, then destroy the window.
        """
        # self.parent_window.rebuild_list()           # Check: can we finally not need to call this?
        self.parent_window.subwindows['incremental tag'] = None
        self.destroy()

    def _approve_current_tags(self) -> None:
        """Apply the currently entered tags to the file currently being tagged.

        If there are no tags, instead pretend that we'd hit the "Skip this file" button.
        If the tags haven't changed relative to the tags currently in the database, i.e.
        haven't been edited while the dialog box was open, also silently behave as if
        the user had hit the "Skip this file" button.

        If there is no current reference to a file that's being tagged, or that file no
        longer exists, just silently do nothing.
        """
        if (self.current_file) and (self.current_file.exists()):            # If we've deleted the current file, just move along.
            if (self._extract_tags()) and (self.database_to_modify.get_tags(self.current_file) != self._extract_tags()):
                # Only treat this file as tagged if we've actually tagged it.
                self.database_to_modify.set_tags(self.current_file, self._extract_tags())
                self._root().video_list.scroller.rebuild_single_list_item(self.current_file)
                if self.current_file in self.files_to_tag:
                    self.files_to_tag.remove(self.current_file)
                self.database_to_modify[self.current_file]['incrementally_tagged'] = datetime.datetime.now().isoformat(' ')
                self.num_already_tagged_files += 1
                if 'incremental_temp_skip' in self.database_to_modify[self.current_file]:
                    del self.database_to_modify[self.current_file]['incremental_temp_skip']
                self.database_to_modify.write_data()
            else:                           # Otherwise, if tags field is empty, act as if we're skipping this file.
                self.skip_this_file()

    @gu.trap_and_report_errors
    def display_next_file(self) -> None:
        """Set up the dialog box for the next file to be edited. This involves populating
        self.current_file with the next file to be tagged, updating the stuff handled by
        update_status_labels(), and populating the tagging field with any existing tags
        for the new file. If there's already a current file, then we first need to apply
        the tags in the tagging field to that file and mark that file as 'incrementally
        tagged'.
        """
        try:
            self._approve_current_tags()
        except ValueError as errrr:
            gu.error_message_box("Cannot move on to next file: Unbalanced quotation marks!", errrr)
            return
        if (self.files_to_skip) and (not self.files_to_tag):
            for f in self.files_to_skip:
                if 'incremental_temp_skip' in self.database_to_modify[f]:
                    del self.database_to_modify[f]['incremental_temp_skip']
            self.files_to_tag.extend(self.files_to_skip)
            self.files_to_skip = list()
        if self.files_to_tag:
            while (len(self.files_to_tag) > 0) and (not self.files_to_tag[0].exists()):
                self.files_to_tag.pop(0)    # Underlying db may have changed; make sure the file we're switching to still exists. Keep trying until it does or until we run out of files to try.
            self.current_file = self.files_to_tag[0]
            self._populate_tags(self.database_to_modify.get_tags(self.current_file))
            self.update_status_labels()
            if self.parent_window.video_list.scroller.the_list.exists(self.current_file):
                self.parent_window.scheduler.queue_task(self.parent_window.video_list.scroller.the_list.selection_set, self.current_file)
                self.parent_window.scheduler.queue_task(self.parent_window.video_list.scroller.the_list.see, self.current_file)
            if pref('auto-play-when-tagging'):
                self.view_current_file_button_handler()
        else:
            self.wrap_up()

    def skip_this_file(self) -> None:
        """Do not modify the tags for this file. Ignore any data entry that has occurred.
        Put it at the end of the list of files to be tagged, mark it as skipped during
        incremental tagging so it doesn't appear in the list of files to tag next time
        (at least until we've skipped everything untagged), and move on to the next
        file, setting up the dialog box for that file.
        """
        if self.current_file and (self.current_file in self.database_to_modify):
            # Theoretically, the file could have disappeared (been deleted, etc.) If so, nothing to do but move on.
            if self._extract_tags() != self.database_to_modify.get_tags(self.current_file):
                if not gu.ask_yes_or_no("Really abandon existing tags?", title="Really?", parent=self):
                    return
            skipped_file = self.current_file
            if skipped_file in self.files_to_tag:
                self.files_to_tag.remove(skipped_file)
            self.files_to_skip.append(skipped_file)

            # already-incrementally-tagged files can wind up in the to-tag queue if the user explicitly puts them
            # there from the main window during tagging. If we skip them again, don't bother to mark them as
            # incrementally skipped; they won't be automatically put back in the queue during the next incremental
            # tagging session, anyway.
            if not (('incrementally_tagged' in self.database_to_modify[skipped_file]) and
                    (self.database_to_modify[skipped_file]['incrementally_tagged'])):
                self.database_to_modify[skipped_file]['incremental_temp_skip'] = datetime.datetime.now().isoformat(' ')

        self.current_file = None
        self.display_next_file()

    @gu.trap_and_report_errors
    def done_tagging(self) -> None:
        """Confirm that the user is done tagging, then call the final wrap-up routines.
        """
        if (self._extract_tags()) and (self._extract_tags() != self.database_to_modify.get_tags(self.current_file)):
            if not (gu.ask_yes_or_no(f"Save changes to tags for {Path(self.current_file).name} and stop tagging?",
                                     title="Done?", parent=self)):
                return
            self._approve_current_tags()
        elif not gu.ask_yes_or_no("Stop tagging?", title="Finished?", parent=self):
            return
        self.wrap_up()

    def view_current_file_button_handler(self) -> None:
        """Handle the 'view' button.
        """
        gu.view_media([self.current_file])
        if self.parent_window.video_list.scroller.the_list.exists(self.current_file):
            self.parent_window.video_list.scroller.the_list.selection_set(self.current_file)
            self.parent_window.video_list.scroller.the_list.see(self.current_file)

    # Now, the app event handlers that BasicWindowMessagingMixIn requires.
    def EVENT_file_deleted(self, which_file: Path) -> None:
        """Handle the 'file deleted' event by checking to see if it's on any of our lists
        and, if so, removing it. Also checks to see if it's the file we're currently
        tagging, and, if so, moves on to the next file waiting to be tagged.
        """
        assert isinstance(which_file, Path)

        which_file = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, which_file)

        if which_file in self.files_to_skip:
            self.files_to_skip.remove(which_file)
        if which_file in self.files_to_tag:
            self.files_to_tag.remove(which_file)
        if self.current_file == which_file:
            self.display_next_file()
        self.update_status_labels()

    def EVENT_filename_changed(self, old_name: Path,
                               new_name: Path) -> None:
        """Handle the 'file renaming' event bY checking to see if (a) the file renamed
        is in our to-tag to to-skip lists, and (b) checking to see if it's the file
        we're currently tagging.
        """
        assert isinstance(old_name, Path)
        assert isinstance(new_name, Path)
        old_name = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, old_name)
        new_name = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, new_name)

        if old_name in self.files_to_skip:
            self.files_to_skip[self.files_to_skip.index(old_name)] = new_name
        if old_name in self.files_to_tag:
            self.files_to_tag[self.files_to_tag.index(old_name)] = new_name
        if self.current_file == old_name:       # FIXME! old_name has been modified to be relative to database, and now self.current_file cannot possibly match the modified version!
            self.current_file = new_name
        self.update_status_labels()

    def EVENT_file_tags_change(self, which_file: Path) -> None:
        assert isinstance(which_file, Path)
        if self.current_file and which_file.samefile(self.current_file):        #FIXME! We should be ADDING NEW TAGS TO THE FIELD, not overwriting tags currently in the field!
            self._populate_tags(self.database_to_modify.get_tags(which_file))

    def EVENT_file_change_on_disk(self, which_file: Path) -> None:
        """Handle the "file has changed on disk" notification to see whether the file in
        question is the file we're currently examining. If so, and if the prefs say we
        autoplay during tagging, then we restart the movie in question.

        # FIXME! In case prefs say we don't autoplay, but the user has started it
        manually, we should be tracking whether the "view file" button has been hit
        since we changed which file we're tagging.
        """
        assert isinstance(which_file, Path)
        which_file = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, which_file)

        if (which_file == self.current_file) and (self.current_file.exists()):
            if pref('auto-play-when-tagging'):
                gu.view_media([self.current_file])

    def EVENT_file_processing_parameters_change(self, which_file: Path) -> None:
        pass        # intentionally ignore this event.


class ProcessingTreeView(FlexibleTreeview):
    """A Treeview scroller used to display the list of files waiting to be processed in
    the next batch-processing run.
    """
    def __init__(self, *pargs, **kwargs):
        FlexibleTreeview.__init__(self, *pargs, **kwargs)
        self['show'] = 'headings'
        columns = ('file', 'parameters')
        self['columns'] = columns
        self['displaycolumns'] = columns
        self.configure(columns=columns)
        self.column('file', anchor='w', stretch=True)
        self.column('parameters', anchor='e', stretch=True)
        self.heading('file', text='file', command=lambda: self.sort_by_column('file'))
        self.heading('parameters', text='parameters', command=lambda: self.sort_by_column('parameters'))

    def rebuild_list(self) -> None:
        """Rebuild the list, based on files scheduled for processing in the currently
        displayed database.
        """
        db = self.master.master.displayed_database
        self.empty_list()
        for f in [i for i in db if db[i]['next_processing']]:
            self.insert('', 'end', iid=f, text=f, values=(f, shlex.join(db[f]['next_processing'])))


class TagsTreeView(FlexibleTreeview):
    """A TreeView scroller used to display the list of all tags in the database.
    """
    def __init__(self, *pargs, **kwargs) -> None:
        FlexibleTreeview.__init__(self, *pargs, **kwargs)
        self['show'] = 'headings'
        columns = ('tag', 'count')
        self['columns'] = columns
        self['displaycolumns'] = columns
        self.configure(columns=columns)
        self.column('tag', anchor='w', stretch=True)
        self.column('count', anchor='e', stretch=True)
        self.heading('tag', text='tag', command=lambda: self.sort_by_column('tag'))
        self.heading('count', text='count', command=lambda: self.sort_by_column('count'))

    def sort_by_column(self, col: str, reverse: bool = False) -> None:
        self.default_sort = (col, reverse)  # Make this the new default sort for the list.

        l = [(self.set(k, col), k) for k in self.get_children()]
        if not l:  # Dealing with an empty database? Don't bother trying to sort, which will throw errors anyway.
            return
        if col == "tag":
            l.sort(key=lambda t: utils.default_sort(t[0]), reverse=reverse)
        elif col == "count":
            l.sort(key=lambda t: int(t[0]), reverse=reverse)

        for index, (_, k) in enumerate(l):  # rearrange items in sorted positions
            self.move(k, '', index)

        self.heading(col, command=lambda *args: self.sort_by_column(col, not reverse))  # next time, reverse sort

    def rebuild_list(self) -> None:
        """Rebuild the list, based on the tags in the currently displayed database.
        """
        self.empty_list()
        for t, count in self.master.master.displayed_database.all_tags_with_counts(sorted_order=True).items():
            self.insert('', 'end', iid=t, text=t, values=(t, str(count)))

    def do_rename_tag(self) -> None:
        """Rename the currently selected tag.
        """
        for t in self.selection():
            gu.rename_tag(database=self.master.master.displayed_database, main_window=self._root(),
                          tags_window=self.master.master, tag_to_rename=t)

    def do_delete_tag(self) -> None:
        """Delete the currently selected tag from the database.
        """
        for t in self.selection():
            gu.delete_tag(database=self.master.master.master.displayed_database, tags_window=self.master.master,
                          main_window=self._root(), tag_to_delete=t)

    def do_select_items_with_tag(self) -> None:
        """Find all items in the database that have a specified tag and select them in the
        main window's items list, unselecting any items that are already selected.
        """
        tags, new_sel_files = self.selection(), set()
        for t in tags:
            for entry in (f for f in self._root().displayed_database if f not in new_sel_files):
                if t in self._root().displayed_database.get_tags(Path(entry)):
                    new_sel_files.add(entry)
        if new_sel_files:
            self._root().video_list.scroller.the_list.selection_set(*new_sel_files)
            self._root().video_list.scroller.the_list.see(list(new_sel_files)[0])

    def make_popups(self) -> None:
        """Make the popup menu that's held in reserve for right-clicks.
        """
        self.column_body_popup = tk.Menu(self, tearoff=False)
        self.column_body_popup.add_command(label="Select files with this tag in main window", command=self.do_select_items_with_tag)
        self.column_body_popup.add_separator()
        self.column_body_popup.add_command(label="Rename tag ...", command=self.do_rename_tag)
        self.column_body_popup.add_command(label="Delete tag ...", command=self.do_delete_tag)
        self.column_body_popup.add_separator()
        self.column_body_popup.add_command(label="Refresh tag list", command=self.rebuild_list)
        gu.right_click_bind(self, self.popup)
        # No need to inherit superclass's method here -- it only handles column heading right-clicks, and we don't have any column headings!

    def popup(self, event: tk.Event):
        """Pop up the popup menu.
        """
        region = self.identify("region", event.x, event.y)
        if region == "heading":
            FlexibleTreeview.popup(self, event)     # headings are handled by the superclass!
        else:
            self.column_body_popup.post(event.x_root, event.y_root)
            self.column_body_popup.focus_set()


class ProcessingQueueWindow(tk.Toplevel, gu.BasicWindowMessagingMixIn):
    """A window that displays the current list of files waiting to be processed, along
    with their processing parameters.
    """
    def __init__(self, database_to_display: mh.MetadataStore,
                 parent_window: Union[tk.Tk, tk.Toplevel], *pargs, **kwargs):
        tk.Toplevel.__init__(self, *pargs, **kwargs)
        self.parent_window = parent_window
        self.displayed_database = database_to_display
        self.title(f"Files to process in {database_to_display.file_location.name}")
        self.protocol('WM_DELETE_WINDOW', self.do_close)
        self.make_widgets()

    def make_widgets(self) -> None:
        content = ttk.Frame(self, padding=5)
        button_frame = ttk.Frame(content)
        self.refresh_button = ttk.Button(button_frame, text="Refresh", command=self.rebuild_processing_list)
        self.refresh_button.pack(side=tk.RIGHT)
        self.process_button = ttk.Button(button_frame, text="Process files ...", command=self.do_batch_process)
        self.process_button.pack(side=tk.RIGHT)
        self.clear_queue_button = tk.Button(button_frame, text="Clear queue", command=self.do_clear_queue)
        self.clear_queue_button.pack(side=tk.RIGHT)
        self.edit_button = ttk.Button(button_frame, text="Edit", command=self.do_edit)
        self.edit_button.pack(side=tk.LEFT)
        self.view_button = ttk.Button(button_frame, text="View", command=self.do_view)
        self.view_button.pack(side=tk.LEFT)
        self.delete_button = ttk.Button(button_frame, text="Delete", command=self.delete_item)
        self.delete_button.pack(side=tk.LEFT)
        button_frame.pack(side=tk.BOTTOM, expand=tk.NO, fill=tk.X)
        self.vscrollbar = ttk.Scrollbar(content)
        self.vscrollbar.pack(side=tk.RIGHT, expand=tk.NO, fill=tk.Y)
        self.processing_list = ProcessingTreeView(content, yscrollcommand=self.vscrollbar.set)
        self.processing_list.pack(side=tk.TOP, expand=tk.YES, fill=tk.BOTH)
        self.vscrollbar.config(command=self.processing_list.yview)
        content.pack(side=tk.TOP, expand=tk.YES, fill=tk.BOTH)
        self.rebuild_processing_list()

    def rebuild_processing_list(self) -> None:
        self.processing_list.rebuild_list()

    def delete_item(self) -> None:
        cur_sel = self.processing_list.selection()
        if not gu.confirm_prompt('Clear all processing plans for ' + (f'{cur_sel[0]}' if (len(cur_sel) == 1) else f'these {len(cur_sel)} files') + '?',
                                 parent=self):
            self.parent_window.set_window_status_to_canceled(True, True)
            return
        else:
            for f in cur_sel:
                self.parent_window.displayed_database[f]['next_processing'] = list()
                if 'next_processing_params' in self.parent_window.displayed_database[f]:
                    del self.parent_window.displayed_database[f]['next_processing_params']

    def do_view(self) -> None:
        """Open the currently selected video(s) in the default media viewer.
        """
        gu.view_media(self.processing_list.selection())

    def do_edit(self) -> None:
        """Edit the processing parameters for the selected file(s).
        """
        cur_sel = self.processing_list.selection()
        self.parent_window.set_window_status(f'Changing processing parameters for {len(cur_sel)} files ...')

        for i, f in enumerate(cur_sel, start=1):
            data = gu.get_data_from_user(data_needed={
                'parameters': {
                    'kind': gu.ProcessingParameterPane,
                    'validator': None,
                    'initial': self.parent_window.displayed_database[f]['next_processing']
                }}, window_title=f"Processing parameters for {f}:")
            if not data:
                if (i == len(cur_sel)) or gu.ask_yes_or_no(title="Cancel parameter change?",
                        message="Do you want to abandon adusting parameters for other files you haven't seen yet?"):
                    self.parent_window.set_window_status_to_canceled(True, True)
                    return
                else:
                    continue
            else:
                self.parent_window.displayed_database[f]['next_processing'] = data['parameters']

    def do_batch_process(self) -> None:
        num = self.parent_window.displayed_database._num_videos_to_process
        if gu.confirm_prompt(f"Begin processing {num} file" + ('s' if (num > 1) else '') + '?', parent=self):
            self.parent_window.do_process_videos()

    def do_clear_queue(self) -> None:
        """Entirely clear the processing queue.
        """
        self.parent_window.do_clear_processing_queue()

    def do_close(self) -> None:
        """Handle cleanup and destroy the window. Most notably, mark the 'tags in database'
        window as None for the parent window.
        """
        self.parent_window.subwindows['files to process'] = None
        self.destroy()

    # And now the handlers for app events required by BasicWindowMessagingMixIn
    def EVENT_file_deleted(self, which_file: Path) -> None:
        assert isinstance(which_file, Path)
        self.rebuild_processing_list()

    def EVENT_filename_changed(self, old_name: Path,
                               new_name: Path) -> None:
        assert isinstance(old_name, Path)
        assert isinstance(new_name, Path)
        self.rebuild_processing_list()

    def EVENT_file_tags_change(self, which_file: Path) -> None:
        """Nothing to do here, we don't deal with tags.
        """
        assert isinstance(which_file, Path)         # intentionally ignore this event

    def EVENT_file_change_on_disk(self, which_file: Path) -> None:
        """We're not really concerned with file contents.
        """
        assert isinstance(which_file, Path)         # intentionally ignore this event

    def EVENT_file_processing_parameters_change(self, which_file: Path) -> None:
        assert isinstance(which_file, Path)
        self.rebuild_processing_list()


class TagsInDatabaseWindow(tk.Toplevel, gu.BasicWindowMessagingMixIn):
    """A window that displays all the tags in the current database.
    """
    def __init__(self, database_to_display: mh.MetadataStore,
                 parent_window: Union[tk.Tk, tk.Toplevel], *pargs, **kwargs):
        tk.Toplevel.__init__(self, *pargs, **kwargs)
        self.parent_window = parent_window
        self.title(f"Tags in {database_to_display.file_location.name}")
        self.displayed_database = database_to_display
        self.protocol("WM_DELETE_WINDOW", self.do_close)
        self.make_widgets()

    def make_widgets(self) -> None:
        """Put together the widgets for the window.
        """
        content = ttk.Frame(self, padding=5)
        button_frame = ttk.Frame(content)
        self.refresh_button = ttk.Button(button_frame, text="Refresh", command=self.rebuild_tags_list)
        self.refresh_button.pack(side=tk.RIGHT)
        self.rename_tag_button = ttk.Button(button_frame, text="Rename tag...", command=self.rename_tag)
        self.rename_tag_button.pack(side=tk.LEFT)
        self.delete_tag_button = ttk.Button(button_frame, text="Delete tag...", command=self.delete_tag)
        self.delete_tag_button.pack(side=tk.LEFT)
        button_frame.pack(side=tk.BOTTOM, expand=tk.NO, fill=tk.X)
        self.vscrollbar = ttk.Scrollbar(content)
        self.vscrollbar.pack(side=tk.RIGHT, expand=tk.NO, fill=tk.Y)
        self.tags_list = TagsTreeView(content, yscrollcommand=self.vscrollbar.set)
        self.tags_list.pack(side=tk.TOP, expand=tk.YES, fill=tk.BOTH)
        self.vscrollbar.config(command=self.tags_list.yview)
        content.pack(side=tk.TOP, expand=tk.YES, fill=tk.BOTH)
        self.rebuild_tags_list()

    def do_close(self) -> None:
        """Handle cleanup and destroy the window. Most notably, mark the 'tags in database'
        window as None for the parent window.
        """
        self.parent_window.subwindows['tags in database'] = None
        self.destroy()

    def rebuild_tags_list(self) -> None:
        """Rebuild the textual list of tags displayed in the window.
        """
        oldval = self.tags_list.yview()              # Save position, then restore it after rebuilding list.
        self.tags_list.rebuild_list()
        self.tags_list.yview_moveto(oldval[0])

    def rename_tag(self) -> None:
        """Prompt the user for an existing tag and a tag to replace it. The existing tag
        will be replaced with the new tag in all tags for every file throughout the
        database.
        """
        self.tags_list.do_rename_tag()

    def delete_tag(self) -> None:
        """Delete a specified tag from every file in the database that has it.
        """
        self.tags_list.do_delete_tag()

    # And now the handlers for app events required by BasicWindowMessagingMixIn
    def EVENT_file_deleted(self, which_file: Path) -> None:
        assert isinstance(which_file, Path)         # intentionally ignore this event.

    def EVENT_filename_changed(self, old_name: Path,
                               new_name: Path) -> None:
        assert isinstance(old_name, Path)
        assert isinstance(new_name, Path)            # intentionally ignore this event.

    def EVENT_file_tags_change(self, which_file: Path) -> None:
        assert isinstance(which_file, Path)
        self.rebuild_tags_list()

    def EVENT_file_change_on_disk(self, which_file: Path) -> None:
        assert isinstance(which_file, Path)         # intentionally ignore this event

    def EVENT_file_processing_parameters_change(self, which_file: Path) -> None:
        pass                                        # intentionally ignore this event.


class MainTreeview(FlexibleTreeview):
    """A FlexibleTreeview customized to be the main display of the video list.
    """
    columns = ['Name', 'Duration', 'Tags', 'Last Modified', 'File Size', 'Location']  # FIXME: mo' columns, mo' info

    @gu.status_bar_announce_bracket('Sorting data ...')
    def re_sort_list(self, new_sort: Optional[Tuple[str, bool]] = None) -> None:
        """Override this method to wrap it in statusbar update calls, since sorting a
        large database can take a while.
        """
        FlexibleTreeview.re_sort_list(self, new_sort)

    @gu.status_bar_announce_bracket('Sorting data ...')
    def sort_by_column(self, col: str, reverse: bool = False) -> None:
        FlexibleTreeview.sort_by_column(self, col=col, reverse=reverse)

    def delete_video(self, which_file: Path,
                     suppress_write: bool = True) -> None:
        """Delete the entry with NODE_ID as its ID from the database, permanently
        (after confirming, if we are allowed to confirm).
        """
        gu.delete_video(which_database=self.master.master.master.displayed_database, suppress_write=suppress_write,
                        parent_window=self.master.master.master, which_file=which_file)

    @gu.trap_and_report_errors
    def handle_delete(self, suppress_write: bool = False) -> None:
        """Handle the 'delete video' command by getting the ID of the currently
        selected video and passing that off to self.delete_video().
        """
        for id in self.master.master.master.yield_current_selection():
            self.delete_video(id, suppress_write=True)
            self.master.delete_list_item(id)
        if not suppress_write:
            self.master.master.master.displayed_database.write_data()

    def do_view_media(self) -> None:
        """Just route the event to the parent's method.
        """
        gu.view_media(self.master.master.master.entire_current_selection())

    def do_video_info(self) -> None:
        """Pop up a "media info" window for each selected file. If there are too many files
        selected, confirm that that's what the user really wants to pop up (however
        many) windows. ("Too many" is configurable in the preferences.) If any of the
        windows are already open, bring it to the front instead of popping up a new
        copy of the same window.
        """
        if len(self._root().entire_current_selection()) > pref('max-windows-opened-unwarned'):
            if not gu.confirm_prompt(f"Really open {len(self._root().entire_current_selection())} windows?", parent=self):
                self._root().set_window_status_to_canceled()
                return
        for f in self._root().yield_current_selection():
            self._root().open_file_info_window(f)

    @gu.trap_and_report_errors
    def handle_rename(self) -> None:
        """Ask for a new name for the selected file, then rename it, keeping track of
        the file's old information under the new name.
        """
        db = self._root().displayed_database
        for old_iid in self.master.master.master.entire_current_selection():
            new_iid = gu.rename_video(old_iid, db, parent_window=self._root())
            if new_iid:     # if we didn't cancel, change the iid for the row in the list to the new filename.
                new_iid = utils.relative_to_with_name(self._root().displayed_database.file_location, new_iid)
                self.master.change_item_iid(str(old_iid), str(new_iid))

    @gu.trap_and_report_errors
    def handle_create_playlist(self) -> None:
        """Create a playlist including the selected media files. Optionally, open the
        playlist immediately in a specified application.
        """
        which_files = self._root().video_list.scroller.the_list.selection()
        if not which_files:
            self._root().set_window_status("No files selected!", True, True)
            return
        data_requested = {
            'Playlist type': {'kind': list,
                               'validator': None,
                               'initial': ['.m3u, relative', '.m3u, absolute', '.m3u8, relative', '.m3u8, absolute']},
            'Open playlist in default player': {'kind': bool, 'validator': None, 'initial': False},
        }
        if pref('helper-apps'):
            data_requested['Open playlist in helper app'] = {'kind': bool, 'validator': None, 'initial': False}
            data_requested['Which helper application'] = {
                'kind': list,
                'validator': None,
                'initial': list(pref('helper-apps').keys())
            }
        data = gu.get_data_from_user(data_needed=data_requested, window_title=f'Create playlist for {len(which_files)}...')
        if not data:
            self._root().set_window_status_to_canceled(True, True)
            return
        if data['Playlist type'] == '.m3u, relative':
            format, relative = 'm3u', True
        elif data['Playlist type'] == '.m3u, absolute':
            format, relative = 'm3u', False
        elif data['Playlist type'] == '.m3u8, relative':
            format, relative = 'm3u8', True
        elif data['Playlist type'] == '.m3u8, absolute':
            format, relative = 'm3u8', False
        else:
            raise RuntimeError("Impossible playlist format somehow selected!")
        if data['Open playlist in default player']:
            apps_to_open = [pref('media-viewer')]
        else:
            apps_to_open = list()
        if 'Open playlist in helper app' in data:
            if data['Open playlist in helper app']:
                helper_apps = pref('helper-apps')
                app_name = data['Which helper application']
                app_path = str(helper_apps[app_name])
                apps_to_open.append(pref('helper-apps')[data['Which helper application']])
        save_location = filedialog.asksaveasfilename(parent=self)
        if not save_location:
            self._root().set_window_status_to_canceled(True, True)
            return
        save_location = Path(save_location)
        utils.produce_playlist([Path(p) for p in which_files], save_location, format, not relative)
        for a in apps_to_open:
            subprocess.Popen([str(a), str(save_location)])

    @gu.trap_and_report_errors
    def handle_tag(self) -> None:
        """Handle the 'Tag files ...' right-click command.

        We should maybe scan all selected videos and pre-populate the entry field with
        tags common to all, but we don't currently do this. (#FIXME?)
        """
        sel = self._root().entire_current_selection()
        db = self._root().displayed_database
        tags = gu.do_tag_files(sel, db)
        if tags:
            for f in sel:
                db.add_tags(f, tags, suppress_write=True)
                db.write_data()
                self.master.rebuild_single_list_item(f, db)
                gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_tags_change', which_file=f, exception_windows=(self.master,))
            self.master.master.master.displayed_database.write_data()

    @gu.trap_and_report_errors
    def clear_tags(self) -> None:
        """Handle the 'Remove tags ...' right-click command.
        """
        sel = self.master.master.master.entire_current_selection()
        db = self.master.master.master.displayed_database
        if gu.confirm_prompt(f"Really clear tags from {len(sel)} file(s)?", title="Clear tags?", parent=self):
            for p in sel:
                db.clear_tags(p)
                self.master.rebuild_single_list_item(p, db)
                gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_tags_change', which_file=p, exception_windows=[self.master])

    @gu.trap_and_report_errors
    def tag_this_now(self) -> None:
        """Handle the 'move to front of incremental tagging queue' command by passing it on
        to the incremental tagging window, if one exists; if one doesn't exist, simply
        starting the process will put selected files at the front of the window anyway.
        """
        if self._root().subwindows['incremental tag']:
            self._root().subwindows['incremental tag'].move_files_to_front(self._root().entire_current_selection())
        else:
            self._root().do_incremental_tag()

    @gu.trap_and_report_errors
    def schedule_audio_removal(self) -> None:
        """Schedule removal of audio from this video on the next processing run.
        """
        for f in self._root().yield_current_selection():
            self._root().displayed_database.schedule_audio_removal(f, suppress_write=True)
        self._root().displayed_database.write_data()

    @gu.trap_and_report_errors
    def schedule_audio_downsampling(self) -> None:
        """Schedule the downsampling of audio to prefs-specified maximums, to happen on the
        next processing run.
        """
        for f in self.master.master.master.yield_current_selection():
            gu.schedule_audio_downsampling(self._root().displayed_database, f, suppress_write=True)
            gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', f,
                                                  exception_windows=(self.master,))
        self._root().displayed_database.write_data()

    @gu.trap_and_report_errors
    def schedule_video_resize(self) -> None:
        """Schedule the resizing of the video for the next processing run, based on
        settings configured in user preferences.
        """
        changed = False
        database = self._root().displayed_database

        try:
            for f in self._root().yield_current_selection():
                movie_metadata = database[f]['movie_metadata']
                ini_width, ini_height = movie_metadata['frame width'], movie_metadata['frame height']
                data = gu.get_data_from_user({
                    'new width':  {'kind': int, 'validator': gu.positive_integer_validator_func, 'initial': ini_width},
                    'new height': {'kind': int, 'validator': gu.positive_integer_validator_func, 'initial': ini_height},
                }, window_title=f"Enter new dimensions for {f.name}")
                if data:
                    changed = True
                    database.schedule_video_resize(which_file=f, new_width=data['new width'], new_height=data['new height'], suppress_write=True)
                    gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', f,
                                                          exception_windows=(self._root(),))
        finally:
            if changed:
                self._root().displayed_database.write_data()

    def schedule_aspect_ratio_change(self) -> None:
        """A convenience wrapper for the friendly version near the top of this module.
        """
        gu.schedule_aspect_ratio_change(self._root().displayed_database, self.master.master.master.yield_current_selection())

    def schedule_beginning_cut(self) -> None:
        """A convenience wrapper for the friendly version in gui_utils.
        """
        gu.schedule_beginning_cut(self._root().displayed_database, self.master.master.master.yield_current_selection())

    def schedule_end_cut(self) -> None:
        """A convenience wrapper for the friendly version in gui_utils.
        """
        gu.schedule_end_cut(self._root().displayed_database, self.master.master.master.yield_current_selection())

    def schedule_frame_trim(self) -> None:
        """A convenience wrapper for the friendly version in gui_utils.
        """
        gu.schedule_frame_trim(self._root(), self._root().displayed_database, self.master.master.master.yield_current_selection())

    @gu.trap_and_report_errors
    def schedule_video_rotation(self, how_much: int) -> None:
        """Schedule a video rotation by HOW_MUCH degrees, with the same meaning and
        constraints as in the underlying function it's passed to.
        """
        for f in self._root().yield_current_selection():
            self._root().displayed_database.schedule_video_rotation(f, how_much=how_much, suppress_write=True)
            gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', self.current_file,
                                                  exception_windows=(self,))
        self._root().displayed_database.write_data()

    @gu.trap_and_report_errors
    def schedule_video_flip(self, horizontal: bool = False,
                            vertical: bool = False) -> None:
        """Schedule a horizontal and/or vertical flip of the video(s) selected for the
        next processing run.
        """
        for f in self._root().yield_current_selection():
            self._root().displayed_database.schedule_video_flip(f, horizontal=horizontal, vertical=vertical,
                                                                suppress_write=True)
            gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', f,
                                                  exception_windows=(self.parent,))
        self.master.master.master.displayed_database.write_data()

    @gu.trap_and_report_errors
    def clear_scheduled_processing(self) -> None:
        """Clear the scheduled processing plans for all selected files.
        """
        for f in self.master.master.master.yield_current_selection():
            self.master.master.master.displayed_database[f]['next_processing'] = list()
        self.master.master.master.displayed_database.write_data()

    @gu.trap_and_report_errors
    def schedule_raw_ffmpeg_params(self) -> None:
        """Wrapper for routine that adds free-entry parameters to the FFmpeg invocation on
        the next processing run.
        """
        for f in self._root().yield_current_selection():
            gu.generic_add_ffmpeg_parameters(self._root().displayed_database, f)
        self._root().displayed_database.write_data()

    @gu.trap_and_report_errors
    def do_execute_with(self, prog: Path) -> None:
        """Open the currently selected files using PROG, which is the full path to
        a program.
        """
        assert isinstance(prog, Path)
        assert prog.is_file(), f"Helper app {prog} is a not a regular file!"
        files = [str(p) for p in self._root().entire_current_selection()]
        subprocess.Popen([str(prog.resolve())] + files)

    @gu.trap_and_report_errors
    def do_add_new_helper_app(self) -> None:
        """Add a new helper app to the Open With ... menu.
        """
        data = gu.get_data_from_user(data_needed={
            'displayed name':
                { 'kind': str,
                  'validator': None,
                  'initial': '' },
            'program location':
                { 'kind': Path,
                  'validator': gu.executable_file_validator,
                  'initial': '' },
            '':
                {'kind': 'text',
                 'validator': None,
                 'initial': 'Full path to program executable' },
        }, window_title="Helper application to add")
        if not data:
            self._root().set_window_status_to_canceled(True, True)
            return
        utils.prefs.set_helper_app(executable_path=data['program location'], executable_description=data['displayed name'])
        gu.redirect_prints_to_status_bar(self._root().status_bar, True, utils.prefs.save_preferences)
        self.rebuild_helper_apps_menu()

    @gu.trap_and_report_errors
    def do_remove_helper_apps(self) -> None:
        """View and edit the list of helper apps.
        """
        data = gu.get_data_from_user(data_needed={name: {'kind': bool, 'validator': None, 'initial': True} for name in utils.prefs['helper-apps']})
        if data:
            utils.prefs['helper-apps'] = {key: value for key, value in utils.prefs['helper-apps'].items() if data[key]}
        utils.prefs.save_preferences()
        self.rebuild_helper_apps_menu()

    def rebuild_helper_apps_menu(self) -> None:
        """Build the 'Open with ...' helper applications menu that appears when an entry in
        the file list is right-clicked.
        """
        self.helper_app_menu.delete(0, 'end')
        for name, prog in pref('helper-apps').items():
            self.helper_app_menu.add_command(label=name, command=lambda p=prog: self.do_execute_with(Path(p)))
        self.helper_app_menu.add_separator()
        self.helper_app_menu.add_command(label="Add helper application ...", command=self.do_add_new_helper_app)
        self.helper_app_menu.add_command(label="View/edit helper applications ...", command=self.do_remove_helper_apps)

    def make_popups(self) -> None:
        """Make the popup menu that's held in reserve for right-clicks.
        """
        self.column_body_popup = tk.Menu(self, tearoff=False)
        self.column_body_popup.add_command(label="Play video(s)", command=self.do_view_media)
        self.column_body_popup.add_command(label="Video info ...", command=self.do_video_info)
        self.helper_app_menu = tk.Menu(self.column_body_popup, tearoff=False)
        self.column_body_popup.add_cascade(menu=self.helper_app_menu, label="Open with")
        self.rebuild_helper_apps_menu()
        self.column_body_popup.add_separator()
        self.column_body_popup.add_command(label="Delete video(s) ...", command=self.handle_delete)
        self.column_body_popup.add_command(label="Rename video(s) ...", command=self.handle_rename)
        self.column_body_popup.add_separator()
        self.column_body_popup.add_command(label="Tag video(s) ...", command=self.handle_tag)
        self.column_body_popup.add_command(label="Clear tags ...", command=self.clear_tags)
        self.column_body_popup.add_command(label="Move to front of incremental tagging queue", command=self.tag_this_now)
        self.column_body_popup.add_separator()
        self.column_body_popup.add_command(label="Create playlist for selected videos ...", command=self.handle_create_playlist)
        self.column_body_popup.add_separator()

        menu_schedule = tk.Menu(self.column_body_popup, tearoff=pref('allow-tearoffs'))
        self.column_body_popup.add_cascade(menu=menu_schedule, label="Schedule processing")
        menu_schedule.add_command(label="Schedule audio removal ...", command=self.schedule_audio_removal)
        menu_schedule.add_command(label="Schedule audio downsampling ...", command=self.schedule_audio_downsampling)
        menu_schedule.add_command(label="Schedule video resize ...", command=self.schedule_video_resize)
        menu_schedule.add_separator()

        menu_resize = tk.Menu(menu_schedule, tearoff=pref('allow-tearoffs'))
        menu_schedule.add_cascade(menu=menu_resize, label="Rotate and flip")
        menu_resize.add_command(label=" 90° clockwise", command=lambda: self.schedule_video_rotation(how_much=90))
        menu_resize.add_command(label="180° clockwise", command=lambda: self.schedule_video_rotation(how_much=180))
        menu_resize.add_command(label="270° clockwise", command=lambda: self.schedule_video_rotation(how_much=270))
        menu_resize.add_separator()
        menu_resize.add_command(label="Flip horizontally", command=lambda: self.schedule_video_flip(horizontal=True, vertical=False))
        menu_resize.add_command(label="Flip vertically", command=lambda: self.schedule_video_flip(horizontal=False, vertical=True))

        menu_schedule.add_separator()
        menu_schedule.add_command(label="Change aspect ratio ...", command=self.schedule_aspect_ratio_change)

        menu_schedule.add_separator()
        menu_schedule.add_command(label="Cut beginning of video ...", command=self.schedule_beginning_cut)
        menu_schedule.add_command(label="Cut end of video ...", command=self.schedule_end_cut)

        menu_schedule.add_separator()
        menu_schedule.add_command(label="Trim video frame size ...", command=self.schedule_frame_trim)

        menu_schedule.add_separator()
        menu_schedule.add_command(label="Add raw FFmpeg parameters ...", command=self.schedule_raw_ffmpeg_params)
        menu_schedule.add_separator()
        menu_schedule.add_command(label="Clear scheduled processing ...", command=self.clear_scheduled_processing)
        self.column_body_popup.bind("<FocusOut>", lambda *args: self.column_body_popup.unpost())
        FlexibleTreeview.make_popups(self)

    def popup(self, event: tk.Event):
        """Pop up the popup menu.
        """
        region = self.identify("region", event.x, event.y)
        if region == "heading":
            FlexibleTreeview.popup(self, event)     # headings are handled by the superclass!
        else:
            self.column_body_popup.post(event.x_root, event.y_root)
            self.column_body_popup.focus_set()

    def filter(self, filter_proc: Optional[Callable] = None):
        """Override the superclass's method: we inherit, then update the status bar after
        filtering is done.
        """
        if not self._root().displayed_database:        # If we're not yet displaying a database, nothing needs to be filtered.
            return
        FlexibleTreeview.filter(self, filter_proc)

        s, p = len(self.get_children()), len(self._root().displayed_database)
        if s < p:
            self._root().set_window_status(f"Showing {s} of {p} media in this database", True, False)
        else:
            self._root().set_window_status(f"Showing {p} media in this database", True, False)


class VideoFilter(ttk.Frame):
    """A filter box for the top of the database window, to help find items quickly.
    """
    def __init__(self,
                 parent: ttk.Frame,
                 *pargs, **kwargs):
        ttk.Frame.__init__(self, parent, *pargs, **kwargs)
        # self.config(background="#eee")        # FIXME!
        self.last_keystroke = None      # Or a float from time.monotonic()
        self.make_widgets()

    def _filter_list_by_exact_phrase(self, match_text: str,
                                     id: str) -> bool:
        """Loosely matches the items in the MainTreeView against the string MATCH_TEXT.
        More specifically, MATCH_TEXT matches an item with ID if MATCH_TEXT case-
        insensitively and without considering diacritics appears in the name of that
        item, or if that string appears in a tag attached to that item. If it matches,
        then _filter_list_by_exact_phrase() returns FALSE, meaning that the item *should
        not be filtered out* (because it matches); otherwise, it returns True,
        indicating that the item *should be filtered out* (because it does not match).
        This is perhaps counterintuitive: it is the boolean inverse of the question
        "should this item be in the list?"
        """
        assert id in self._root().displayed_database
        comparator = utils.default_sort(match_text).strip()
        if comparator in id:
            return False
        for t in self._root().displayed_database.get_tags(Path(id)):
            if comparator in utils.default_sort(t).strip():
                return False
        return True

    def _filter_list_by_any_word(self, match_text: str,
                                 id: str) -> bool:
        """Loosely matches the items in the MainTreeView against the string MATCH_TEXT,
        where MATCH_TEXT is a whitespace-separated list of words, any of which may (case
        insensitively) match the file name or any tag associated with the file.

        The return value has the same meaning as in the other filterbar filter
        functions: True means it SHOULD BE FILTERED (i.e., not appear on the list), and
        False means it SHOULD NOT BE FILTERED (i.e., should appear on the list).
        """
        assert id in self._root().displayed_database
        comparator = set([utils.default_sort(i).strip() for i in utils.default_sort(match_text).strip().split()])
        title = Path(id)
        title_comparator = set([title.parent] + [utils.default_sort(i).strip() for i in utils.default_sort(title.name).strip().split()])
        if comparator.intersection(title_comparator):
            return False
        if comparator.intersection(set([utils.default_sort(i).strip() for i in self._root().displayed_database.get_tags(Path(id))])):
            return False
        return True

    def _filter_list_by_every_word(self, match_text: str,
                                   id: str) -> bool:
        """Loosely matches the items in the MainTreeView against the string MATCH_TEXT,
        where a match means that every word in the whitespace-separated textual list
        provided in the string MATCH_TEXT appears in either the name of the file or the
        tags associated with the file.

        The return value has the same meaning as in the other filterbar filter
        functions: True means it SHOULD BE FILTERED (i.e., not appear on the list), and
        False means it SHOULD NOT BE FILTERED (i.e., should not appear on the list).
        """
        assert id in self._root().displayed_database
        id_comparator = utils.default_sort(id).strip()
        tags_comparator = [utils.default_sort(i).strip() for i in self._root().displayed_database.get_tags(Path(id))]
        for w in [utils.default_sort(i).strip() for i in utils.default_sort(match_text).strip().split()]:
            if w in id_comparator:
                continue
            if w not in tags_comparator:
                return True
        return False

    def _filter_list_by_regex(self, match_text: str,
                              id: str) -> bool:
        """(Non-loosely) matches the items in the MainTreeView against the regular
        expression MATCH_TEXT, where "a match" means that the MATCH_TEXT regex matches
        either the filename or else one of the tags associated with that file in the
        database. Unlike other filterbar matching modes, this function matches the exact
        regex entered without pre-processing it in any way whatsoever: no stripping of
        whitespace from the ends, no caefolding -- all of these could change the meaning
        of the regex.

        The return value has the same meaning as in the other filterbar filter
        functions: True means it SHOULD BE FILTERED (i.e., not appear on the list), and
        False means it SHOULD NOT BE FILTERED (i.e., should not appear on the list).
        """
        assert id in self._root().displayed_database
        regex = utils.regex_compile(match_text)
        if re.match(regex, Path(id).name):
            return False
        for t in self._root().displayed_database.get_tags(Path(id)):
            if re.match(regex, t):
                return False
        return True

    def _get_quick_filter_func(self) -> Callable:
        """Get the function that should be used to filter the file list, based on the
        current selection in the "Match type:" menu.
        """
        return self.match_mode.filter_procs[self.match_mode._getval()]

    def handle_entry_change(self, event: Optional[tk.Event] = None,
                            ignore_keystroke_time: bool = False) -> None:
        """Handle a change to the content of the filter.

        Consumes an EVENT, if one is passed, but does nothing with it. If
        IGNORE_KEYSTROKE_TIME is False (the default), does nothing unless it's been
        "long enough" (as configured in the global preferences)  since the last
        keystroke.
        """
        # First: if it last keystroke wasn't long ago enough, don't filter: there are other filtration events scheduled.
        if (not ignore_keystroke_time) and (time.monotonic() < (self.last_keystroke + (pref('filter-delay')/1000))):
            return

        # Next: avoid re-filtering a full list to full based on an empty filter.
        scroller = self._root().video_list.scroller.the_list
        if not self.entry_text.get().strip():   # if the text field is empty ...
            if not scroller.filtered:           # and the list of entries that have been filtered out is also empty ...
                return                          # we need not do anything.

        old_sel = scroller.selection() or None

        current_filter_text = self.entry_text.get().strip()
        current_filter = self._get_quick_filter_func()
        if current_filter_text:
            scroller.filter(filter_proc=lambda item: current_filter(current_filter_text, item))
        else:
            scroller.filter(None)

        if old_sel:
            new_sel = tuple(set(old_sel).intersection(set(scroller.get_children())))
            if new_sel:
                scroller.selection_set(new_sel)
                scroller.see(scroller.selection())

    def _apply_immediately(self) -> None:
        """Forces the current filter to definitely be re-applied to the list of displayed
        files immediately, without needing to wait long enough after a keystroke. This
        is handy, for instance, when rebuilding the list from scratch.
        """
        self.handle_entry_change(ignore_keystroke_time=True)

    def respond_to_entry_change(self, event: tk.Event) -> None:
        """Handle a keystroke event inside the filter bar. We do this by (a) letting
        existing keybindings put the letter into the box, and (b) scheduling a filter
        event (based on timing specified in the preferences) for the future.
        """
        self.last_keystroke = time.monotonic()
        self.after(5 + pref('filter-delay'), self.handle_entry_change)

    def clear_filter(self, event: tk.Event) -> None:
        """Handle events (e.g., the Esc key) that clear the quick filter list by clearing
        the quick filter.
        """
        self.entry_text.delete(0, 'end')
        self.handle_entry_change(event)

    def change_match_mode(self, *event) -> None:
        self.match_mode.selection_clear()
        self._apply_immediately()

    def make_widgets(self):
        ttk.Label(self, text="Quick filter: ").pack(side=tk.LEFT, expand=tk.NO)

        self.match_mode = gu.WrappedCombobox(self)
        self.match_mode.filter_procs = { 'Exact phrase': self._filter_list_by_exact_phrase,
                                         'All words': self._filter_list_by_every_word,
                                         'Any word': self._filter_list_by_any_word,
                                         'RegEx': self._filter_list_by_regex, }
        self.match_mode['values'] = list(self.match_mode.filter_procs.keys())
        self.match_mode.current(0)
        self.match_mode.state(['readonly'])
        self.match_mode.bind('<<ComboboxSelected>>', self.change_match_mode)
        self.match_mode.pack(side=tk.RIGHT, expand=tk.NO)
        ttk.Label(self, text="Match by: ").pack(side=tk.RIGHT, expand=tk.NO)

        self.entry_text = gu.WrappedEntry(self)
        self.entry_text.pack(side=tk.RIGHT, expand=tk.YES, fill=tk.X)
        self.entry_text.bind('<Key>', func=lambda e: self.respond_to_entry_change(e))
        self.entry_text.bind('<Escape>', func=lambda e: self.after(pref('filter-delay'), self.clear_filter, e))
        self.pack(side=tk.TOP, expand=tk.NO, fill=tk.X)


class VideoScroller(ttk.Frame):
    """A Frame that implements the list of known media known in the currently displayed
    database. It includes references to the Treeview and Scrollbar widgets that it
    initializes.
    """
    def __init__(self, parent=None, *pargs, **kwargs):
        """Create the Frame, then populate it with subordinate widgets."""
        ttk.Frame.__init__(self, parent, *pargs, **kwargs)
        # self.config(height=8, width=60, background="white")       # FIXME!
        self.config(height=8, width=60)
        self.make_widgets()
        self.pack(side=tk.BOTTOM, expand=tk.YES, fill=tk.BOTH)

    def re_sort_list(self, new_sort=None) -> None:
        """Method that re-sorts the VideoList.

        This just delegates the call to the list widget's own method for handling this
        action, and it's always safe to just call the lower-level function directly
        instead. See that docstring for an explanation of the NEW_SORT tuple.
        """
        self.the_list.re_sort_list(new_sort=new_sort)

    def view_media(self, event: tk.Event) -> None:
        """Handle a double click on an item in the Treeview by identifying which media
        file is being double-clicked, then opening it in the configured external editor.
        """
        if not event:
            return

        region = self.the_list.identify("region", event.x, event.y)
        if region == "heading":                 # Double-clicking on a column heading should do nothing but sort twice.
            return
        try:
            gu.view_media(self.master.master.entire_current_selection())
        except (IndexError,):                                   # nothing selected? nothing to do.
            pass

    def make_widgets(self) -> None:
        """Handle widget creation for the VideoScroller. Creates a Treeview and a
        Scrollbar that's linked to it.
        """
        the_list = MainTreeview(self)
        the_list['show'] = 'headings'

        sbar = ttk.Scrollbar(self)
        sbar.config(command=the_list.yview)
        the_list.config(yscrollcommand=sbar.set)
        sbar.pack(side=tk.RIGHT, fill=tk.Y)
        sbar = ttk.Scrollbar(self, orient='horizontal')
        sbar.config(command=the_list.xview)
        the_list.config(xscrollcommand=sbar.set)
        sbar.pack(side=tk.BOTTOM, fill=tk.X)
        the_list.pack(side=tk.LEFT, expand=tk.YES, fill=tk.BOTH)
        the_list.bind('<Double-1>', self.view_media)
        the_list.bind('<Return>', self.view_media)
        self.the_list = the_list

    def do_delete(self) -> None:
        """Pass this on to the embedded widget that handles it.
        """
        self.the_list.handle_delete()

    def empty_list(self) -> None:
        """Empty the underlying Treeview, probably before rebuilding it.
        """
        self.the_list.filter(None)
        self.the_list.filtered = list()
        self.the_list.columns = tuple()
        self.the_list.config(displaycolumns=tuple())
        self.the_list.delete(*self.the_list.get_children())

    def _entry_data(self, which_file: str,
                    which_database: Optional[mh.MetadataStore] = None) -> List[str]:
        """Get the list of items that need to be inserted into the VideoScroller list for
        WHICH_FILE. It looks up the data in  WHICH_DATABASE, which may be omitted; if it
        is omitted, it will be looked up from the root window's 'displayed_database'
        attribute. This takes time, though, so specifying it manually is wise in a time-
        critical operation, such as when rebuilding the entire database.
        """
        if not which_database:
            which_database = self.master.master.displayed_database
        file_data = which_database[which_file]

        ret = [Path(which_file).name, ]
        try:
            ret.append(str(which_database[which_file]['movie_metadata']['length']).strip())
        except(KeyError,):
            ret.append('')
        except(Exception,) as errrr:
            pass

        ret.append(', '.join(which_database.get_tags(Path(which_file))))

        try:  # file last modified time
            ret.append(str(datetime.datetime.fromtimestamp(file_data['file_metadata']['st_mtime'])))
        except Exception as errrr:
            ret.append('')

        try:  # file size
            ret.append(str(file_data['file_metadata']['cache_size']))
        except Exception as errrr:
            ret.append('')

        ret.append(str(Path(which_file).parent) + os.path.sep)  # Add the file location.

        return ret

    def change_item_iid(self, old_iid: str,
                        new_iid: str) -> None:
        """Change the IID for the item with OLD_IID to have the IID NEW_IID.
        VideoDataStore uses the relative-path-qualified file name as the internal ID
        (iid) of each database-entry list item, so if the file name changes (i.e., if
        the file is renamed), the iid also needs to change, because the rest of the
        code assumes that a filename is an iid.

        The problem is that Tkinter Treeviews don't have a way to change the iid that
        they use internally to refer to a row in a Treeview, so what we do instead is
        delete the old row and create a new one that uses NEW_IID instead of OLD_IID.
        Along the way, it actually rebuilds the list item in question, in case any of
        the metadata happens to have changed. It also inserts it into the correct
        position, according to the current sort, in the Treeview; and, if the old row
        was part of the current highlight, the new row will be, too.

        Since VideoDataScroller assumes that the iid is the filename of the file being
        represented, it's REALLY IMPORTANT not to "change" an iid except as part of a
        file-renaming process!
        """
        assert isinstance(old_iid, str)
        assert isinstance(new_iid, str)

        prev_sel = old_iid in self.the_list.selection()

        try:                # we SHOULD be calling this AFTER renaming ...
            prev_vis = bool(self.the_list.bbox(new_iid))    # ... but if we can't find data based on the new name, check the old name too.
        except (KeyError, tk.TclError) as errrr:
            prev_vis = bool(self.the_list.bbox(old_iid))

        try:
            data = list(self._entry_data(new_iid))
        except (KeyError, Exception) as errrr:          #FIXME! More specific!
            data = list(self._entry_data(old_iid))
        data[0] = Path(new_iid).name

        cur_sort = self.the_list.default_sort
        sort_col = self.the_list['columns'].index(cur_sort[0])

        self.the_list.delete(old_iid)
        sort_data = [self.the_list.item(i, 'values')[sort_col].casefold() for i in self.the_list.get_children()]

        # bisect.bisect() doesn't have a REVERSED parameter, so reverse the list if it's currently reverse-sorted.
        if cur_sort[1]:
            sort_data = sort_data[::-1]

        ins_pt = bisect.bisect(sort_data, data[sort_col].casefold())
        if cur_sort[1]:
            ins_pt = len(sort_data) - ins_pt
        self.the_list.insert(parent='', index=ins_pt, iid=new_iid, text=str(new_iid), values=data)

        if prev_sel:
            self.the_list.selection_add(new_iid)
        if prev_vis:
            self.the_list.see(new_iid)

    def rebuild_single_list_item(self, which_file: str,
                                 which_database: Optional[mh.MetadataStore] = None) -> None:
        """Rebuild the display of a single item, representing WHICH_FILE, in the list
        that represents WHICH_DATABASE. If WHICH_DATABASE is None, it is (more slowly)
        computed from the main program window's displayed database.
        """
        self.the_list.item(which_file, text=which_file, values=self._entry_data(which_file, which_database))

    def delete_list_item(self, which_file: Union[str, Path]) -> None:
        """Delete a single entry from the list.
        """
        self.the_list.delete(str(which_file))

    def rebuild_list(self) -> None:
        """There are two similarly-named methods, rebuild_lit() and _rebuild_list().
        Code that just wants the list rebuilt should call no-underscore rebuild_list().
        It (and similarly named methods throughout the class hierarchy) route the call
        up through the Tkinter object hierarchy to a method on the MainWindow class
        that sets the status of the main window's status bar before calling back to
        _rebuild_list(), which rebuilds the list.

        On large databases, rebuilding the list can take a while, so it's important that
        the user have a visual indication of why the application isn't responding.
        """
        self._root().rebuild_list()

    def _rebuild_list(self) -> None:
        """Rebuild the list, based on the contents of the root window's displayed_database
        MetadataStore.

        # FIXME: preserve the current selection.
        """
        self.empty_list()

        columns = list(MainTreeview.columns)
        columns.sort(key=lambda k: pref('column-weights')[k] if k in pref('column-weights') else 0)

        self.the_list.configure(columns=columns)

        display_cols = [c for c in columns if c not in pref('hidden-columns')]
        self.the_list['displaycolumns'] = display_cols

        for col in columns:
            self.the_list.column(col, anchor="w", stretch=True)
            self.the_list.heading(col, text=col, command=lambda _col=col: self.the_list.sort_by_column(_col))

        db = self.master.master.displayed_database
        for key, value in self.master.master.displayed_database.items():
            self.the_list.insert('', 'end', iid=key, text=str(value), values=self._entry_data(key, db))

        self.master.entry_filter._apply_immediately()
        self.re_sort_list()


class VideoList(ttk.Frame):
    """A Frame that handles the interaction between a Treeview and a Scrollbar.
    """
    def __init__(self, parent: ttk.Frame, *pargs, **kwargs):
        """Create the new VideoList, pack it, and create its subordinate widgets.
        """
        ttk.Frame.__init__(self, parent, *pargs, **kwargs)
        self.pack(side=tk.RIGHT, expand=tk.YES, fill=tk.BOTH)
        self.make_widgets()

    def make_widgets(self) -> None:
        """Create a subordinate Frame that handles the data display, and a subordinate
        Frame that allows the display to be filtered.
        """
        self.entry_filter = VideoFilter(self)
        self.scroller = VideoScroller(self)

    def do_view_media(self) -> None:
        """Route a request to view the selected media to the embedded scroller.
        """
        self.scroller.view_media(None)

    def re_sort_list(self, new_sort=None) -> None:
        """Method that re-sorts the VideoList.

        This just delegates the call to the list widget's own method for handling this
        action, and it's always safe to just call the lower-level function directly
        instead. See that docstring for an explanation of the NEW_SORT tuple.
        """
        self.scroller.re_sort_list(new_sort=new_sort)

    def empty_list(self) -> None:
        """Empty the VideoList's data by emptying its underlying Treeview. Called when
        creating a new database, and before loading an existing database.
        """
        self.scroller.empty_list()

    def rebuild_list(self) -> None:
        """Rebuild the list. Just delegates to the specific widget's function.
        """
        self._root().rebuild_list()

    def do_delete(self):
        """Pass this on to the embedded widget that handles it.
        """
        self.scroller.do_delete()


class MainWindow(tk.Tk, gu.BasicWindowMessagingMixIn):
    """A top-level window that displays a MetadataStore object.
    """
    def __init__(self, database_to_display: Optional[Path] = None,
                 *pargs, **kwargs):
        if database_to_display:
            assert isinstance(database_to_display, Path)

        tk.Tk.__init__(self, *pargs, **kwargs)
        self.minsize(150, 100)
        self.wm_geometry(pref('window-geometry'))
        self.displayed_database = None  # Or a references to a MetadataStore.
        self.dirty = False              # True if unsaved changes have been made.
        self.subwindows = {'incremental tag': None, 'tags in database': None, 'database info': None,
                           'files to process': None, 'preferences': None}
        self.set_title()
        self.make_top_level_menu()
        self.status_bar = gu.StatusBar(self)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        self.video_list = VideoList(self)
        self.video_list.scroller.the_list.bind("<Delete>", lambda *e: self.video_list.do_delete())
        self.video_list.pack(side=tk.BOTTOM, expand=tk.YES, fill=tk.BOTH)
        self.protocol("WM_DELETE_WINDOW", self.quit)
        self.scheduler = gu.TaskScheduler(self)
        self.batch_processing_thread = None
        if database_to_display:                     # FIXME! We should be accepting a structured Python object here,
            self._load_file(database_to_display)    # rather than only now reading in a file! Making the CLI file-
        # handling more flexible requires moving file-reading logic earlier to typecheck CLI arguments.

    def _destroy_subwindows(self) -> None:
        """Destroy any sub-windows for the MainWindow, in preparation for opening a new
        file.
        """
        for w in self.subwindows:
            if self.subwindows[w]:
                self.subwindows[w].destroy()
                self.subwindows[w] = None

    def set_window_status(self, what_text: str,
                          immediate: bool = False,
                          then_set_default: bool = False) -> None:
        """Convenience function to set the status in the status bar without having to
        dereference the SELF object to get its STATUS_BAR attribute.
        """
        self.status_bar.set_text(what_text=what_text, immediate=immediate)
        if then_set_default:
            self.set_default_window_status(immediate=False)

    # And now the handlers for app events required by BasicWindowMessagingMixIn
    def EVENT_file_deleted(self, which_file: Path) -> None:
        """Remove the deleted file from the file list.
        """
        assert isinstance(which_file, Path)
        self.video_list.scroller.delete_list_item(str(which_file))

    def EVENT_filename_changed(self, old_name: Path,
                               new_name: Path) -> None:
        assert isinstance(old_name, Path)
        assert isinstance(new_name, Path)

        old_iid = str(utils.relative_to_with_name(self.displayed_database.file_location, old_name))
        new_iid = str(utils.relative_to_with_name(self.displayed_database.file_location, new_name))
        self.video_list.scroller.change_item_iid(old_iid, new_iid)

    def EVENT_file_tags_change(self, which_file: Path) -> None:
        """Rebuild the entry list for WHICH_FILE.
        """
        assert isinstance(which_file, Path)
        self.video_list.scroller.rebuild_single_list_item(which_file, self.displayed_database)

    def EVENT_file_change_on_disk(self, which_file: Path) -> None:
        """Rebuild the entry list for WHICH_FILE.
        """
        assert isinstance(which_file, Path)
        self.video_list.scroller.rebuild_single_list_item(which_file, self.displayed_database)

    def EVENT_file_processing_parameters_change(self, which_file: Path) -> None:
        """Currently, we don't deal with processing parameters in any way.
        """
        pass        # intentionally ignore this event.

    def set_default_window_status(self, immediate=True):
        """Convenience function to set the window's status bar to its default text.
        """
        self.status_bar.set_default_text(immediate=immediate)

    def set_window_status_to_canceled(self, immediate=True, then_set_default=True):
        """Convenience function to set the window's status bar to display the text
        "Canceled."
        """
        self.set_window_status("Canceled.", immediate=immediate, then_set_default=then_set_default)

    def yield_current_selection(self) -> Generator[Path, None, None]:
        """Generator function that yields index-IDs for the currently selected rows in
        SELF's scrolling listbox.
        """
        for ret in self.video_list.scroller.the_list.selection():
            yield Path(ret)

    def entire_current_selection(self) -> List[Path]:
        """Returns a list of all index-IDs for the currently selected rows in a main
        window's scrolling listbox. This is the same as yield_current_selection(), above,
        except that it returns a list of all IDs all at once instead of yielding them one
        by one.
        """
        return list(self.yield_current_selection())

    def re_sort_list(self, new_sort=None) -> None:
        """Method that re-sorts the VideoList. NEW_SORT is a new sort type, as explained
        in the underlying list object's method docstring.

        This just delegates the call to the list widget's own method for handling this
        action, and it's always safe to just call the lower-level function directly
        instead.
        """
        self.video_list.re_sort_list(new_sort=new_sort)

    def rebuild_list(self) -> None:
        """Rebuilds the main Video-displaying list in the window. Just a convenience
        function to make this visible from the level of the main application window:
        it delegates to the lower-level underlying list object.
        """
        self.set_window_status("Rebuilding media list ...", immediate=True, then_set_default=False)
        self.video_list.scroller._rebuild_list()
        self.set_default_window_status(immediate=True)

    def set_title(self) -> None:
        """Set the window title based on document title and whether the current data needs
        to be saved.
        """
        title = "* " if (self.dirty) else ""
        title += ((self.displayed_database.file_location.name + " ﹘ " ) if (self.displayed_database and self.displayed_database.file_location) else "")
        title += "{} ({})".format(utils.__progname__, utils.__version__)
        self.title(title)

    def tarnish(self) -> None:
        """Mark the window's data as having changed in a way that requires saving.
        """
        if not self.dirty:
            self.dirty = True
            self.set_title()

    def untarnish(self) -> None:
        """Mark the window's data as being "clean", in the sense of not needing to be saved.
        """
        if self.dirty:
            self.dirty = False
            self.set_title()

    def update_GUI_prefs(self) -> None:
        """Handle updates to volatile UI preferences, like window position; then save the
        current user preferences to whatever prefs file is appropriate.
        """
        utils.prefs['window-geometry'] = self.wm_geometry()
        utils.prefs.save_preferences()

    def confirm_close(self) -> bool:
        """Confirm that unsaved data should be dumped before a do_close-type operation (e.g.,
        before loading a new file, or creating a new database). Returns True if the
        operation causing the do_close should continue, i.e. if the user agrees to save,
        or chooses to discard changes; it returns False if the user chooses to cancel
        the operation.
        """
        try:
            filename = self.displayed_database.file_location.name or "{untitled file}"
        except (AttributeError,):
            filename = "{untitled file}"
        ans = Dialog(self, title="Discard changes?", bitmap='questhead', default=0,
                     text="Save changes to {} before closing?".format(filename),
                     strings=('Save', 'Discard', 'Cancel'))
        if ans.num == 0:
            self.do_save()
            return True
        elif ans.num == 1:
            self.set_window_status('Changes discarded.', True, True)
            return True
        elif ans.num == 2:
            self.set_window_status_to_canceled(True, True)
            return False

    def quit(self, event=None) -> None:
        """Handle the QUIT event by overriding the superclass's .quit() method to do some
        processing. Checks to see if we need to save. Saves any changed preferences,
        then inherits from the superclass to destroy the application.
        """
        if self.dirty and not self.confirm_close():
            return
        self.update_GUI_prefs()
        try:
            if self.batch_processing_thread is not None:
                self.set_window_status("Waiting for batch processing to finish ...", immediate=True)
                self.batch_processing_thread.join()
        except (AttributeError,):
            pass
        try:
            self.set_window_status("Waiting for save to finish ...", immediate=True)
            self.displayed_database.writer.join()
        except (AttributeError,):           # If displayed_database.writer is None, or becomes None, never mind: we don't need to wait for the writer to finish.
            pass
        tk.Tk.quit(self)

    def do_quit(self, *pargs) -> None:
        """Friendly interface to the Tkinter .quit() method for nomenclatural consistency.
        """
        self.quit(*pargs)

    def open_file_info_window(self, which_file: Path) -> None:
        """Open a FileInfoWindow displaying information about WHICH_FILE. Unless one
        already exists, in which case just have the user's window manager lift it up
        to the top.
        """
        assert isinstance(which_file, Path)
        which_file = utils.relative_to_with_name(self.displayed_database.file_location, which_file)

        if which_file not in self.displayed_database:
            self.displayed_database.add_file_to_database(which_file)

        if which_file in self._root().subwindows:
            self._root().subwindows[which_file].lift()
        else:
            self.subwindows[which_file] = FileInfoWindow(which_file=which_file, parent_window=self,
                                                         which_database=self.displayed_database)

    def _copy_multi_file_data(self, single_file_data_generator: Callable[[Union[Path, str]], str],
                              multi_file_data_generator: Callable[[Iterable[Union[Path, str]]], str]) -> None:
        """Copies various types of data about files to the clipboard. This is a wrapper
        function that handles the general logic for this case so there don't need to be
        a bunch of ten-line functions where a one- or two-line function will do.

        SINGLE_FILE_DATA_GENERATOR is a function that takes a single filename, as
        reported by the database, and returns a string that constitutes the data that
        should be copied to the clipboard. MULTI_FILE_DATA_GENERATOR does the same, but
        must operate on an iterable of filenames. Both must accept filenames as either
        str or Path -- this is not currently necessary, but may be required by future
        changes.

        COPY_MULTI_FILE_DATA is arguably a misnomer: it can also copy data for a single
        file. The name is long enough already that it's worth avoiding making it longer,
        though.
        """
        sel = self.entire_current_selection()
        if len(sel) == 0:
            self.set_window_status("Nothing to copy: no files selected!", True, True)
            return
        elif len(sel) == 1:
            data = single_file_data_generator(sel[0])
        else:
            data = multi_file_data_generator(sel)
        gu.text_to_clipboard(self, data)
        self.set_window_status("Data copied.", True, True)

    def do_copy_name(self) -> None:
        """Copy the name(s) of any selected files to the clipboard.
        """
        self._copy_multi_file_data(lambda d: d.name,
                                   lambda d: pprint.pformat([f.name for f in d], compact=True))

    def do_copy_name_and_path(self) -> None:
        """Copy the name(s) of any selected files to the clipboard, including the fully-
        qualified canonical paths to those names.
        """
        self._copy_multi_file_data(lambda d: str(d.resolve()),
                                   lambda d: pprint.pformat([str(f.resolve()) for f in d], compact=True))

    def do_copy_tags_as_quoted_string(self) -> None:
        """Copy the tags associated with the selected file(s) to the clipboard. If a single
        file is selected, the tags are copied as a shell-quoted string. If multiple
        files are selected, what is copied is a JSON-encoded dictionary mapping
        filenames to shell-quoted strings representing the tags for those files.
        """
        self._copy_multi_file_data(lambda d: shlex.join(self.displayed_database.get_tags(d)),
                                   lambda d: utils.jsonify({str(f): shlex.join(self.displayed_database.get_tags(f)) for f in d}))

    def do_copy_JSON_data(self) -> None:
        """Copy the full data stored about any selected files in the database to the
        clipboard, in JSON format for easy parsing by other applications.
        """
        self._copy_multi_file_data(lambda d: utils.jsonify(dict(self.displayed_database[d])),
                                   lambda d: utils.jsonify({str(f): self.displayed_database[f] for f in d}))

    @gu.trap_and_report_errors
    def do_new(self, event = None) -> None:
        """Handle the File/New command by closing the current document (saving first if
        necessary), emptying the displayed list, and resetting file-based information
        about the current save file.
        """
        if self.dirty and not self.confirm_close():        # Unsaved data? check with user before proceeding!
            return
        loc = filedialog.askdirectory(title="Directory to save metadata in", parent=self)
        if not loc:
            return
        self.displayed_database = mh.MetadataStore(file_location=Path(loc), ignore_existing_and_overwrite=True)
        options = gu.get_data_from_user({
            'Search subdirectories': {'kind': bool, 'validator': None, 'initial': False},
            'Include video files': {'kind': bool, 'validator': None, 'initial': True},
            'Include audio files': {'kind': bool, 'validator': None, 'initial': False},
            'Include other files': {'kind': bool, 'validator': None, 'initial': False},},
            window_title="Add files to new database")
        if options:
            recurse = options['Search subdirectories']
            self.displayed_database.settings['include video'] = options['Include video files']
            self.displayed_database.settings['include audio'] = options['Include audio files']
            self.displayed_database.settings['include others'] = options['Include other files']
            self.displayed_database.populate_all_data(Path(loc), recurse=recurse,
                                                      include_video_files=self.displayed_database.settings['include video'],
                                                      include_audio_files=self.displayed_database.settings['include audio'],
                                                      include_other_files=self.displayed_database.settings['include others'])
            self.displayed_database.write_data()
        self.rebuild_list()
        self.set_title()
        self.untarnish()
        self.set_window_status('New empty file created.', True, False)

    def say_save_finished(self) -> None:
        """Convenience function to post the phrase "Saved." to the status bar. Used as a
        completion function passed to MetadataStore.write_data().
        """
        self.scheduler.queue_task(self.set_window_status, what_text='Saved.', immediate=True, then_set_default=True)

    @gu.trap_and_report_errors
    def do_save(self, event=None) -> None:
        """Handle the File/Save command (and other pathways that do the same thing) by
        writing the database to disk. Unlike very early versions, this pushes the
        actual data-writing operation to another thread so the main application thread
        can remain responsive.
        """
        if not self.displayed_database:
            self._save_as()           # We'll wind up back here after the file dialog ...
            return                    # ... so by the time that call returns, we will have already saved.
        try:
            self.set_window_status("Saving ...", immediate=True)
            self.displayed_database.write_data(completion_notification_func=self.say_save_finished)
            self.untarnish()
            self.update_GUI_prefs()
        except (Exception,) as errrr:
            gu.error_message_box("Unable to save file!", errrr)

    def _save_as(self) -> None:
        """Handle the File/Save As command by asking the user where to save the
        currently displayed data, setting the relevant attributes in the object's
        instance to point to data-storage parameters, then issuing a do_save() call.

        Note that there is currently no GUI interface directly to this function: there
        should be no direct File/Save As ... command, because moving the MetadataStore
        to a new location requires a full File / Move ... operation.
        """
        filename = filedialog.asksaveasfilename(parent=self)
        if filename:
            self.displayed_database.file_location = Path(filename)
            self.dirty = True
            self.do_save()
            self.set_title()
        else:
            self.set_window_status_to_canceled(True, True)

    @gu.trap_and_report_errors
    def do_open(self, *event) -> None:
        """Handle the File/Open command by choosing a new file and opening it.
        """
        if self.dirty and not self.confirm_close():
            return                                  # Unsaved data? check with user first to see if we want to proceed!
        filename = filedialog.askopenfilename(parent=self)
        if filename:
            self._destroy_subwindows()              # Destroy any existing subwindows for the previous document.
            self._load_file(Path(filename))

    def _load_file(self, which_file: Path) -> None:
        """Load WHICH_FILE into the main window and rebuild the main window list.
        """
        assert isinstance(which_file, Path)
        try:
            self.set_window_status(f"Opening {which_file.name} ...", immediate=True)
            old_size = self.wm_geometry()
            self.video_list.empty_list()
            self.video_list.entry_filter.entry_text.delete(0, 'end')
            self.displayed_database = mh.MetadataStore(file_location=which_file)
            self.rebuild_list()
            self.wm_geometry(old_size)
            self.untarnish()
            self.set_window_status(f'File opened. {len(self.displayed_database)} media files in this database.',
                                   immediate=True, then_set_default=True)
            self.set_title()
        except (Exception,) as errrr:
            self.set_window_status('Unable to open file.', True, True)
            gu.error_message_box("Unable to open file!", errrr)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_revert(self) -> None:
        """Handle the Revert command."""
        if gu.confirm_prompt("Discard all changes and revert to saved version?", parent=self):
            self._load_file(self.displayed_database.file_location)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_move_database(self) -> None:
        """Relocate the database to a new location, adjusting the internal references
        to external files to match their new relative location.
        """
        new_path = filedialog.asksaveasfilename(parent=self)
        if new_path:
            self.displayed_database.move_database(new_location=Path(new_path))
            self.rebuild_list()
        else:
            self.set_window_status_to_canceled(True, True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_recontainerize_deprecated(self) -> None:
        """Schedule recontainerization of all files in "deprecated" formats, a decision
        made by looking at the 'deprecated_containers' prefs key.
        """
        data = gu.get_data_from_user({'Re-containerize even if size increases': {'kind': bool, 'initial': True, 'validator': None}})
        if data:
            self.set_window_status("Scheduling re-containerization of videos in deprecated formats ...", True, False)
            gu.redirect_prints_to_status_bar(self.status_bar, True, mh.schedule_deprecated_recontainerizing,
                                             self.displayed_database, data['Re-containerize even if size increases'],
                                             add_callback=lambda f: gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', f))
            self.set_default_window_status(False)
        else:
            self.set_window_status_to_canceled(True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.TextBoxRedirector
    def do_schedule_large_downsizing(self) -> None:
        """Schedule resizing of known videos that exceed the prefs-configured maximum
        size.
        """
        data = gu.get_data_from_user({
            'maximum width': {'kind': int,
                              'validator': gu.positive_integer_validator_func,
                              'initial': pref('max_video_width')},
            'maximum height': {'kind': int,
                               'validator': gu.positive_integer_validator_func,
                               'initial': pref('max_video_height')},
            "even if size goes up": {'kind': bool,
                                     'validator': None,
                                     'initial': True},
            "even if already recompressed": {'kind': bool,
                                             'validator': None,
                                             'initial': False},
            "": {'kind': 'text', 'validator': None,
                 'initial': 'Videos larger in either dimension will be resized to fit within the specified size'},
        })
        if data:
            mh.schedule_large_downsizing(which_store=self.displayed_database, max_width=data['maximum width'],
                                         max_height=data['maximum height'],
                                         even_if_size_increase=data['even if size goes up'],
                                         add_callback=lambda p: gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', p))
        else:
            self.set_window_status_to_canceled(True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.TextBoxRedirector
    def do_schedule_hi_bitrate_downsizing(self) -> None:
        """Schedule re-encoding of "high bitrate" videos, a determination made based on
        the Kush-gauge characteristics defined in the preferences.
        """
        data = gu.get_data_from_user({"even if size goes up": {'kind': bool, 'validator': None, 'initial': False}})
        if data:
            mh.schedule_hi_bitrate_downsizing(self.displayed_database, data['even if size goes up'],
                                              add_callback=lambda p: gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', p,
                                                                                                             exception_windows=(self,)))
        else:
            self.set_window_status_to_canceled(True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.TextBoxRedirector
    def do_schedule_spurious_stream_elimination(self) -> None:
        """Find videos with more streams than expected and check with the user to see which
        streams to keep when the next processing run happens.
        """
        mh.schedule_spurious_stream_elimination(self.displayed_database)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_incremental_tag(self) -> None:
        """Display the Incremental Tagging window: create one if there isn't yet one, or
        bring the existing one to the top, if one does already exist.
        """
        if self.subwindows['incremental tag']:
            self.set_window_status("Already engaged in incremental tagging!", True, True)
            self.subwindows['incremental tag'].lift()
        else:
            files_to_tag = gu.get_incremental_tag_mode(self.displayed_database)
            if not files_to_tag:
                return
            pruned_files = [f for f in files_to_tag if ('incrementally_tagged' not in self.displayed_database[f]) or (not self.displayed_database[f]['incrementally_tagged'])]
            if not pruned_files:
                gu.error_message_box('There are no files that need to be incrementally tagged in this database!', None)
                return
            w = MultiFileTaggingWindow(files_to_tag=pruned_files,
                                       database_to_modify=self.displayed_database,
                                       num_already_tagged_files=(len(files_to_tag) - len(pruned_files)),
                                       parent_window=self,
                                       preferred_files=self.entire_current_selection())
            self.subwindows['incremental tag'] = w

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def display_tags_window(self) -> None:
        """Display the "tags in database" window, creating a new one if it doesn't exist,
        or lifting it to the top of the window list if it does.
        """
        if self.subwindows['tags in database']:
            self.subwindows['tags in database'].lift()
        else:
            self.set_window_status("Gathering tags ...", True)
            self.subwindows['tags in database'] = TagsInDatabaseWindow(self.displayed_database, self)
            self.status_bar.queue_default_text()

    def do_mark_all_inc_tagged(self) -> None:
        """Mark all files in the database as incrementally tagged.
        """
        if not gu.confirm_prompt("Really mark all files as having been incrementally tagged?", parent=self):
            self.set_window_status_to_canceled(immediate=True, then_set_default=True)
            return
        self.set_window_status('Marking all files as incrementally tagged ...', immediate=True)
        for i, f in enumerate(self.displayed_database, start=1):
            if i % 100 == 0:
                self.set_window_status(f"Marked {i} files incrementally tagged", immediate = True)
            self.displayed_database[f]['incrementally_tagged'] = True
        self.set_window_status("Marked all files as incrementally tagged!", immediate=True)
        self.do_save()

    def do_mark_all_not_inc_tagged(self) -> None:
        """Mark all files in the database as not incrementally tagged.
        """
        if not gu.confirm_prompt("Really mark all files as not being incrementally tagged?", parent=self):
            self.set_window_status_to_canceled(immediate=True, then_set_default=True)
            return
        self.set_window_status('Marking all files as not incrementally tagged ...', immediate=True)
        for i, f in enumerate(self.displayed_database, start=1):
            if i % 100 == 0:
                self.set_window_status(f"Marked {i} files not incrementally tagged", immediate=True)
            self.displayed_database[f]['incrementally_tagged'] = False
        self.set_window_status("Marked all files as not incrementally tagged!", immediate=True)
        self.do_save()

    def do_mark_any_tagged_as_inc_tagged(self) -> None:
        """Mark every file in the database that has any tags at all as being incrementally
        tagged.
        """
        if not gu.confirm_prompt("Really mark all tagged files as having already been incrementally tagged?", parent=self):
            self.set_window_status_to_canceled(immediate=True, then_set_default=True)
            return
        self.set_window_status("Marking all files with tags as incrementally tagged", immediate=True)
        previously_marked = len([f for f in self.displayed_database if (('incrementally_tagged' in self.displayed_database[f]) and self.displayed_database[f]['incrementally_tagged'])])
        for f in self.displayed_database:
            if self.displayed_database.get_tags(f):
                self.displayed_database[f]['incrementally_tagged'] = True
        now_marked = len([f for f in self.displayed_database if (('incrementally_tagged' in self.displayed_database[f]) and self.displayed_database[f]['incrementally_tagged'])])
        self.set_window_status(f'Marked {now_marked - previously_marked} as incrementally tagged.', immediate=True)
        self.do_save()

    def do_mark_untagged_as_not_inc_tagged(self) -> None:
        """Mark every file in the database that has no tags as being not incrementally
        tagged. Probably not particularly useful, since it's generally impossible to
        mark a file "incrementally tagged" without assigning tags to it, but it's
        possible to remove tags from a file without changing its "incrementally tagged"
        status, so may come in handy occasionally.
        """
        if not gu.confirm_prompt("Really mark all untagged files as not being incrementally tagged?", parent=self):
            self.set_window_status_to_canceled(immediate=True, then_set_default=True)
            return
        self.set_window_status("Marking all files without tags as not incrementally tagged ...", immediate=True)
        previously_marked = len([f for f in self.displayed_database if (('incrementally_tagged' in self.displayed_database[f]) and self.displayed_database[f]['incrementally_tagged'])])
        for f in self.displayed_database:
            if not self.displayed_database.get_tags(f):
                self.displayed_database[f]['incrementally_tagged'] = False
        now_marked = len([f for f in self.displayed_database if (('incrementally_tagged' in self.displayed_database[f]) and self.displayed_database[f]['incrementally_tagged'])])
        self.set_window_status(f'Marked {previously_marked - now_marked} as not incrementally tagged.', immediate=True)
        self.do_save()

    def _get_copy_params(self, include_copy_symlinks_option: bool = True) -> dict:
        """Utility function for the next few methods: get the copy-or-symlink-to parameters
        and return them to the calling method.
        """
        data_needed={
            'Destination': {'kind': "pathdir", 'validator': gu.directory_exists_validator, 'initial': None, },
            '': {'kind': 'text', 'validator': None, 'initial': 'Relative positions of files will be lost in copying.'},
            'Only files with these tags': {'kind': gu.FileTaggerPane, 'validator': None, 'initial': None},
            'Skip files with these tags': {'kind': gu.FileTaggerPane, 'validator': None, 'initial': None},
            'Copy symlinks as symlinks (not files)': {'kind': bool, 'validator': None, 'initial': False},
            'Infer tags from file names': {'kind': bool, 'validator': None, 'initial': False},
        }
        if not include_copy_symlinks_option:
            del data_needed['Copy symlinks as symlinks (not files)']
        return gu.get_data_from_user(data_needed, window_title="Files to copy?")

    def _do_copy_or_whatever(self, which_files: List[Union[str, Path]],
                             new_dest: Path,
                             copy_func: Callable[[Path, Path], None],
                             action_name: str) -> None:
        """Selectively copy, or symlink or whatever, files to/in another location.

        WHICH_FILES is a list of files to be copied. NEW_DEST is the directory into
        which the files are to be copied. COPY_FUNC is the function that does the actual
        copying or whatever. COPY_FUNC is a function that takes two arguments, src
        and dest, and does the actual copying or whatever from src to dest. ACTION_NAME
        is a verb in the present participle that describes, in English, what action is
        being taken.
        """
        assert isinstance(new_dest, Path)

        self.set_window_status(f"{len(which_files)} files found. {action_name} files ...", immediate=True)
        try:
            for f in which_files:
                new_loc = new_dest / Path(f).name
                skip = False

                while (not skip) and new_loc.exists():
                    new_loc = filedialog.asksaveasfilename(initialdir=new_dest, parent=self,
                                                           initialfile=str(new_loc.name),
                                                           title=f"{f.name} already exists. New name?")
                    if new_loc:
                        new_loc = Path(new_loc)
                    else:
                        if Dialog(self, title="Skip or cancel?", bitmap='questhead', default=0,
                                  text="Skip just this file, or cancel the whole process",
                                  strings=('Skip this file', 'Cancel the process')) == 0:
                            skip = True     # ensure we skip this file when loop ends
                            continue
                        else:
                            return
                if not skip:
                    copy_func(f, new_loc)
        finally:
            self.set_window_status(f'{action_name} finished', immediate=True, then_set_default=True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.status_bar_announce_bracket('Gathering files ...')
    def do_selective_copy(self) -> None:
        """Selectively copy files to another location. This collapses any directory
        structure that might exist amongst the relative files. If any files already exist
        with the same names in the destination directory, the user can rename the files to
        be copied, skip the files, or cancel the process.

        In some cases, esoteric file metadata is not copied, in the standard way of things
        that Python's shutil.copy2 routine can't copy, especially under Windows.
        """
        data = self._get_copy_params(True)
        if data:
            which_files = list(self.displayed_database.complex_video_select_by_tags(data['Only files with these tags'],
                                                                                    data['Skip files with these tags'],
                                                                                    data['Infer tags from file names']))
            self._do_copy_or_whatever(which_files, data['Destination'], action_name="Copying",
                                      copy_func=lambda src, dest: shutil.copy2(str(src), str(dest), follow_symlinks=not data['Copy symlinks as symlinks (not files)']))
        else:
            self.scheduler.queue_task(self.set_window_status_to_canceled, immediate=True)

    @gu.only_if_DB_loaded
    @gu.not_under_windows('Microsoft Windows does not support symbolic links.')
    @gu.trap_and_report_errors
    @gu.status_bar_announce_bracket('Gathering files ...')
    def do_create_selected_symlinks(self) -> None:
        """Create symlinks to selected files in another location.
        """
        data = self._get_copy_params(False)
        if data:
            which_files = list(self.displayed_database.complex_video_select_by_tags(data['Only files with these tags'],
                                                                                    data['Skip files with these tags'],
                                                                                    data['Infer tags from file names']))
            self._do_copy_or_whatever(which_files, data['Destination'], action_name="Linking",
                                      copy_func=lambda src, dest: dest.symlink_to(src))
        else:
            self.scheduler.queue_task(self.set_window_status_to_canceled, immediate=True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.status_bar_announce_bracket("Gathering files ...")
    def do_create_windows_batch_file(self) -> None:
        """Create a Windows batch script to handle copying selected files under Windows.
        """
        data = self._get_copy_params(False)
        if data:
            which_files = list(self.displayed_database.complex_video_select_by_tags(data['Only files with these tags'],
                                                                                    data['Skip files with these tags'],
                                                                                    data['Infer tags from file names']))
            batch_file_name = filedialog.asksaveasfilename(initialfile='script.bat', title="Save batch file as ...", parent=self)
            if not batch_file_name:
                self.set_window_status_to_canceled(immediate=True, then_set_default=True)
                return
            destination = str(data['Destination'].resolve()).strip()
            if not destination.endswith(os.path.sep):
                destination += os.path.sep
            with io.open(batch_file_name, mode='wt', encoding='utf-8', newline='\r\n') as batch_file:      # use Windows line endings, regardless of current OS
                batch_file.write('@ECHO OFF\r\n\r\n')
                batch_file.writelines([f'copy {shlex.quote(str(Path(f).resolve()))} {shlex.quote(destination)}\r\n' for f in which_files])
                batch_file.write('\r\n\r\nECHO "Copying finished!')
            self.scheduler.queue_task(self.set_window_status, 'Windows batch file created!', immediate=True,
                                      then_set_default=True)
        else:
            self.scheduler.queue_task(self.set_window_status_to_canceled, immediate=True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.status_bar_announce_bracket("Gathering files ...")
    def do_create_sh_script(self) -> None:
        """Get a set of parameters for selective by-tag copying, as in the previous few
        methods, and then, instead of copying, create a .sh script that will do the
        copying. Unlike the Windows version, this is unlikely to be particularly useful:
        the Windows version is occasionally useful because Windows system utilities can
        copy esoteric data that Python cannot. This is much less a problem under POSIX-
        type systems because they are typically designed from the ground up to be open
        to the user and programmable.

        But it's provided anyway in case there are obscure situations in which this
        generalization does not hold.
        """
        data = self._get_copy_params(False)
        if data:
            which_files = list(self.displayed_database.complex_video_select_by_tags(data['Only files with these tags'],
                                                                                    data['Skip files with these tags'],
                                                                                    data['Infer tags from file names']))
            batch_file_name = filedialog.asksaveasfilename(initialfile='script.sh', title="Save copying script as ...", parent=self)
            if not batch_file_name:
                self.scheduler.queue_task(self.set_window_status_to_canceled, immediate=True, then_set_default=True)
                return
            destination = str(data['Destination'].resolve()).strip()
            if not destination.endswith(os.path.sep):
                destination += os.path.sep
            with open(batch_file_name, mode='wt', encoding='utf-8') as batch_file:
                batch_file.write('#!/bin/sh\n\n')
                batch_file.writelines([f'cp {shlex.quote(str(Path(f).resolve()))} {shlex.quote(destination)}\n' for f in which_files])
                batch_file.write('\n\necho "Copying finished!')
        else:
            self.scheduler.queue_task(self.set_window_status_to_canceled, immediate=True, then_set_default=True)

        # Now make it world-executable.
        os.chmod(batch_file_name, os.stat(batch_file_name).st_mode | 0o111)
        self.scheduler.queue_task(self.set_window_status, "Script created!", immediate=True, then_set_default=True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_clear_processing_queue(self) -> None:
        """Clear the processing queue, so that we no longer have any plans to process any
        videos.
        """
        previously_scheduled_to_process = self.displayed_database._videos_to_process()
        if gu.confirm_prompt("Are you sure you want to empty the processing queue and forget all plans to reprocess videos?", "Really Empty Queue?", parent=self):
            self.displayed_database.empty_processing_queue(confirm=True)
            self.set_window_status("Processing queue emptied.", True, True)
        for f in previously_scheduled_to_process:
            gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', f,
                                                  exception_windows=(self,))

    def _video_processing_update(self, num_items: int,
                                 which_file: Union[str, Path]) -> None:
        """Handle the intermittent requests to update the status of the overall process.
        We handle this by doing two things: broadcasting the fact that a file has
        changed on disk to every window that listens for file-related events; and by
        running update_idletasks() to encourage the GUI to update.

        This calls Tkinter code directly and indirectly, so it's important that code
        that might be running in a thread other than the thread that started Tkinter
        not call this function directly! Instead, add it to the global scheduler item
        at self.scheduler with self.scheduler.queue_task().
        """
        # Intentionally refrain from excluding SELF from the message broadcast: we want to trigger that processing.
        gu.BasicWindowMessagingMixIn.dispatch('EVENT_file_change_on_disk', which_file=which_file)
        # FIXME: eventually, we'll want to update a progress bar here, no?
        self.update_idletasks()

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.status_bar_announce_bracket('Analyzing database ...')
    def show_processing_queue(self) -> None:
        if self.subwindows['files to process']:
            self.subwindows['files to process'].lift()
        else:
            self.subwindows['files to process'] = ProcessingQueueWindow(database_to_display=self.displayed_database,
                                                                        parent_window=self)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.status_bar_announce_bracket("Processing queued videos ...")
    def do_process_videos(self) -> None:
        """Go ahead and start the video-processing process.
        """
        old_stdout, old_stderr = sys.stdout, sys.stderr

        try:
            batch_win = gu.BatchProcessingProgressWindow(self)
            batch_win.lift()
            batch_win.focus_set()
            batch_win.update_idletasks()
            sys.stdout = batch_win.redirector
            sys.stderr = sys.stdout
            mh.process_videos_in_separate_thread(self, batch_win, setup_proc=batch_win.set_cancel_func,
                                                 teardown_proc=batch_win.enable_OK_button,
                                                 update_proc=lambda *a, **kwa: self.scheduler.queue_task(self._video_processing_update, *a, **kwa))
        finally:
            sys.stdout, sys.stderr = old_stdout, old_stderr
            self.rebuild_list()     # FIXME: ultimately, it would be better to update info during processing
            if ('files to process' in self.subwindows) and (self.subwindows['files to process']):
                self.subwindows['files to process'].rebuild_processing_list()

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_scan_for_new_files(self) -> None:
        """Go ahead and scan known directories to see if new files have appeared. Also
        remove any files in the database that are beneath any ignore directories.
        """
        oldlen = len(self.displayed_database)
        gu.redirect_prints_to_status_bar(self.status_bar, False, self.displayed_database.scan_for_new_files)
        self.rebuild_list()     # FIXME: really, we should add files one by one as they are found.
        self.set_window_status(f"Added {len(self.displayed_database) - oldlen} files!", True, True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.status_bar_announce_bracket("Pruning missing files from database ...")
    @gu.TextBoxRedirector
    def do_prune_missing_files(self) -> None:
        """Go ahead and prune files that have disappeared from the database. Also remove
        files in the database that are beneath any ignore directories.
        """
        oldlen = len(self.displayed_database)
        self.displayed_database.prune_missing_files()
        self.rebuild_list()     # FIXME: we should, rather, delete eliminated files as they are identified.
        self.scheduler.queue_task(self.set_window_status, f"Pruned {oldlen - len(self.displayed_database)} entries!",
                                  immediate=True, then_set_default=True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.TextBoxRedirector
    def do_force_update_file_status(self) -> None:
        """Force all the data in the database to match what's on disk in the same-named
        files, except for the file mtime, which is forced to match the file mtime that's
        already stored in the database.

        This is useful in a processing chain that goes like this:

        1. Update database so information is current, using File/Re-Scan ... and
           File/Prune ...
        2. Process files using some other application, which alters their sizes and mtimes.
        3. Use this method (File/Force-update ...) to update the database's stored file
           sizes (and any other relevant data), and to update the file's mtime on disk
           to match what's in the database.

        Crucial to the workflow above is that filenames must not change in step 2, nor
        be changed at any other point, ever, outside the database application itself.
        """
        if not gu.confirm_prompt("Are you SURE you want to force-update the database to match the files as they exist on disk? (Read the manual to see what you're getting into before doing this.)", parent=self):
            self.set_window_status_to_canceled(True, True)
            return
        self.set_window_status("Force-updating database ...", True)
        db = self.displayed_database
        for i, f in enumerate(db):
            try:
                old_mtime = db[f]['file_metadata']['st_mtime']
                db.add_file_to_database(Path(f))
                os.utime(f, times=(os.stat(f).st_atime, old_mtime))
            except Exception as errrr:
                print(f"Can't operate on {Path(f).name}: the system said: {errrr}")
            if ((i + 1) % 1000) == 0:
                self.set_window_status(f"Updated {i+1} entries.", True)
        self.rebuild_list()
        self.set_window_status("Finished!", True, False)
        self.do_save()

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_edit_ignore_directories(self) -> None:
        """View the list of "directories to ignore" for this database.
        """
        data = gu.get_data_from_user(data_needed={'Directories':
                                                      {'kind': gu.EditableListPane,
                                                       'validator': None,
                                                       'initial': list(self.displayed_database.settings['skipped_dirs']),
                                                       'addfunc': filedialog.askdirectory}
                                                  },
                                     window_title="Add/Remove Ignore Directories")
        if data:
            self.displayed_database.settings['skipped_dirs'] = data['Directories']
            self.displayed_database.write_data()

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_specify_holding_directory(self) -> None:
        """Specify a "holding directory," the directory from which files are moved.
        """
        dir = filedialog.askdirectory(title="Directory to move files from", parent=self)
        if dir:
            dir = utils.relative_to(self.displayed_database.file_location.resolve(), Path(dir).resolve())
            self.displayed_database.settings['holding directory'] = str(dir)
            self.set_window_status(f"Set holding directory for imported files to {dir}", True, True)
        else:
            self.set_window_status_to_canceled(True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_forget_holding_directory(self) -> None:
        """Forget the already-specified 'holding directory,' if there is one.
        """
        if not self.displayed_database.settings['holding directory']:
            self.set_window_status('No holding directory set! Nothing to forget ...', True, True)
        elif gu.confirm_prompt(f"Forget existing holding directory {self.displayed_database.settings['holding directory']}?", parent=self):
            self.displayed_database.settings['holding directory'] = None
            self.set_window_status("Forgot database's holding directory!", True, True)
        else:
            self.set_window_status_to_canceled(True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_import_strip_phrases_from_file(self) -> None:
        """Import a list of strip phrases from a text file. The text file must be a list of
        phrases to add to the "strip phrases" list for the database, one per line.
        Leading and trailing whitespace are stripped from the strip phrases before
        they're added to the database list.

        It's just a plain-text list of strip phrases, not regexes or anything else
        fancy. For now, anyway.         # FIXME
        """
        which_file = filedialog.askopenfilename(title="File to import strip phrases from", parent=self)
        if which_file:
            with open(Path(which_file), 'rt') as strips_file:
                strips = [l.strip() for l in strips_file.readlines() if (l.strip()) and not (l.strip().startswith('#'))]
                for s in sorted(strips, key=str.casefold):
                    self.displayed_database.add_strip_phrase(s, suppress_write=True)
            self.set_window_status(f'Added {len(strips)} strip phrases to database.', True, True)
            self.displayed_database.write_data()
        else:
            self.set_window_status_to_canceled(True, True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_edit_strip_phrases(self) -> None:
        """Add, view (and, optionally, remove) the strip phrases that are associated with the
        current database.
        """
        data = gu.get_data_from_user(data_needed={'Phrases':
                                                      {'kind': gu.EditableListPane,
                                                       'validator': None,
                                                       'initial': list(self.displayed_database.settings['strip phrases']),
                                                       'addfunc': lambda: simpledialog.askstring(title="Add phrase", prompt="Enter new phrase: ")}
                                                  },
                                     window_title="Add/Remove Phrases to Strip")
        if data:
            self.displayed_database.settings['strip phrases'] = sorted(data['Phrases'])
            self.displayed_database.write_data()

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_move_files_from_holding_directory(self) -> None:
        """Move all files (of appropriate type) from the designated holding directory into
        a directory specified by the user, and track them in the current database.
        """
        if not self.displayed_database.settings['holding directory']:
            if not gu.ask_yes_or_no('No holding directory is specified! Choose one now?', title='Specify Holding Directory?', parent=self):
                self.set_window_status('Importing files from holding directory canceled.', True, True)
            self.do_specify_holding_directory()
            if not self.displayed_database.settings['holding directory']:
                self.set_window_status('Importing files from holding directory canceled.', True, True)
        data = gu.get_data_from_user(
            {
                'Directory to move files to': {'kind': 'pathdir', 'validator': gu.directory_exists_validator},
                'Auto-generate new filename': {'kind': bool, 'validator': None, 'initial': True},
                'Remove strip phrases from file names': {'kind': bool, 'validator': None, 'initial': True},
                'Manually approve file names during move': {'kind': list, 'validator': None,
                                                            'initial': ['All', 'None', 'Conflicts only']},
                'Include video files': {'kind': bool, 'validator': None, 'initial': self.displayed_database.settings['include video']},
                'Include audio files': {'kind': bool, 'validator': None, 'initial': self.displayed_database.settings['include audio']},
                'Include other files': {'kind': bool, 'validator': None, 'initial': self.displayed_database.settings['include others']},
                'Incrementally tag files after moving': {'kind': bool, 'validator': None, 'initial': True},
            })
        if not data:
            self.set_window_status_to_canceled(True)
            return

        tracking_settings_modified = False
        for dialog_key, settings_key, textual_desc in (('Include video files', 'include video', 'video'),
                                                       ('Include audio files', 'include audio', 'audio'),
                                                       ('Include other files', 'include others',
                                                        'non-audio, non-video files')):
            if data[dialog_key] and not self.displayed_database.settings[settings_key]:
                if gu.ask_yes_or_no(f"You checked '{dialog_key}', but this database is not currently tracking {textual_desc} files. Do you want to start tracking {textual_desc} files? (Answering 'no' will skip this time, too.)", title="Track New Files?", parent=self):
                    tracking_settings_modified, self.displayed_database.settings[settings_key] = True, True
                    self.set_window_status(f'Database is now tracking {textual_desc} files.', True, True)
        if tracking_settings_modified:
            self.set_window_status('Scanning for files of newly specified types.', True, False)
            self.do_scan_for_new_files()
            self.status_bar.queue_default_text()

        dir_to_move_files_to = Path(data['Directory to move files to'])
        files_to_move = list()
        for f in Path(self.displayed_database.settings['holding directory']).glob('*'):
            if f.suffix.lower() in pref('known_video_types') and data['Include video files']:
                files_to_move.append(f)
            elif f.suffix.lower() in pref('known_audio_types') and data['Include audio files']:
                files_to_move.append(f)
            elif data['Include other files']:
                files_to_move.append(f)
        if not files_to_move:
            self.set_window_status('No files to move!', True, True)

        phrases = self.displayed_database.settings['strip phrases'] if data['Remove strip phrases from file names'] else None
        if data['Manually approve file names during move'] == 'All':
            proc = gu.confirm_each_file_renaming_proc
        elif data['Manually approve file names during move'] == 'Conflicts only':
            proc = gu.confirm_before_overwriting_renaming_proc
        elif data['Manually approve file names during move'] == 'None':
            proc = None
        else:
            raise RuntimeError("Somehow got an invalid value for the 'Manually approve file names during move' option!")
        moved_files = mh.move_files_from_holding_dir(files_to_move=files_to_move,
                                                     dir_to_move_files_to=dir_to_move_files_to,
                                                     which_database=self.displayed_database,
                                                     strip_phrases=phrases,
                                                     auto_rename=data['Auto-generate new filename'],
                                                     renaming_proc=proc,
                                                     parent_window=self)

        if moved_files and data['Incrementally tag files after moving']:
            if self.subwindows['incremental tag']:
                if not gu.confirm_prompt("Tagging the imported files will end the incremental tagging operation "
                                         "already in progress. Do you want to do that?",
                                         parent=self):
                    return
                self.subwindows['incremental tag'].done_tagging()
            self.subwindows['incremental tag'] = MultiFileTaggingWindow(files_to_tag=moved_files,
                                                                        database_to_modify=self.displayed_database,
                                                                        num_already_tagged_files=0,
                                                                        parent_window=self)
        self.rebuild_list()     # FIXME: would be better to add files to list as they are added to the DB.

    def do_prefs(self) -> None:
        """Create and display a Preferences dialog box. If there already is a Preferences
        dialog box, raise it to the top of the window stack instead of creating a new
        one,
        """
        if not self.subwindows['preferences']:
            self.subwindows['preferences'] = gu.PrefsWindow()
        self.subwindows['preferences'].lift()

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    @gu.TextBoxRedirector
    def do_scan_new_directory(self) -> None:
        """Ask the user for a directory to scan recursively for files, then scan it
        recursively, adding files found to the database.
        """
        dir = filedialog.askdirectory(title="Directory to add", parent=self)
        if dir:
            old_len = len(self.displayed_database)
            self.displayed_database.populate_all_data(which_folder=Path(dir), recurse=True,
                                                      include_audio_files=self.displayed_database.settings['include audio'],
                                                      include_video_files=self.displayed_database.settings['include video'],
                                                      include_other_files=self.displayed_database.settings['include others'])
            self.rebuild_list()         # FIXME: would be better to add files to list as they are added to DB.
            self.set_window_status(f"Added {len(self.displayed_database) - old_len} files!", True, True)
        else:
            self.set_window_status_to_canceled(immediate=True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_export_JSON(self) -> None:
        """Export the database in JSON format.
        """
        file_to_save = filedialog.asksaveasfilename(parent=self)
        if file_to_save:
            self.set_window_status(f"Exporting database to {file_to_save} ...", True, False)
            self.displayed_database.export_metadata(Path(file_to_save))
            self.set_window_status(f"Exported database to {file_to_save}.", True, True)
        else:
            self.set_window_status_to_canceled(immediate=True)

    @gu.only_if_DB_loaded
    @gu.trap_and_report_errors
    def do_merge_exported_JSON(self) -> None:
        """Merge an exported JSON file into the database.
        """
        file_to_merge = filedialog.askopenfilename(parent=self)
        if file_to_merge:
            oldlen = len(self.displayed_database)
            self.displayed_database.import_metadata(Path(file_to_merge))
            self.rebuild_list()
            self.set_window_status(f"Added {len(self.displayed_database) - oldlen} files by merging {file_to_merge}", True, True)
        else:
            self.set_window_status_to_canceled(immediate=True)

    @gu.trap_and_report_errors
    @gu.TextBoxRedirector
    def do_current_debugging_command(self) -> None:
        """A frequently rewritten harness that just calls whatever code is needed to help
        debug whatever's currently being debugged.
        """
        self.video_list.scroller.change_item_iid(self.video_list.scroller.the_list.selection()[0], 'HELLO')
        # print('Here is a breakpoint, do with it as you will')

    def make_top_level_menu(self) -> None:
        """Set up the top-level menus, linking them to callback handlers.

        #FIXME: we need to handle platform-specific menus better: https://tkdocs.com/tutorial/menus.html#platformmenus
        """
        menubar = tk.Menu(self)

        if utils.running_under_macos():
            # handle macOS-specific menu stuff; the ".apple" (actually, application) menu should appear first
            apple_menu = tk.Menu(menubar, tearoff=pref('allow-tearoffs'), name="apple")
            apple_menu.add_command(label=f'About {utils.__progname__} ...', command=gu.do_about_box)
            apple_menu.add_command(label=utils.__progname__ + ' website ...', command=gu.open_program_website)
            apple_menu.add_separator()
            menubar.add_cascade(menu=apple_menu)

            self.createcommand('tk::mac::ShowPreferences', self.do_prefs)

        file_menu = tk.Menu(menubar, tearoff=pref('allow-tearoffs'))
        file_menu.add_command(label="New", command=self.do_new, accelerator="Ctrl+N")
        file_menu.bind_all("<Control-n>", self.do_new)
        file_menu.add_command(label="Open...", command=self.do_open, accelerator="Ctrl+O")
        file_menu.bind_all("<Control-o>", self.do_open)
        file_menu.add_command(label="Save", command=self.do_save, accelerator="Ctrl+S")
        file_menu.bind_all("<Control-s>", self.do_save)
        file_menu.add_separator()
        file_menu.add_command(label="Revert", command=self.do_revert)
        file_menu.add_command(label="Export metadata as JSON ...", command=self.do_export_JSON)
        file_menu.add_command(label="Merge exported metadata ...", command=self.do_merge_exported_JSON)
        file_menu.add_separator()
        file_menu.add_command(label="Re-scan known directories for new files ...", command=self.do_scan_for_new_files)
        file_menu.add_command(label="Prune missing files from database ...", command=self.do_prune_missing_files)
        file_menu.add_command(label="Force-update database info to current file status ...", command = self.do_force_update_file_status)
        file_menu.add_separator()

        tracked_dirs_menu = tk.Menu(file_menu, tearoff=pref('allow-tearoffs'))
        tracked_dirs_menu.add_command(label="Track new directory, adding files ...", command=self.do_scan_new_directory)
        tracked_dirs_menu.add_separator()
        tracked_dirs_menu.add_command(label="Add/remove directories to ignore ...", command=self.do_edit_ignore_directories)
        file_menu.add_cascade(label="Track/ignore directories ...", menu=tracked_dirs_menu)
        file_menu.add_separator()

        holding_directory_menu = tk.Menu(file_menu, tearoff=pref('allow-tearoffs'))
        holding_directory_menu.add_command(label="Specify holding directory ...", command=self.do_specify_holding_directory)
        holding_directory_menu.add_command(label="Forget holding directory ...", command=self.do_forget_holding_directory)
        holding_directory_menu.add_separator()
        holding_directory_menu.add_command(label="Add/remove phrases to strip from imported files ...", command=self.do_edit_strip_phrases)
        holding_directory_menu.add_command(label="Import phrases to strip from text file ...", command=self.do_import_strip_phrases_from_file)
        holding_directory_menu.add_separator()
        holding_directory_menu.add_command(label="Move files from holding directory to ...", command=self.do_move_files_from_holding_directory)
        file_menu.add_cascade(label="Import from holding directory ...", menu=holding_directory_menu)
        file_menu.add_separator()

        file_menu.add_command(label="Move database ...", command=self.do_move_database)

        file_menu.add_command(label='Database info ...', command=lambda *e: gu.edit_database_info(self), accelerator='Ctrl+I')
        file_menu.bind_all('<Control-i>', lambda *e: gu.edit_database_info(self))
        file_menu.add_separator()
        file_menu.add_command(label="Quit", command=self.do_quit, accelerator="Ctrl+Q")
        file_menu.bind_all("<Control-q>", self.do_quit)
        menubar.add_cascade(label="File", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=pref('allow-tearoffs'))
        copy_menu = tk.Menu(edit_menu, tearoff=pref('allow-tearoffs'))
        copy_menu.add_command(label="File name", command=self.do_copy_name)
        copy_menu.add_command(label="File name and full path", command=self.do_copy_name_and_path)
        copy_menu.add_command(label="Tags as quoted string", command=self.do_copy_tags_as_quoted_string)
        copy_menu.add_command(label="All database info as JSON", command=self.do_copy_JSON_data)
        edit_menu.add_cascade(label="Copy", menu=copy_menu)

        edit_menu.add_command(label="Select All", command=gu.not_implemented_GUI)
        edit_menu.add_separator()
        edit_menu.add_command(label="Preferences ...", command=self.do_prefs)    # FIXME: macOS handling?
        menubar.add_cascade(label="Edit", menu=edit_menu)

        tracked_dirs_menu = tk.Menu(menubar, tearoff=pref('allow-tearoffs'))
        tracked_dirs_menu.add_command(label="Process scheduled files", command=self.do_process_videos)
        tracked_dirs_menu.add_command(label="Show processing queue ...", command=self.show_processing_queue)
        tracked_dirs_menu.add_separator()
        tracked_dirs_menu.add_command(label="Re-containerize deprecated formats ...", command=self.do_recontainerize_deprecated)
        tracked_dirs_menu.add_command(label="Schedule large-video downsizing ...", command=self.do_schedule_large_downsizing)
        tracked_dirs_menu.add_command(label="Schedule high-bitrate downsizing ...", command=self.do_schedule_hi_bitrate_downsizing)
        tracked_dirs_menu.add_command(label="Schedule extra stream elimination ... [#FIXME]", command=self.do_schedule_spurious_stream_elimination)
        menubar.add_cascade(label="Processing", menu=tracked_dirs_menu)

        utils_menu = tk.Menu(menubar, tearoff=pref('allow-tearoffs'))

        tag_utils_menu = tk.Menu(utils_menu, tearoff=pref('allow-tearoffs'))
        tag_utils_menu.add_command(label="Incremental tagging ...", command=self.do_incremental_tag)
        tag_utils_menu.add_command(label="Tags in database ...", command=self.display_tags_window)
        tag_utils_menu.add_separator()

        tag_utils_marking_menu = tk.Menu(tag_utils_menu, tearoff=pref('allow-tearoffs'))
        tag_utils_marking_menu.add_command(label="... all files as incrementally tagged", command=self.do_mark_all_inc_tagged)
        tag_utils_marking_menu.add_command(label="... all files as not incrementally tagged", command=self.do_mark_all_not_inc_tagged)
        tag_utils_marking_menu.add_separator()
        tag_utils_marking_menu.add_command(label="... all files with any tags as incrementally tagged", command=self.do_mark_any_tagged_as_inc_tagged)
        tag_utils_marking_menu.add_command(label="... all files without any tags as not incrementally tagged", command=self.do_mark_untagged_as_not_inc_tagged)
        tag_utils_menu.add_cascade(label="Mark files ...", menu=tag_utils_marking_menu)
        utils_menu.add_cascade(label="Tagging utilities", menu=tag_utils_menu)

        selective_copy_menu = tk.Menu(utils_menu, tearoff=pref('allow-tearoffs'))
        selective_copy_menu.add_command(label="Copy selected files to ...", command=self.do_selective_copy)
        selective_copy_menu.add_command(label="Create symlinks to selected files ...", command=self.do_create_selected_symlinks)
        selective_copy_menu.add_separator()

        copy_script_menu = tk.Menu(selective_copy_menu, tearoff=pref('allow-tearoffs'))
        copy_script_menu.add_command(label="batch file (Windows)", command=self.do_create_windows_batch_file)
        copy_script_menu.add_command(label=".sh script (macOS/Linux/other Unix)", command=self.do_create_sh_script)

        selective_copy_menu.add_cascade(label='Create copying script', menu=copy_script_menu)
        utils_menu.add_cascade(label="Selective copying", menu=selective_copy_menu)

        utils_menu.add_separator()
        utils_menu.add_cascade(label="Plug-ins", menu=plugins.init_plugins(self, utils_menu))
        menubar.add_cascade(label="Utilities", menu=utils_menu)

        if pref('debugging'):
            debugging_menu = tk.Menu(menubar, tearoff=True)
            debugging_menu.add_command(label="Force-rebuild file list", command=self.rebuild_list)
            debugging_menu.add_command(label="Show preferences ...", command=lambda: gu.redirect_prints_to_text_box(pprint.pprint, dict(
                utils.prefs.data), indent=2))
            debugging_menu.add_separator()
            debugging_menu.add_command(label="Current test harness", command=self.do_current_debugging_command)
            menubar.add_cascade(label="Debugging", menu=debugging_menu)

        help_menu = tk.Menu(menubar, tearoff=pref('allow-tearoffs'), name='help')
        if not utils.running_under_macos():
            # under macOS, these items appear under the Apple menu.
            help_menu.add_command(label=f'About {utils.__progname__} ...', command=gu.do_about_box)
            help_menu.add_command(label=f'{utils.__progname__} website ...', command=gu.open_program_website)

        help_menu.add_command(label=f"{utils.__progname__} documentation ...", command=gu.not_implemented_GUI)  #FIXME!
        if utils.running_under_macos():
            menubar.add_cascade(menu=help_menu)    # FIXME: do we actually need to omit the label= parameter on macOS?
            self.createcommand('tk::mac::ShowHelp', gu.not_implemented_GUI)     #FIXME!
            self.createcommand('tk::mac::Quit', self.do_quit)

        else:
            menubar.add_cascade(label="Help", menu=help_menu)

        # macOS requires that certain menus be added to the menubar before the menubar is attached to the window,
        # which is why we've waited this long to attach it.
        self.config(menu=menubar)


def setup(main_window_datafile: Optional[Path] = None) -> MainWindow:
    """Do all required setup before the main program runs. Mostly, this means finding
    and opening the relevant database, possibly one specified on the command line,
    and, if the command-line file(s) aren't a database, travels upwards from the
    first specified file to try to find a database that can contain information for
    the files on the command line. If it doesn't, it quits with an error; if it
    does, it pops up a FileInfoWindow for each CLI-specified file, adding it to the
    database if necessary.

    #FIXME: future plans: should we be more careful about whether the relevant files
    come from different folders? Should we offer to create a database for them if we
    can't find one?
    """
    if main_window_datafile:
        assert isinstance(main_window_datafile, Path)

    ret = MainWindow(database_to_display=main_window_datafile)
    # any other setup goes here!
    return ret


def parse_args(args: Iterable) -> MainWindow:
    """Parse the command-line arguments, creating the main window if a database can be
    found, and searching upward in the tree for databases if the command-line
    arguments don't immediately specify the database. If a database is specified or
    found, it is opened in the main window; if any non-database files are specfied
    and a database is found, FileInfoWindows are opened for each, adding them to the
    found database as necessary. If files are specified and a database is not, and a
    database cannot be found, quits with an error.

    Only one database can be specified in a single invocation. Attempting to specify
    a second database from the command line after already specifying one will cause
    the program to quit with an error. All other files specified will have an info
    window opened for them, adding them to the single specified database if necessary.
    """
    parser = argparse.ArgumentParser(description='GUI for VideoDataStore, a utility program to manage a collection of videos.')
    parser.add_argument('file', nargs='+', metavar='FILE', type=Path,
                        help='files to open; at most one can be a database, and it has to come first')
    args = parser.parse_args(args)
    params = list(args.file)
    if not params:
        return setup()

    first = params.pop(0)       # If a database is specified, it must be the first item.

    try:
        _ = mh._unpack_database(first)
        del _               # Could be a big chunk of memory, might was well free it as rapidly as possible.
        db, guessed = first, False
    except (Exception,):
        db, guessed = mh.find_metadata_file(first), True
        # And now put the argument back into the PARAMS list: we need to pop up a window for it!
        params = [first] + params

    files = list()
    while params:
        current = params.pop(0)
        try:
            if mh._unpack_database(current):        # FIXME! This is a shabby proxy: uses "Can de-jsonify (or maybe unpickle) a bzipped data file" to determine if something is a VDS database!
                print(f"ERROR! Only one database can be specified on the command line.\n{current} is the second database specified.")
                if guessed:
                    print(f"    (Note: the first database was {db}, which was inferred automatically from your first command-line argument, {first}.")
                    print(f"    (If this is incorrect, try specifying the database explicitly as the first parameter.)")
                sys.exit(3)
        except (Exception,):        # mh._unpack_database can raise several errors if the file is not a database.
            pass                    # All of which we ignore, because we only accept non-database files at this point.
        files.append(current)

    # we held off from opening the window earlier so we can open zero windows if we're going to call sys.exit(3).
    ret = setup(main_window_datafile=db)
    while files:
        f = files.pop(0)
        assert isinstance(f, Path)
        ret.scheduler.queue_task(ret.open_file_info_window, which_file=f)

    return ret


if __name__ == "__main__":
    force_test = False
    if force_test:
        parse_args([  # '/home/patrick/Photos/.metadata.dat',
            '/home/patrick/Photos/2019-04-16/Failure - "Counterfeit Sky".MP4',
            '/home/patrick/Photos/2022-08-27/20220827_213524.mp4',
            '/home/patrick/Photos/2022-08-27/20220827_210541.mp4',
        ]).mainloop()
    elif len(sys.argv) == 1:                                  # no file specified
        setup().mainloop()
    else:
        parse_args(sys.argv[1:]).mainloop()                 # parse_args will call & return the result of setup()
