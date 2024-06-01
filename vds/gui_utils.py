#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Provides utility GUI code VideoDataStore.

This module is part of VideoDataStore, a video database/processing utility.
VideoDataStore is copyright 2022 by Patrick Mooney. It is free software
released under the GNU GPL, either version 3 or (at your option) any later
version. See the file LICENSE.md for details.
"""


import abc
import collections
import numbers
import os
import platform
import random
import shlex
import subprocess
import sys
import tempfile
import textwrap
import threading
import uuid
import weakref
import webbrowser

from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Literal, Optional, Tuple, Type, Union

import tkinter as tk
from tkinter import ttk
from tkinter import filedialog as filedialog
from tkinter import messagebox as tk_msgbox
import tkinter.simpledialog as simpledialog
from tkinter.scrolledtext import ScrolledText

from PIL import ImageTk, Image                  # https://python-pillow.org/

from vds import ffmpeg_utils as fu
import vds.utils as utils
import vds.metadata_handling as mh
from vds.utils import pref


# Utility decorators
def only_if_DB_loaded(func: Callable) -> Callable:
    """A decorator for methods of the MainWindow class. It checks to see whether the
    MainWindow has a video database associated with it; if not, it prints a warning
    to stdout and returns without doing anything visible other than printing that
    warning.

    If multiple decorators are applied to a method, this should be the outermost:
    eventually, menu items will be auto-enabled and -disabled when decorated with
    this decorator. #FIXME: make that happen.
    """
    def on_call(inst: 'MainWindow', *args, **kwargs) -> Any:
        if inst.displayed_database is not None:
            return func(inst, *args, **kwargs)
        else:
            inst.set_window_status(f"WARNING! {func.__name__} called when no database was loaded! Doing nothing ...", True, True)
    return on_call


def trap_and_report_errors(func: Callable) -> Callable:
    """A decorator for methods (primarily of the MainWindow class, but should be useful
    for other classes as well). It runs the FUNC method call, trapping any uncaught
    errors and reporting them by popping up a dialog box.

    This is a rough way to report errors, but it's better than nothing.
    """
    def on_call(*args, **kwargs) -> Any:
        try:
            return func(*args, **kwargs)
        except Exception as errrr:
            error_message_box("Unable to complete task!", errrr)
    return on_call


def not_under_windows(message: str = 'It is not possible to do that under Microsoft Windows.') -> Callable:
    """A decorator for methods that are not worth bothering to try to run under Windows.
    Under windows, simply displays an error message.

    Based partly on https://www.geeksforgeeks.org/decorators-with-parameters-in-python/
    """
    def windoze(func) -> Callable:
        def wrapper(*args, **kwargs) -> None:
            error_message_box(message)
        return wrapper

    def non_windoze(func) -> Callable:
        def wrapper(*args, **kwargs) -> Any:
            return func(*args, **kwargs)
        return wrapper

    return windoze if utils.running_under_windows() else non_windoze


def status_bar_announce_bracket(message: str) -> Callable:
    """A utility decorator that modifies FUNC so that, when called, it immediately puts
    MESSAGE in the main window's status bar, then calls the original FUNC, then
    immediately sets the main window's status bar to the default when FUNC has
    finished running.

    Only works on methods of objects: requires a SELF instance (any widget) to call
    Tkinter methods on.

    The only status bar it can set is the status bar on the main application window.
    """
    def returner(func: Callable) -> Callable:
        def wrapper(self, *args, **kwargs) -> Any:
            self._root().set_window_status(message, immediate=True, then_set_default=False)
            try:
                return func(self, *args, **kwargs)
            finally:
                self._root().set_default_window_status(immediate=True)
        return wrapper
    return returner


# small and medium utility functions next: first, dialog boxes
def error_message_box(explanatory_text: str, system_error: Optional[Exception] = None) -> None:
    """Show an error message box, reporting the system error as well.
    #FIXME: ugly dialog box.
    """
    if system_error:
        tk_msgbox.showerror('Error', message=explanatory_text, detail=str(system_error))
    else:
        tk_msgbox.showerror("Error", message=explanatory_text)


def confirm_prompt(message: str,
                   title: str = "Confirm",
                   parent: Optional[Union[tk.Tk, tk.Toplevel]] = None) -> bool:
    """Ask the user to conform the action they're about to take.
    """
    return tk_msgbox.askokcancel(title=title, message=message, parent=parent)


def ask_yes_or_no(message: str,
                  title: str,
                  parent: Optional[Union[tk.Tk, tk.Toplevel]] = None) -> bool:
    """Ask the user whether they want to do something.
    """
    return tk_msgbox.askyesno(title=title, message=message, parent=parent)


def not_implemented_GUI() -> None:
    """Complains that a function is not yet implemented in code.
    """
    tk_msgbox.showwarning('Sorry', 'That function is not implemented yet.')


def do_about_box() -> None:
    """Display an about box.
    """
    box = tk.Toplevel()
    content = ttk.Frame(box, padding=5)

    title_label = ttk.Label(content, text='{} ({})'.format(utils.__progname__, utils.__version__))
    title_label.config(font=utils.prefs['title-font'])
    title_label.grid(columnspan=5, row=0)
    # URL_label = ttk.Label(box, text=utils.website_URL + '\n', fg='blue', font=utils.prefs['statusbar-font'])
    URL_label = ttk.Label(content, text=utils.website_URL + '\n', font=utils.prefs['statusbar-font'])
    URL_label.bind('<1>', func=lambda *e: open_program_website())
    URL_label.grid(columnspan=5, row=1)

    # FIXME: this tk.Message looks odd against a ttk.Frame.
    subheading = tk.Message(content, text='Metadata tracker and batch-processing utility for video files.\n\nCopyright '
                                          '©2021-22 by Patrick Mooney. This program is released under the GNU GPL, '
                                          'either version 3 or (at your option) any later version. See the file '
                                          'LICENSE.txt for details.',
                            width=500, justify=tk.LEFT, padx=10, pady=5)
    subheading.grid(row=2, column=0, columnspan=5, sticky=tk.W)

    ttk.Label(content, text='\nDetails:').grid(row=3, columnspan=2, sticky=tk.E)

    this_label = ttk.Label(content, text='Python version:')
    this_label.grid(sticky=tk.E, columnspan=2, row=4)
    this_label.config(font=utils.prefs['label-font'])
    ttk.Label(content, text='{} ({}; {})'.format(platform.python_implementation(), platform.python_version(),
                                                 platform.python_build())).grid(row=4, column=2, columnspan=3, sticky=tk.W)

    this_label = ttk.Label(content, text='Tcl/Tk version:')
    this_label.grid(sticky=tk.E, columnspan=2, row=5, column=0)
    this_label.config(font=utils.prefs['label-font'])
    ttk.Label(content, text='{} / {}'.format(tk.TclVersion, tk.TkVersion)).grid(row=5, column=2, columnspan=3, sticky=tk.W)

    this_label = ttk.Label(content, text='Platform:')
    this_label.grid(sticky=tk.E, columnspan=2, row=6, column=0)
    this_label.config(font=utils.prefs['label-font'])
    ttk.Label(content, text='{}'.format(platform.platform(aliased=True))).grid(row=6, column=2, columnspan=3, sticky=tk.W)

    this_label = ttk.Label(content, text='Windowing system:')
    this_label.grid(sticky=tk.E, columnspan=2, row=7, column=0)
    this_label.config(font=utils.prefs['label-font'])
    ttk.Label(content, text="{}".format(box.tk.call('tk', 'windowingsystem'))).grid(row=7, column=2, columnspan=3, sticky=tk.W)

    next_row = 8
    if any(utils.flatten_list(platform.java_ver())):
        ttk.Label(content, text='Java version:').grid(sticky=tk.E, columnspan=2, row=next_row, column=0)
        ttk.Label(content, text='{}'.format(platform.java_ver())).grid(row=next_row, columnspan=3, sticky=tk.W, column=2)
        next_row += 1
    if any(utils.flatten_list(platform.win32_ver())):
        ttk.Label(content, text='Windows version:').grid(sticky=tk.E, columnspan=2, row=next_row, column=0)
        ttk.Label(content, text='{}'.format(platform.win32_ver())).grid(columnspan=3, sticky=tk.W, row=next_row, column=2)
        next_row += 1
    if any(utils.flatten_list(platform.mac_ver())):
        ttk.Label(content, text='macOS version:').grid(sticky=tk.E, columnspan=2, row=next_row, column=0)
        ttk.Label(content, text='{}'.format(platform.mac_ver())).grid(columnspan=3, sticky=tk.W, row=next_row, column=2)
        next_row += 1

    ttk.Button(content, text="Got it", command=box.destroy).grid(sticky=tk.E, column=3, columnspan=2)

    content.columnconfigure(0, weight=1)
    content.grid(row=0, column=0, sticky=(tk.W + tk.N + tk.E + tk.S))
    box.columnconfigure(0, weight=0)
    box.columnconfigure(1, weight=1)
    box.columnconfigure(2, weight=3)
    box.columnconfigure(3, weight=1)
    box.columnconfigure(4, weight=0)

    box.bind('<Return>', lambda *e: box.destroy())
    box.bind('<Escape>', lambda *e: box.destroy())

    box.lift()
    box.focus_set()
    box.grab_set()
    box.wait_window()


# small and medium utilities: non-dialog box code
def open_program_website() -> None:
    """Open the program's website in the user's default web browser.
    """
    webbrowser.open(utils.website_URL)


def running_under_aqua(w: Type[tk.Widget]) -> bool:
    """Determines whether we are running under Aqua, the macOS window manager. Note that
    this is not quite the same thing as determining whether we're running under
    macOS, which can theoretically use other window managers, including X11.
    """
    return (w.tk.call('tk', 'windowingsystem') == 'aqua')


def right_click_bind(w: Type[tk.Widget], callback: Callable) -> None:
    """Bind an appropriate callback to the 'right-click' event on a widget, taking into
    account that macOS has special needs here: local convention there is to use
    button 2, not 3, and to also bind the menu popup to Ctrl-click, for people with
    a one-button mouse.

    #FIXME: we need to test this under both Windows and macOS.
    """
    def honor_macOS_customs():
        """Determine whether we're following macOS conventions on "right-clicking".
        """
        if pref('right-click-mode') == 2:     # prefs specify macOS-type behavior, explicitly
            return True
        elif pref('right-click-mode') == 1:  # prefs specify Windows/X11-type behavior, explicitly.
            return False
        else:                                       # auto-detect
            return running_under_aqua(w)

    if honor_macOS_customs():
        w.bind('<2>', callback)
        w.bind('<Control-1>', callback)
    else:
        w.bind('<3>', callback)


# Utility functions that provide an abstract interface to database functionality that's still more friendly and
# GUI-centric than directly calling database functions.
def confirm_each_file_renaming_proc(dir_to_move_files_to: Path,
                                    current_file: Path,
                                    strip_phrases: Iterable[str],
                                    auto_rename: bool,
                                    parent_window: 'MainWindow') -> Path:
    """A renaming procedure to pass to mh.move__files_from_holding_dir that uses the
    GUI to get the user to validate the name chosen by the cleaning algorithm.
    """
    assert parent_window is not None

    new_file_path = mh.just_choose_clean_name_renaming_proc(dir_to_move_files_to, current_file,
                                                            strip_phrases, auto_rename)
    if not current_file.exists():  # File disappeared since we started? Move along.
        raise mh.StopHandlingThisFile
    new_file = filedialog.asksaveasfilename(initialdir=dir_to_move_files_to, parent=parent_window,
                                            initialfile=str(new_file_path.name),
                                            title=f"Move {current_file.name} to ...")
    if not new_file:
        parent_window.set_window_status_to_canceled(True, True)
        if "yes" == tk_msgbox.askquestion(message="Cancel the entire rest of the file-moving operation? ('No' just skips this single file.)"):
            raise mh.StopHandlingAllFiles
        else:
            raise mh.StopHandlingThisFile
    return Path(new_file)


def confirm_before_overwriting_renaming_proc(dir_to_move_files_to: Path,
                                             current_file: Path,
                                             strip_phrases: Iterable[str],
                                             auto_rename: bool,
                                             parent_window: 'MainWindow') -> Path:
    """A renaming procedure to pass to mh.move__files_from_holding_dir that approves
    filenames without manual intervention unless they clash with an existing filename,
    in which case it uses the GUI to get the user to validate the name chosen by the
    cleaning algorithm.
    """
    new_file_path = utils.clean_name(suggested_name=dir_to_move_files_to / current_file.name,
                                     fixes_to_strip=strip_phrases,
                                     auto_rename=False)

    if not new_file_path.exists():
        return new_file_path
    else:
        return confirm_each_file_renaming_proc(dir_to_move_files_to=dir_to_move_files_to,
                                               current_file=current_file,
                                               strip_phrases=strip_phrases,
                                               auto_rename=auto_rename,
                                               parent_window=parent_window)


@trap_and_report_errors
def view_media(which_files: List[Union[str, Path]]) -> None:
    """Open the files in WHICH_FILES using the editor configured in the preferences
    chain.

    Files listed in WHICH_FILES must either be absolute paths or relative to the
    current working directory.
    """
    for p in which_files:
        assert isinstance(p, (str, Path))
    files = [(str(p) if not isinstance(p, str) else p) for p in which_files]
    subprocess.Popen([pref('media-viewer')] + files)


def text_to_clipboard(source_widget,                    # Any widget or window or other Tkinter WIDGET, since Tkinter calls have to be made on an widgets
                      the_text: str) -> None:
    """Push THE_TEXT to the system clipboard. Requires that a widget be specified
    because that's how the Tkinter bindings work in Python.
    """
    assert isinstance(the_text, str)
    source_widget.clipboard_clear()
    source_widget.clipboard_append(the_text)
    source_widget.update_idletasks()


def delete_video(which_database: 'MetadataStore',
                 which_file: Path,
                 parent_window: Union[Type[tk.Tk], Type[tk.Toplevel]],
                 suppress_write: bool = False) -> None:
    """Delete the entry for WHICH_FILE from the WHICH_DATABASE, permanently (after
    confirming, if we are allowed to confirm).

    Sends out a 'file deleted' notification to all windows that are subclasses of
    BasicWindowMessagingMixIn except for PARENT_WINDOW.
    """
    assert isinstance(which_file, Path)
    try:
        if which_file not in which_database:
            return
        if pref('confirm_delete_db_entry'):
            if not confirm_prompt("Do you really want to to delete this entry from the database?"):
                return
        del which_database[which_file]       # FIXME: offer to re-add if delete fails
        if not pref('delete_file_with_db_entry'):
            return
        if (pref('confirm_file_deletion') and not confirm_prompt(f"Do you also want to delete the file {which_file} from disk ?")):
            return
        which_file.unlink()
        BasicWindowMessagingMixIn.dispatch('EVENT_file_deleted', which_file=which_file,
                                           exception_windows=[parent_window,] if parent_window else ())
    finally:
        if not suppress_write:
            which_database.write_data()


def rename_video(old_name: Path,
                 which_database: 'MetadataStore',
                 parent_window: Optional[Union[tk.Tk, tk.Toplevel]] = None) -> Union[Path, bool]:
    """Handle a "rename video" event.
    """         # CHECKED! This code path properly results in a call to change_item_iid!
    new_name = filedialog.asksaveasfilename(title=f"Rename {old_name.name} to ...", initialfile=str(old_name.name),
                                            initialdir=old_name.resolve().parent, parent=parent_window)
    if new_name:
        which_database.rename_file(Path(old_name), Path(new_name))
        BasicWindowMessagingMixIn.dispatch('EVENT_filename_changed', old_name=old_name, new_name=Path(new_name),
                                           exception_windows=(parent_window,))
        return Path(new_name)
    else:
        return False


def schedule_video_resize(which_database: 'MetadataStore',
                          which_file: Path) -> None:
    """Friendly GUI-centered interface to video-resizing-scheduling operations that's
    more abstract than the function actually called directly from various GUI
    elements, but more configurable than the methods directly on the MetadataStore.
    """
    data = get_data_from_user(data_needed={
                'height': {
                    'kind': int,
                    'validator': positive_integer_validator_func,
                    'initial': which_database[which_file]['movie_metadata']['frame height']
                },
                'width': {
                    'kind': int,
                    'validator': positive_integer_validator_func,
                    'initial': which_database[which_file]['movie_metadata']['frame width']
                }}, window_title=f"New video dimensions for {utils.relative_to_with_name(which_database.file_location, which_file)}")
    if data:
        which_database.schedule_video_resize(which_file, new_height=data['height'], new_width=data['width'], suppress_write=True)


def schedule_audio_downsampling(which_database: 'MetadataStore',
                                which_file: Path,
                                suppress_write: bool = False) -> None:
    """Friendly, GUI-centric interface to scheduling audio downsampling.
    """
    data = get_data_from_user(data_needed={'bitrate':
                                               {'kind': int,
                                                'validator': acceptable_audio_bitrate_validator_func,
                                                'initial': which_database[which_file]['movie_metadata']['audio sample rate']}
                                           },
                              window_title=f'New audio bitrate for {utils.relative_to_with_name(which_database.file_location, which_file)}')
    if data:
        which_database.schedule_audio_downsampling(which_file, bitrate=data['bitrate'], suppress_write=suppress_write)


@trap_and_report_errors
def schedule_aspect_ratio_change(database: 'MetadataStore',
                                 which_files: Iterable[Union[str, Path]]) -> None:
    """Schedule a change of aspect ratio, either "soft" (i.e., simply encode a new
    aspect ratio in the video's metadata, which not all players will honor, but
    which doesn't require re-encoding the video stream); or else "hard" (fully
    re-encodes the video stream, with all that that implies, including that it's
    time-consuming and necessarily reduces quality, but is of course honored by all
    video players).
    """
    changed = False

    try:
        for f in which_files:
            movie_metadata = database[f]['movie_metadata']
            current_aspect_ratio = movie_metadata['frame width'] / movie_metadata['frame height']
            data = get_data_from_user({
                'current aspect ratio': {'kind': 'text', 'validator': None, 'initial': f"{current_aspect_ratio:.4f}"},
                'new aspect ratio': {'kind': list,
                                     'validator': None,
                                     'initial': ['16:9', '4:3', '1:1', '16:10', '2.21:1', '2.35:1', '2.39:1', '5:4',
                                                 '9:16', '3:4', '10:16', '1:2.21', '1:2.35', '1:2.39', '4:5']},
                're-encode video': {'kind': bool, 'validator': None, 'initial': True},
                '': {'kind': 'text', 'validator': None, 'initial': 're-encoding video is time-consuming and lossy, but works in all video players'},
            }, window_title=f"New aspect ratio for {f.name}")
            if data:
                changed = True
                new_aspect_ratio = data['new aspect ratio']
                relative_width, relative_height = new_aspect_ratio.strip().split(':')
                new_aspect_ratio = float(relative_width) / float(relative_height)
                new_height = int(movie_metadata['frame height'])
                new_width = round(new_height * new_aspect_ratio)
                database.schedule_aspect_ratio_change(which_file=f, new_height=new_height, new_width=new_width,
                                                      fully_reencode=data['re-encode video'])
                BasicWindowMessagingMixIn.dispatch('EVENT_file_processing_parameters_change', f)
    finally:
        if changed:
            database.write_data()


def _schedule_cut(database: 'MetadataStore',
                  which_files: Iterable[Union[str, Path]],
                  beginning_or_end: str,
                  command_line_switch: str,
                  suppress_write: bool = False,) -> None:
    """Schedule the elimination of frames from the beginning or end of a video to occur
    on the next processing run. Prompts the user for necessary info for each file,
    then schedules that processing to happen on the next processing run.

    DATABASE is the MetadataStore containing the file(s) to be trimmed. WHICH_FILES
    is a list (or other iterable) of the files to be trimmed. BEGINNING_OR_END is
    either the string "beginning" or "end". COMMAND_LINE_SWITCH is the switch to be
    used as a processing parameter.

    Writes the database every ten files, and when done processing, unless
    SUPPRESS_WRITE is True.
    """
    just_saved = True           # If we process no files, spare ourselves a pointless dB write on the way out.
    for i, f in enumerate(which_files):
        just_saved = False
        database._ensure_next_processing(f)
        old_params = database[f]['next_processing']
        already_reencoding, selected_vcodec = not fu.is_only_copying_video(old_params), fu.specified_video_codec(old_params)
        data = get_data_from_user(data_needed=
                                  {'seconds to trim': {'kind': str,
                                                       'validator': positive_number_validator_func,          #FIXME! should be possible to enter a HH:MM:SS.frac string!
                                                       'initial': 0},
                                   're-encode': {'kind': bool, 'validator': None, 'initial': already_reencoding},
                                   '': {'kind': 'text', 'validator': None, 'initial': '(re-encoding is slow and degrades quality but ensures\nthe cut is exactly at the specified time; choosing\nnot to re-encode might mean the cut has to be moved slightly)'},
                                   },
                                  window_title=f"How much to trim from the {beginning_or_end} of {f.name}?",)
        if not data:
            if "yes" == tk_msgbox.askquestion(message="Abort, and cancel trimming other files? ('No' just skips this single file.)"):
                return
            else:
                continue
        new_params = old_params[:]
        if already_reencoding:
            if selected_vcodec not in (None, "copy"):       #FIXME! This should be an info box, not an error.
                error_message_box("You chose not to re-encode the video, but processing options requiring re-encoding "
                                  "have already been specified as part of another processing operation for this file. "
                                  "The video will be re-encoded.")
        else:
            if data['re-encode']:
                new_params = fu.set_argument_parameter(new_params, '-vcodec', pref('default_video_codec'))
            else:
                new_params = fu.set_argument_parameter(new_params, '-vcodec', 'copy')
            selected_vcodec = fu.specified_video_codec(new_params)
        new_params = fu.set_argument_parameter(new_params, command_line_switch, data['seconds to trim'])
        database[f]['next_processing'] = new_params
        if ((i + 1) % 10) == 0:
            if not suppress_write:
                database.write_data()
                just_saved = True
    if not just_saved:                      # Don't save again if we just saved
        if not suppress_write:
            database.write_data()


@trap_and_report_errors
def schedule_beginning_cut(database: 'MetadataStore',
                           which_files: Iterable[Union[str, Path]],
                           suppress_write: bool = False) -> None:
    """Schedule the elimination of frames from the beginning of a video to occur on the
    next processing run.
    """
    _schedule_cut(database, which_files, 'beginning', '-ss', suppress_write)


@trap_and_report_errors
def schedule_end_cut(database: 'MetadataStore',
                     which_files: Iterable[Union[str, Path]],
                     suppress_write: bool = False) -> None:
    """Schedule the elimination of frames from the end of the video to occur on the
    next processing run.
    """
    _schedule_cut(database, which_files, 'end', '-to', suppress_write)


@trap_and_report_errors
def schedule_frame_trim(parent_window: Union[Type[tk.Tk], Type[tk.Toplevel], Type[ttk.Frame], None],
                        database: 'MetadataStore',
                        which_files: Iterable[Union[str, Path]]) -> None:
    """Allow the user to specify a geometry to which all frames in the video will be
    trimmed.

    FIXME! Do we want to do a hard crop instead of a soft crop? https://video.stackexchange.com/a/4571
    """
    changed = False
    try:
        for f in which_files:
            new_dim = get_video_trim_size(parent_window, f)
            if new_dim:
                database.set_vf_option(f, 'crop', new_dim.as_colon_delim(), before=('scale',), suppress_write=True)       # FIXME! Check whether this is reliably placed before a 'scale' argument!
                database.validate_crop_dimensions(f)
                changed = True
    finally:
        if changed:
            database.write_data()


def generic_add_ffmpeg_parameters(which_database: 'MetadataStore',
                                  which_file: Path) -> None:
    """Prompt the user to free-enter parameters to be passed to ffmpeg on the next
    processing run. Does no validation.

    #FIXME! (maybe?) overwrites existing parameters!
    """
    already_sched_params = which_database[which_file]['next_processing'] if ('next_processing' in which_database[which_file]) else list()
    data = get_data_from_user(data_needed={
        'parameters':
            {'kind': str,
             'validator': None,
             'initial': shlex.join(already_sched_params) or ""},
        'Warning':
            {'kind': 'text',
             'validator': None,
             'initial': 'Incorrect parameters will prevent ffmpeg from processing this file!'},
    }, window_title=f'Add raw ffmpeg parameters for {which_file.name} to next processing run')
    if data:
        which_database[which_file]['next_processing'] = shlex.split(data['parameters'])


def rename_tag(database: 'MetadataStore',
               main_window: 'MainWindow',
               tags_window: Optional['TagsInDatabaseWindow'] = None,
               tag_to_rename: str = '',
               new_tag_after_renaming: str = '') -> None:
    """Prompt the user for an existing tag and a tag to replace it. The existing tag
    will be replaced with the new tag in all tags for every file throughout the
    database.
    """
    data = get_data_from_user(data_needed={
        'tag to rename': {'kind': 'text', 'validator': None, 'initial': tag_to_rename, },
        'case-insensitive match': {'kind': bool, 'validator': None, 'initial': False},
        'rename to': {'kind': str, 'validator': None, 'initial': new_tag_after_renaming or tag_to_rename},
        '': {'kind': 'text', 'validator': None, 'initial': "Replacement tags are always applied case-sensitively."},
    }, window_title="Tag to rename ...")
    if data:
        if data['tag to rename'].strip() == data['rename to'].strip():
            error_message_box("Cannot rename tag to same original name! Canceling.")
            return
        changed = 0
        cmp_func = utils.case_insensitive_tag_comparator if (data['case-insensitive match']) else utils.case_sensitive_tag_comparator
        to_rename, rename_to = data['tag to rename'], data['rename to']

        for f in database.get_files_with_tag(to_rename):
            cmp_tags = [cmp_func(s) for s in database.get_tags(f)]
            if cmp_func(to_rename) in cmp_tags:
                where = cmp_tags.index(cmp_func(to_rename))                     # preserve relative location of tag
                database[f]['tags'][where] = rename_to
                database.set_tags(f, collections.OrderedDict.fromkeys(database[f]['tags']).keys())  # eliminate duplicates
                main_window.video_list.scroller.rebuild_single_list_item(which_file=f, which_database=database)
                changed += 1
                BasicWindowMessagingMixIn.dispatch('EVENT_file_tags_change', which_file=Path(f))
        if changed:
            main_window.set_window_status(f"Changed tag {to_rename} to {rename_to} in {changed} files", True)
            if tags_window:
                tags_window.rebuild_tags_list()
            database.write_data()
            main_window.status_bar.queue_default_text()
        else:
            main_window.set_window_status(f"Tag '{to_rename}' not found in any file!", True, True)
    else:
        main_window.set_window_status_to_canceled(True, True)


def delete_tag(database: 'MetadataStore',
               main_window: 'MainWindow',
               tags_window: Optional['TagsInDatabaseWindow'] = None,
               tag_to_delete: str = '') -> None:
    """Delete a specified tag from every file in the database that has it.
    """
    data = get_data_from_user(data_needed={
        'tag to delete': {'kind': str, 'validator': None, 'initial': tag_to_delete, },
        'case-insensitive match': {'kind': bool, 'validator': None, 'initial': False},
    }, window_title="Tag to delete ...")
    if data and data['tag to delete'].strip():
        if confirm_prompt(f"Really delete tag {data['tag to delete']} from all files in database?"):
            changed = 0
            cmp_func = utils.case_insensitive_tag_comparator if data['case-insensitive match'] else utils.case_sensitive_tag_comparator
            to_delete = cmp_func(data['tag to delete'])
            for f in database:
                cmp_tags = [cmp_func(t) for t in database[f]['tags']]
                if to_delete in cmp_tags:
                    where = cmp_tags.index(to_delete)
                    del database[f]['tags'][where]
                    changed += 1
                    main_window.video_list.scroller.rebuild_single_list_item(which_file=f, which_database=database)
            if changed:
                main_window.set_window_status(f"Deleted tag {to_delete} from {changed} files", True, True)
                if tags_window:
                    tags_window.rebuild_tags_list()
                database.write_data()
                main_window.status_bar.queue_default_text()
        else:
            main_window.set_window_status_to_canceled(True, True)
    else:
        main_window.set_window_status('Nothing to do!', True, True)


# Mix-in class for application windows that allows them to respond to events, such as file renaming, in other windows.
class BasicWindowMessagingMixIn(abc.ABC):
    """Mix this class in to declare that an application window supports receiving
    messages about events that occur in other windows. This class provides default
    methods that do nothing and need to be overridden in subclasses. It also provides
    a useful message-passing call that allows messages to be promulgated to all
    instances, and a central list, INSTANCES, in which all instances of
    BasicWindowMessagingMixIn and its subclasses are tracked with a WeakSet (to prevent
    this list from otherwise preventing dead objects from being garbage collected).

    It is very important that any subclass that overrides __new__() also calls back to
    the original so that the relevant instance is checked. So the message for a changed
    file might be sent with something like:

        cls.dispatch('EVENT_filename_changed', old_name='version 3.txt', new_name='version 4.txt'),

    where `cls` is BasicWindowMessagingMixIn or any subclass, or an instance of any of
    those, and the message "the file 'version 3.txt" has been renamed to
    "version 4.txt" will be sent to all instances of any subclass of
    BWMessagingMixIn.

    Note that the main framework currently only issues these notifications for
    events related to ITEMS TRACKED IN THE CURRENT DATABASE, and does not make any
    attempt to issue notifications for every single time it touches a disk.
    Nevertheless, some subclasses of BWMMixIn do respond to events for files
    relevant to them even when those files are not items in the database, if any
    cooperative code wants to issue such notifications.

    Any piece of code may DISPATCH a message with cls.dispatch(); dispatching code
    need not be in a method of an object that is a subclass of this class. Only
    windows that want to RECEIVE messages need to be subclasses of this class.
    """
    instances = weakref.WeakSet()

    @staticmethod
    def __new__(cls, *args, **kwargs):
        instance = super().__new__(cls)
        BasicWindowMessagingMixIn.instances.add(instance)
        return instance

    @classmethod
    def dispatch(cls, message: str,
                 *args,
                 exception_windows: Iterable[Union[Type[type], Type['BasicWindowMessagingMixIn']]] = (),
                 **kwargs) -> None:
        """Dispatch MESSAGE, a message, to all interested windows, along with any required
        additional information in *ARGS and **KWARGS. MESSAGE is the name of the method to
        be invoked on the relevant window objects; it should be the name of one of the
        abstract procedures below.

        EXCEPTIONS is a list of windows NOT to dispatch MESSAGE to. (This allows a
        window to avoid sending a message to itself, causing it to check to see if it
        needs to perform the action it performed right before it sent the message.) It
        can contain references to individual windows, and can also contain classes, in
        which case no windows of those classes will receive the message.
        """
        assert isinstance(message, str)
        assert hasattr(cls, message), "ERROR! the MESSAGE passed to BasicWindowMessagingMixIn.dispatch() must be an attribute of that class!"
        assert callable(getattr(cls, message)), "ERROR! the MESSAGE passed to BasicWindowMessagingMixIn.dispatch() must represent a callable method!"
        assert isinstance(exception_windows, Iterable)

        found_dead = False
        for wind in BasicWindowMessagingMixIn.instances:
            if wind not in exception_windows:
                if not any([(type(t) == type(type)) and (isinstance(wind, t)) for t in exception_windows]):
                    if not wind.winfo_exists():     # weakrefs aren't always cleaned up immediately. Check.
                        found_dead = True
                    else:
                        meth = getattr(wind, message, None)
                        if meth:
                            meth(*args, **kwargs)
        if found_dead:
            # Force a garbage collection to clean up out-of-date weakrefs. Not necessary, but helpful if we're
            # dispatching more messages in the near future.

            # Not all Pythons support GC, and those that do support it in different ways. GC-handling code is
            # wrapped in this try/except block to let alternate Pythons ignore this particular optimization.
            try:
                import gc
                gc.collect()
            except (Exception,) as err:
                pass

    def _print_warning(self, func_name: str) -> None:
        print(f"WARNING! Class {self.__class__.__name__} inherits method {func_name} from BasicWindowMessagingMixIn!")
        print("This is bad: the function should be explicitly declared and not call its superclass method.")
        print("Crashing now ...\n")
        raise NotImplementedError

    @abc.abstractmethod
    def EVENT_filename_changed(self, old_name: Union[str, Path],
                               new_name: Union[str, Path]) -> None:
        """Function called when a file is renamed by the program.
        """
        BasicWindowMessagingMixIn._print_warning(self, 'EVENT_filename_changed')

    @abc.abstractmethod
    def EVENT_file_deleted(self, which_file: Path) -> None:
        """Function called when the program deletes a file.
        """
        BasicWindowMessagingMixIn._print_warning(self, 'EVENT_file_deleted')

    @abc.abstractmethod
    def EVENT_file_change_on_disk(self, which_file: Path) -> None:
        """Function called when the program changes a file on disk.
        """
        BasicWindowMessagingMixIn._print_warning(self, 'EVENT_file_change_on_disk')

    @abc.abstractmethod
    def EVENT_file_tags_change(self, which_file: Path) -> None:
        """Function called when the tags associated with a database item change.
        """
        BasicWindowMessagingMixIn._print_warning(self, 'EVENT_file_tags_change')

    @abc.abstractmethod
    def EVENT_file_processing_parameters_change(self, which_file: Path) -> None:
        """Function called when the processing parameters to be used on the next processing
        run are changed.
        """
        BasicWindowMessagingMixIn._print_warning(self, 'EVENT_file_processing_parameters_change')


# Wrapper classes to make Tkinter controls have a consistent interface so they can be called abstractly.
class AbstractUnifiedWidget(metaclass=abc.ABCMeta):
    @abc.abstractmethod
    def _getval(self) -> Any:
        """Routine to get the current value of the widget. Must be implemented by all
        descendant classes.
        """

    def activate(self) -> None:
        """Enable the widget. For most widgets, this simple implementation will suffice,
        but some compound widgets have more complex needs.
        """
        self.state(['!disabled'])

    def deactivate(self) -> None:
        """Enable the widget. For most widgets, this simple implementation will suffice,
        but some compound widgets have more complex needs.
        """
        self.state(['disabled'])


class WrappedCheckbutton(ttk.Checkbutton, AbstractUnifiedWidget):
    """Wrapper for the TK Checkbutton class that automatically creates the necessary
    Tkinter variable to track its state and provides a _getval() method to get its
    state. It also provides a _setval() method to set its state.
    """
    def __init__(self, *pargs, **kwargs):
        assert 'variable' not in kwargs, "The WrappedCheckbutton constructor cannot take a VARIABLE parameter! Use a standard Tkinter Checkbutton if you want to do that."
        self.underlying_variable = tk.IntVar()
        ttk.Checkbutton.__init__(self, variable=self.underlying_variable, *pargs, **kwargs)

    def _getval(self) -> bool:
        """Get the value of the widget. Annoyingly, Tkinter widgets don't all have a
        unified name for the routine that gets the current value of the control, and
        though several use .get(), at least one control widget uses that name to mean
        something else, and at least one doesn't have a .get() method at all.
        """
        return bool(self.underlying_variable.get())

    def _setval(self, value: bool = True) -> None:
        """Set the current value of the Checkbutton to True (checked) or False (not
        checked).
        """
        assert isinstance(value, bool)
        self.underlying_variable.set(int(value))


class WrappedListbox(tk.Listbox, AbstractUnifiedWidget):
    """Just a wrapper for a Listbox that presents a consistent interface for use with
    a DataGetter frame.
    """
    def __init__(self, *pargs,
                 options: Iterable[Any],
                 **kwargs):
        tk.Listbox.__init__(self, *pargs, **kwargs)
        l = [str(l) for l in options]
        self.insert(tk.END, *l)
        self.selection_set(0)

    def _getval(self) -> str:
        """Get the value of the widget. Annoyingly, Tkinter widgets don't all have a
        unified name for the routine that gets the current value of the control, and
        though several use .get(), at least one control widget uses that name to mean
        something else, and at least one doesn't have a .get() method at all.
        """
        return self.get(self.curselection())


class WrappedEntry(ttk.Entry, AbstractUnifiedWidget):
    """Just a wrapper for an Entry field that presents a consistent interface for use
    with a DataGetter frame.
    """
    def _getval(self) -> str:
        """Get the value of the widget. Annoyingly, Tkinter widgets don't all have a
        unified name for the routine that gets the current value of the widget, and
        though several use .get(), at least one control widget uses that name to mean
        something else, and at least one doesn't have a .get() method at all.
        """
        return self.get()

    def _setval(self, text: Any) -> None:
        """Set the current text displayed in SELF to be the stringified version of TEXT,
        replacing any text that's already in the widget.
        """
        self.delete(0, tk.END)
        self.insert(0, str(text))


class WrappedText(tk.Text, AbstractUnifiedWidget):
    """Just a wrapper for a Text field that presents a consistent interface for use
    with dialog boxes.
    """
    def __init__(self, parent, wrap=tk.WORD, *pargs, **kwargs):
        tk.Text.__init__(self, parent, wrap=wrap, *pargs, **kwargs)

    def _getval(self) -> str:
        """Get the value of the widget. Annoyingly, Tkinter widgets don't all have a
        unified name for the routine that gets the current value of the widget, and
        though several use .get(), at least one control widget uses that name to mean
        something else, and at least one doesn't have a .get() method at all.
        """
        return self.get("1.0", tk.END)

    def _setval(self, text: Any) -> None:
        """Set the current text displayed in SELF to be the stringified version of TEXT,
        replacing any text that's already in the widget.
        """
        self.delete(0, tk.END)
        self.insert(0, str(text))


class WrappedLabel(ttk.Label, AbstractUnifiedWidget):
    """Just a wrapper for a Label widget that presents a consistent interface for use
    with a DataGetter frame.
    """
    def _getval(self) -> str:
        """Get the value of the widget. Annoyingly, Tkinter widgets don't all have a
        unified name for the routine that gets the current value of the widget, and
        though several use .get(), at least one control widget uses that name to mean
        something else, and at least one doesn't have a .get() method at all.
        """
        return self.cget('text')

    def _setval(self, text: Any) -> None:
        """Set the current text displayed in SELF to be the stringified version of TEXT,
        replacing any text that's already in the widget.
        """
        self.config(text=text if isinstance(text, str) else str(text))


class WrappedCombobox(ttk.Combobox, AbstractUnifiedWidget):
    """Just a wrapper for a Combobox widget that consists a consistent interface for use
    with dialog boxes.
    """
    def __init__(self, *pargs, **kwargs):
        assert 'variable' not in kwargs, "The WrappedCombobox constructor cannot take a VARIABLE parameter! Use a standard Tkinter ttk.Combobox if you want to do that."
        self.underlying_variable = tk.StringVar()
        ttk.Combobox.__init__(self, textvariable=self.underlying_variable, *pargs, **kwargs)

    def _getval(self) -> str:
        """Get the value of the widget. Annoyingly, Tkinter widgets don't all have a
        unified name for the routine that gets the current value of the control, and
        though several use .get(), at least one control widget uses that name to mean
        something else, and at least one doesn't have a .get() method at all.
        """
        return self.underlying_variable.get()

    def _setval(self, value: Any) -> None:
        """Set the current value of the Checkbutton to True (checked) or False (not
        checked).
        """
        self.underlying_variable.set(value if isinstance(value, str) else str(value))


# Other combination panes and widgets used as utility classes from multiple places within the code.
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

        If other popups are needed, this method should be overridden, and the overriding
        method should call this method to ensure that the column header popup is
        properly built and bound to the right-button event.
        """
        self.column_header_popup = tk.Menu(self, tearoff=False)
        self.column_header_popup.add_command(label="Move column left", command=self.move_left)
        self.column_header_popup.add_command(label="Move column right", command=self.move_right)
        self.column_header_popup.add_separator()
        self.rebuild_column_heading_popup_menu()
        self.column_header_popup.bind("<FocusOut>", lambda *args: self.column_header_popup.unpost())
        right_click_bind(self, self.popup)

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


# This scheduler stores and dispatches snippets of code. It's used by MainWindow to queue GUI-updating code that needs
# to be executed from the main execution thread but needs to be queued from another thread.
class TaskScheduler(object):
    """An object that schedules tasks in a queue and periodically executes them. It
    executes the tasks from whichever thread launches it, of course, and its primary
    purpose is to be started from the main Tkinter thread and allow other threads
    to schedule non-time-critical tasks for execution in the main Tkinter thread.
    That is, this object allows Tkinter actions to be scheduled from outside the main
    thread.

    It uses the Tkinter .after() method to execute at most a few actions per second,
    and only during idle time, so it's not suitable for actions that need to happen
    very soon. Still, actions that it executes should generally be quick.
    """
    def __init__(self, parent: 'MainWindow'):
        self.parent_window = parent
        self.to_execute = collections.deque()
        self.mutex = threading.Lock()
        self.parent_window.after(1, self.execute_one)       # schedule our first run as immediately as possible.

    def queue_task(self, task: Callable, *pargs, **kwargs) -> None:
        """Adds TASK, a callable function, to the to_execute queue, along with its
        positional and keyword arguments.

        JSON encoding is done by the _write method because it is relatively slow, and
        doing this in the background helps to keep the process responsive when dealing
        with large files.
        """
        with self.mutex:
            self.to_execute.append({'task': task, 'pargs': pargs, 'kwargs': kwargs})

    def execute_one(self) -> None:
        """Pops a task off of the queue and executes it, if the queue holds a waiting
        task. Executes only one task from the queue, no matter how many are waiting to be
        executed. Schedules itself to run again in a few hundred milliseconds.
        """
        with self.mutex:
            if len(self.to_execute) == 0:
                self.parent_window.after(200, self.execute_one)
                return

            data = self.to_execute.popleft()
            data['task'](*data['pargs'], **data['kwargs'])
            self.parent_window.after(5, self.execute_one)


# GUI tools for redirecting output streams to GUI widgets

# This first redirects streams to a text box. It is based on Mark Lutz, *Programming Python*, pp. 624-25.
# Following it are a convenience function for invocation and a convenience decorator for class methods.

# These functions cause GUI updates directly and are not safe to use from threads other than the main thread!
class TextBoxStreamRedirector(object):
    """Wraps a TKinter ScrolledText object to manage output from a function printing to
    stdout/stderr.
    """
    def __init__(self, parent: Optional[Union[tk.Toplevel, ttk.Frame]] = None):
        self.text = None
        if parent:
            self.popupnow(parent)

    def popupnow(self, parent: Optional[Union[tk.Tk, tk.Toplevel, ttk.Frame]] = None) -> None:
        if self.text:
            return
        self.text = ScrolledText(parent or tk.Toplevel())
        self.text.config(font=pref('output-font'))
        self.text.pack(expand=True, fill=tk.BOTH)

    def write(self, text: str) -> None:
        self.popupnow()
        self.text.insert(tk.END, text)
        self.text.see(tk.END)
        self.text.update()

    def writelines(self, lines: List[str]) -> None:
        self.write('\n'.join(lines))


def redirect_prints_to_text_box(func: Callable,
                                *pargs,
                                stream_redirector_class: Callable = TextBoxStreamRedirector,
                                **kwargs) -> Any:
    """Call a function, re-routing stdout and stderr to a TextBoxStreamRedirector
     object (or, if specified, another, similar object). Note that, unlike in Lutz's
     example code, and perhaps counter-intuitively, stdin is not rerouted here.
    """
    save_streams = sys.stdout, sys.stderr
    try:
        sys.stdout = stream_redirector_class()
        sys.stderr = sys.stdout
        return func(*pargs, **kwargs)
    finally:
        sys.stdout, sys.stderr = save_streams


def TextBoxRedirector(func: Callable) -> Callable:
    """Wraps the function redirect_prints_to_text_box in a decorator so it can easily
    be used to wrap functions and methods and director their text output to a pop-up
    window.
    """
    def on_call(*args, **kwargs):
        return redirect_prints_to_text_box(func, *args, **kwargs)
    return on_call


# This next class is a version of TextBoxStreamRedirector that is safe to use from a thread other than the main
# GUI thread. It's followed by a convenience function that uses it to safely call redirect_prints_to_text_box from
# a thread other than the main GUI thread.
class ThreadSafeStreamRedirector(TextBoxStreamRedirector):
    def __init__(self, scheduler, *pargs, **kwargs):
        TextBoxStreamRedirector.__init__(self, *pargs, **kwargs)
        self.scheduler = scheduler

    def write(self, text: str) -> None:
        self.scheduler.queue_task(TextBoxStreamRedirector.write, self, text=text)


def thread_safe_text_box_redirector(func: Callable,
                                    *pargs,
                                    scheduler: TaskScheduler,
                                    **kwargs) -> Any:
    """Runs redirect_prints_to_text_box, but uses an alternative text-box class that
    routes updates through SCHEDULER.
    """
    assert isinstance(scheduler, TaskScheduler)
    return redirect_prints_to_text_box(func, *pargs,
                                       stream_redirector_class=lambda: ThreadSafeStreamRedirector(scheduler), **kwargs)


# This next is a selection_rect that redirects prints to a StatusBar, plus convenience invocation utilities.
class StatusBarStreamRedirector(object):
    """A stream to which stdout/stderr can be redirected. Instead of printing ot a
    console, output is directed to a StatusBar object that sits at the bottom of a
    window.

    Only writes one line at a time (if a multi-line string is passed in, it calls
    itself recursively to print one line after another). #IXME: Myabe just the last line? After all, that's what the user will see.

    It strips whitespace from the end of each line it prints.
    """
    def __init__(self, the_status_bar: 'StatusBar'):
        self.the_status_bar = the_status_bar

    def write(self, text: str) -> None:
        text = text.strip()
        if '\n' in text:
            for line in text.split('\n'):
                self.write(line)
        else:
            if text:
                self.the_status_bar.set_text(text, immediate=True)

    def writelines(self, lines: List[str]) -> None:
        for line in lines:
            self.write(line)


def redirect_prints_to_status_bar(the_status_bar: 'StatusBar',
                                  also_redirect_stderr: bool,
                                  func: Callable, *pargs, **kwargs) -> Any:
    """Call a function, redirecting stdout (and, optionally, stderr) to a GUI status
    bar. As with redirect_prints_to_text_box(), above, stdin is not redirected.
    """
    assert isinstance(the_status_bar, StatusBar)
    save_streams = sys.stdout, sys.stderr
    try:
        sys.stdout = StatusBarStreamRedirector(the_status_bar)
        if also_redirect_stderr:
            sys.stderr = sys.stdout
        return func(*pargs, **kwargs)
    finally:
        sys.stdout, sys.stderr = save_streams
        the_status_bar.queue_default_text()


class StatusBarRedirector:
    """"A decorator version of redirect_prints_to_status_bar. (Actually, any decorator
    that takes parameters" is in fact a decorator FACTORY; many thanks to the people
    who helped me work this out:)

    https://www.reddit.com/r/learnpython/comments/tj6jz2/on_the_mechanics_of_function_decoration/

    Currently, this is unused: there's no way to use an instance attribute (the
    status bar attached to a MainWindow) or an instance (the MainWindow itself) as a
    parameter to the decorator when it decorates a class's method, because that data
    is not available at the time of decoration. D'oh!
    """
    def __init__(self, the_status_bar: 'StatusBar',
                 also_redirect_stderr: bool):
        self.the_status_bar = the_status_bar
        self.also_redirect_stderr = also_redirect_stderr

    def __call__(self, func):
        def on_call(*args, **kwargs) -> Any:
            return redirect_prints_to_status_bar(self.the_status_bar, self.also_redirect_stderr, func, *args, **kwargs)
        return on_call


# Utility functions for get_data_from_user(), below, for validation, user-input massaging, and small-scale data entry.
def sample_validator_func(value: Any) -> bool:
    """Accepts any VALUE passed to it. By the time this has been called, VALUE will
    already be known to be of the appropriate type. Returns True if the value is
    acceptable, or False if it is not.
    """
    return True


def is_valid_extension(value: Any) -> bool:
    """Return True if VALUE is a string that specifies a valid file extenion, or False
    otherwise.
    """
    try:
        assert isinstance(value, str)
        assert value.strip().startswith('.')
        assert len(value.strip()) > 1
    except (AssertionError,):
        error_message_box(f"A file extension needs to start with a dot and contain at least one more character!", None)
        return False


def acceptable_audio_bitrate_validator_func(value: Any) -> bool:
    """Determines whether VALUE can be legitimately passed to ffmpeg as a plausible
    audio bitrate for resampling.

    Currently just uses a large list of acceptable values reported by the aac
    encoder for one version of ffmpeg. #FIXME: we should be parsing ffmpeg's own
    self-reported audio bitrates, but we're not.
    """
    allowed_values = (96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350)
    try:
        val = int(value)
        assert abs(val - float(value)) < 0.000001, "The audio bitrate must be an integer."
    except (ValueError, AssertionError, TypeError):
        error_message_box(f"The audio bitrate must be an integer.", None)
        return False
    if val in allowed_values:
        return True
    else:
        error_message_box(f"The only legal values for audio bitrates are {allowed_values}.", None)
        return False


def positive_integer_validator_func(value: Any) -> bool:
    """Determines whether VALUE is a positive integer, or can be type-coerced into
    a positive integer.
    """
    try:
        assert int(value) > 0
        assert abs(float(value) - int(value)) < 0.00000001
        return True
    except (ValueError, AssertionError) as errrr:
        error_message_box(f"The value {value} must be a positive integer.", errrr)
        return False


def nonnegative_integer_validator_func(value: Any) -> bool:
    """Like the above, but allows zero, as well.
    """
    try:
        assert int(value) >= 0
        assert abs(float(value) - int(value)) < 0.00000001
        return True
    except (ValueError, AssertionError) as errrr:
        error_message_box(f"The value {value} must be a non-negative integer.", errrr)
        return False


def positive_number_validator_func(value: Any) -> bool:
    """Determines whether VALUE is a positive number (int or float), or can be coerced
    to be one.
    """
    try:
        assert float(value) > 0
        return True
    except (AssertionError, ValueError) as errrr:
        error_message_box(f"The value {value} is not a positive number.", errrr)
        return False


def nonnegative_number_validator_func(value: Any) -> bool:
    """Like the above, but allows zero, too.
    """
    try:
        assert float(value) >= 0
        return True
    except (AssertionError, ValueError) as errrr:
        error_message_box(f"The value {value} is not a positive number.", errrr)
        return False


def file_exists_validator(value: Any) -> bool:
    """Determine whether VALUE is a path to a regular file that actually exists (or a
    symlink to one). If this is not the case, complain to the user.
    """
    try:
        p = value if (isinstance(value, Path)) else Path(value)
        assert p.exists()
        assert p.is_file()
        return True
    except (TypeError, AssertionError) as errrr:
        error_message_box(f"The value {value} is not a path to an existing file.", errrr)
        return False


def directory_exists_validator(value: Any) -> bool:
    """Determine whether VALUE is (or "effectively is," as in the case of symlinks) a
    Path to a real directory that actually exists, or can be type-coerced to one.
    """
    try:
        p = Path(value)
        assert p.exists()
        assert p.is_dir()
        return True
    except (TypeError, AssertionError) as errrr:
        error_message_box(f"The value {value} is not a path to an existing directory.", errrr)


def executable_file_validator(value: Any) -> bool:
    """Determine whether VALUE is a path to an actually existing regular file that is
    executable, or a symlink to one.
    """
    if not file_exists_validator(value):            # Will have reported an error already.
        return False
    if not os.access(str(value), os.X_OK):
        error_message_box(f"The file {value} does not seem to be an existing program!", None)
        return False
    return True


def blank_or_executable_file_validator(value: Any) -> bool:
    """Returns True if VALUE is a str/Path representing a path to an executable file,
    or if, when whitespace is stripped from VALUE, it is an empty string; returns
    False otherwise. Handy for dialogs that allow paths to be optiona, e.g. for
    optional files.
    """
    if isinstance(value, Path):
        value = str(value)
    if isinstance(value, str):
        if not value.strip():
            return True
    return executable_file_validator(value)


def blank_or_positive_int_validator(value: Any) -> bool:
    """Validates values for "must be a positive integer or None, which is indicated as
    blank entry" field.
    """
    if not str(value).strip():
        return True
    return positive_integer_validator_func(value)


def blank_or_nonnegative_int_validator(value: Any) -> bool:
    """Like the above, but also allows zero, in addition to None.
    """
    if not str(value).strip():
        return True
    return nonnegative_integer_validator_func(value)


def fill_selected_file_path_button_factory(text_field: Union[tk.Entry, ttk.Entry, WrappedEntry]) -> Callable:
    """Factory function that produces a function to be used by a "Choose File" button
    in a DataGetter pane. The returned function, when called, will pop up a file
    opening dialog and, if a file is selected, fill its path in the TEXT_FIELD Entry
    field. TEXT_FIELD is saved in the outer scope of the returned function.
    """
    def wrapped() -> None:
        ret = filedialog.askopenfilename(title="Choose a file")
        if ret:
            text_field.delete(0, tk.END)
            text_field.insert(0, ret)
    return wrapped


def fill_selected_directory_path_button_factory(text_field: Union[tk.Entry, ttk.Entry, WrappedEntry]) -> Callable:
    """Factory function that produces a function to be used by a "Choose Directory"
    button in a DataGetter pane. The returned function, when called, will pop up a
    directory-selection dialog and, if a file is selected, fill its path in the
    TEXT_FIELD Entry.
    """
    def wrapped() -> None:
        ret = filedialog.askdirectory(title="Which directory?")
        if ret:
            text_field.delete(0, tk.END)
            text_field.insert(0, ret)
    return wrapped


def do_get_suffix() -> str:
    """Ask the user to enter a file suffix, which must be a string starting with a dot.
    Keep annoying the user until we get a string starting with a dot. Whitespace is
    automatically stripped from both ends.
    """
    ret = None
    while not ret:
        val = simpledialog.askstring(title="Extension", prompt="Enter a file extension.")
        if is_valid_extension(val):
            ret = val.strip()

    return ret


def none_or_str(value: Any) -> Union[str, None]:
    """If VALUE is an empty string, after stripping whitespace, returns None; otherwise
    returns VALUE, after stripping leading and trailing whitespace. This is handy
    when processing user input in the Prefs dialog, which sometimes wants a None
    value for "no entry," which a user can enter by leaving a field blank.
    """
    value = value if isinstance(value, str) else str(value)
    if not value.strip():
        return None
    else:
        return value.strip()


def none_or_int(value: Any) -> Union[int, None]:
    """If VALUE is (effectively, in the sense of none_or_str(), above) blank, returns
    None; otherwise, tries to return an integer from VALUE. Throws ValueError if the
    conversion cannot be made.
    """
    if (value if isinstance(value, str) else str(value)).strip():
        return None
    else:
        return int(value)


class Tooltip:
    """A tooltip is an abstract object (not a widget) that encloses a widget and is
    attached to a widget, and causes the attached tooltip to pop up when the mouse
    pointer hovers over the widget it's attached to.

    Based on https://blog.finxter.com/5-best-ways-to-display-a-message-when-hovering-over-something-with-mouse-cursor-in-tkinter-python/
    """
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.widget.bind("<Enter>", self.enter)
        self.widget.bind("<Leave>", self.leave)
        self.tooltip_window = None

    def enter(self, event=None):
        x, y, cx, cy = self.widget.bbox("insert")
        x += self.widget.winfo_rootx() + 25
        y += self.widget.winfo_rooty() + 20
        self.tooltip_window = tk.Toplevel(self.widget)
        self.tooltip_window.wm_overrideredirect(True)
        self.tooltip_window.wm_geometry("+%d+%d" % (x, y))
        label = tk.Label(self.tooltip_window, text=self.text, justify='left',
                         background='#ffffff', relief='solid', borderwidth=1,
                         font=pref('tooltip-font'))
        label.pack(ipadx=1)

    def leave(self, event=None):
        if self.tooltip_window:
            self.tooltip_window.destroy()


# Now, some compound "widgets" used for data entry in get_data_from_user(), below; some are also used elsewhere.
class ShellQuotedParametersPane(ttk.Frame):
    """A pane that contains a few widgets allowing the user to specify a series of
    string-type parameters in manner analogous to shell-quoting syntax. For
    instance, this is the ancestor of a pane allowing files to be tagged with space-
    separated tags that can be quoted to allow tags to contain spaces.
    """
    label_text = ''  # These are overridden by subclasses
    note_text = ''

    def __init__(self, parent: Optional[Union[ttk.Frame, tk.Toplevel, tk.Tk]] = None,
                 suppress_label: bool = False,
                 suppress_note: bool = False, *pargs, **kwargs):
        """A Frame containing widgets that, together, prompt the user for the data needed.
           A PARENT Frame must be passed in, and a data_needed dictionary, which has the same
           structure as is documented in the helper function get_data_from_user(), below.
           """
        ttk.Frame.__init__(self, parent, *pargs, **kwargs)

        if not suppress_label:
            self.label = ttk.Label(self, text=self.label_text)
            self.label.grid(row=0, column=0, sticky=tk.E)
        self.params_field = WrappedEntry(self, width=80)
        self.params_field.grid(row=0, column=1, sticky=(tk.W + tk.E))
        if not suppress_note:
            self.the_note = ttk.Label(self, text=self.note_text)
            self.the_note.config(font=pref('small-label-font'))
            self.the_note.grid(row=1, column=1, sticky=tk.W)
        self.columnconfigure(1, weight=1)

    def _extract_quoted_params(self) -> List[str]:
        """Extract the text from the tags field of SELF and turn it into a list of tags.

        shlex.split() may cause errors for any number of reasons, and code that calls
        this should trap at least ValueError.
        """
        return shlex.split(self.params_field.get())

    def _set_params(self, params: List[str]) -> None:
        """Set the value of the tags field to a properly expressed set of tag strings,
        where "properly expressed" means "quoted as necessary in a shell-like way."
        """
        self.params_field.delete(0, tk.END)
        if params:
            # space at end so thoughtless typing doesn't mutate last item unintentionally
            self.params_field.insert(0, shlex.join(params).strip() + " ")

    def activate(self) -> None:
        """Activate all the sub-widgets if this compound "widget" is activated.
        """
        self.label.state(['!disabled'])
        self.params_field.activate()
        self.the_note.state(['!disabled'])

    def deactivate(self) -> None:
        """Deactivate all the sub-widgets if this compound "widget" is deactivated.
        """
        self.label.state(['disabled'])
        self.params_field.deactivate()
        self.the_note.state(['disabled'])


class FileTaggerPane(ShellQuotedParametersPane, AbstractUnifiedWidget):
    """A frame containing widgets asking for tags to be applied to one or more files.
    Note that this is not itself a dialog box -- it does not contain OK/Cancel buttons
    or have a title bar -- but rather a pane that goes in a window.

    Has a _getval() method so it can be used in a DataGetter window.
    """
    label_text = "Tags: "
    note_text = "Separate tags with spaces. Shell-style quoting or escaping allows tags to contain whitespace."

    def extract_tags(self) -> List[str]:
        return list(collections.OrderedDict.fromkeys(self._extract_quoted_params()).keys())

    def _getval(self) -> List[str]:
        return self.extract_tags()

    def set_tags(self, tags: List[str]) -> None:
        self._set_params(tags)


class ProcessingParameterPane(ShellQuotedParametersPane, AbstractUnifiedWidget):
    label_text = "Parameters: "
    note_text = "Enter parameters exactly as they will be passed to ffmpeg. Use quotes around parameters containing spaces or special characters."

    def extract_params(self) -> List[str]:
        return self._extract_quoted_params()

    def _getval(self) -> List[str]:
        return self.extract_params()

    def set_params(self, params: List[str]) -> None:
        self._set_params(params)


class EditableListPane(ttk.Frame, AbstractUnifiedWidget):
    """A pane displaying a list of options that can be reordered, removed, and,
    optionally, added to.
    """
    def __init__(self, *pargs,
                 parent: Optional[Union[ttk.Frame, tk.Toplevel, tk.Tk]] = None,
                 items: Iterable[str] = (),
                 addfunc: Optional[Callable] = None,
                 **kwargs):
        """Create the widgets composing the Pane. The pane layout consists of either six
        or seven rows, depending on whether an ADDFUNC is supplied (and therefore
        whether room needs to be made for an ADD button). The listbox is in the left
        column, with a scrollbar next to it, taking up all five (or seven) vertical
        rows; on the right side are buttons.

        Row layout:

        column          with ADDFUNC        without ADDFUNC
                        ------------        ---------------
        0               blank               blank
        1               up                  up
        2               down                down
        3               del                 blank
        4               blank               del
        5               add                 blank
        6               blank
        """
        assert items, "ERROR! No items specified when trying to create an EditableListPane!"
        assert isinstance(items, Iterable), f"ERROR! values supplied as ITEMS for an EditableListPane must be supplied as an iterable of strings, but instead {items} (type {type(items)}) was specified!!"
        for i in items:
            assert isinstance(i, str), f"ERROR! Item {i} specified as an option for the EditableListPane is not a string!"

        ttk.Frame.__init__(self, parent, *pargs, **kwargs)
        self.addfunc = addfunc

        num_rows = 7 if self.addfunc else 6

        self.listbox = WrappedListbox(self, options=items, selectmode='browse', height=4)
        self.listbox.grid(row=0, column=0, rowspan=num_rows, sticky=(tk.N + tk.W + tk.S + tk.E))
        self.columnconfigure(0, weight=1)

        self.sbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=self.sbar.set)
        self.sbar.grid(row=0, column=1, rowspan=5, sticky=(tk.N + tk.W + tk.S + tk.E))

        # Which rows the buttons go in depends on whether there is an ADDFUNC associated with the pane.
        self.upbut = ttk.Button(self, text="Move Up", command=self.do_move_up)
        self.upbut.grid(row=1, column=2, sticky=(tk.N + tk.W + tk.S + tk.E))

        self.downbut = ttk.Button(self, text="Move Down", command=self.do_move_down)
        self.downbut.grid(row=2, column=2, sticky=(tk.N + tk.W + tk.S + tk.E))

        self.delbut = ttk.Button(self, text="Delete", command=self.do_delete)
        self.delbut.grid(row=3 if self.addfunc else 4, column=2, sticky=(tk.N + tk.W + tk.S + tk.E))

        if self.addfunc:
            self.addbut = ttk.Button(self, text="Add", command=self.do_add)
            self.addbut.grid(row=5, column=2, sticky=(tk.N + tk.W + tk.S + tk.E))
            self.rowconfigure(0, weight=1)
            self.rowconfigure(4, weight=1)
            self.rowconfigure(6, weight=1)

        else:
            self.rowconfigure(0, weight=1)
            self.rowconfigure(3, weight=1)
            self.rowconfigure(5, weight=1)

    def do_move_up(self) -> None:
        """Move the currently selected item up one space.
        """
        cur = self.listbox.curselection()
        if not cur:
            return

        assert len(cur) == 1, "ERROR! Somehow, more than one cell has become selected in the EditableListPane!"
        cur = cur[0]

        if cur == 0:        # First cell selected? Can't move it upwards, then.
            return

        self.listbox.select_clear(0, tk.END)
        val = self.listbox.get(cur)
        self.listbox.delete(cur)

        cur -= 1
        self.listbox.insert(cur, val)
        self.listbox.selection_set(cur)
        self.listbox.see(cur)

    def do_move_down(self) -> None:
        """Move the currently selected item down one space.
        """
        cur = self.listbox.curselection()
        if not cur:
            return

        assert len(cur) == 1, "ERROR! Somehow, more than one cell has become selected in the EditableListPane!"
        if cur[0] == len(cur):
            return

        cur = cur[0]
        self.listbox.select_clear(0, tk.END)
        val = self.listbox.get(cur)
        self.listbox.delete(cur)

        cur += 1
        self.listbox.insert(cur, val)
        self.listbox.selection_set(cur)
        self.listbox.see(cur)

    def do_delete(self) -> None:
        """Delete the currently selected value from the list.
        """
        cur = self.listbox.curselection()
        if not cur:
            return

        assert len(cur) == 1, "ERROR! Somehow, more than one cell has become selected in the EditableListPane!"
        cur = cur[0]
        self.listbox.delete(cur)

        # Make what was previously the next cell the currently selected cell.
        self.listbox.selection_set(cur)
        self.listbox.see(cur)

    def do_add(self) -> None:
        """Add a new value to the list after the currently selected value. If no value
        is currently selected, add to the end of the list.
        """
        if not self.addfunc:
            return

        newval = self.addfunc()
        assert isinstance(newval, str)

        cur = self.listbox.curselection()
        if (not cur) or (len(cur) == 0):
            cur = tk.END
        else:
            assert len(cur) == 1, "ERROR! Somehow, more than one cell has become selected in the EditableListPane!"
            cur = cur[0]

        self.listbox.insert(cur, newval)

    def _getval(self) -> List[str]:
        """Get the value of the widget. Annoyingly, Tkinter widgets don't all have a
        unified name for the routine that gets the current value of the widget, and
        though several use .get(), at least one control widget uses that name to mean
        something else, and at least one doesn't have a .get() method at all.
        """
        return list(self.listbox.get(0, self.listbox.size()))


# DataGetter is a utility class that creates panes for requesting data from the user; it is primarily used by
# get_data_from user(), but also by the prefs dialog.
class DataGetter(ttk.Frame, AbstractUnifiedWidget):
    """A Frame full of widgets that make up a dialog box for getting information from
    the user. Needs to be put into a dialog window, of course; get_data_from_user(),
    below, does that and handles the resulting user actions.
    """
    defaults_template = {'validator': None, 'masseuse': None, 'tooltip': None}

    def __init__(self, parent: Union[Type[ttk.Frame], Type[tk.Toplevel], Type[tk.Tk]],
                 data_needed: Dict[str, Any],
                 *pargs,
                 do_validate_defaults: bool = True,
                 **kwargs):
        """A Frame containing widgets that, together, prompt the user for the data_needed.
        A PARENT Frame must be passed in, and a data_needed dictionary, which has the
        same structure as is documented in the helper function get_data_from_user(),
        below.

        Creates the widgets by iterating over the (key, data) pairs in
        self.data_needed and constructs a form requesting that information.

        The supplied default values are validated iff DO_VALIDATE_DEFAULTS is True.
        This is a bad idea in general because there are times when the database
        stores, for instance, "???" instead of an integer because ffmpeg or
        os.stat() can't determine a real value, and we need the dialog-box UI to not
        barf at the data when this happens.
        """

        assert data_needed, "No data requested from DataGetter.__init__()!"
        ttk.Frame.__init__(self, parent, *pargs, **kwargs)
        self.data_needed = data_needed

        # create the widgets for the DataGetter.
        grid = ttk.Frame(self)
        grid.pack(side=tk.LEFT, fill=tk.BOTH, expand=tk.YES)
        focus_given = False
        for row_num, (name, constraints) in enumerate(self.data_needed.items()):
            constraints = dict(collections.ChainMap(constraints, DataGetter.defaults_template))
            left_label = ttk.Label(grid, text=(name.strip() + ": " if name.strip() else name.strip()))
            left_label.grid(column=0, row=row_num, sticky=(tk.E + tk.N + tk.S))
            if constraints['tooltip']:
                assert isinstance(constraints['tooltip'], str)
                constraints['tooltip'] = '\n'.join(textwrap.wrap(constraints['tooltip'], width=pref('tooltip-width')))
            if constraints['kind'] != EditableListPane:
                assert 'addfunc' not in constraints, f"ERROR! An addfunc parameter was specified to the DataGetter constructor for the prompt '{name}', but this prompt is supposed to be of type {constraints['kind']}, not type EditableListPane!"
            if constraints['kind'] == 'text':
                right_field = WrappedLabel(grid, text=constraints['initial'])
                right_field.grid(column=1, row=row_num, sticky=tk.W, columnspan=2)
            elif constraints['kind'] == Path:
                right_field = WrappedEntry(grid, width=40)
                right_field.grid(column=1, row=row_num, sticky=(tk.W + tk.E))
                choose_file_button = ttk.Button(grid, text="Choose ...", command=fill_selected_file_path_button_factory(right_field))
                choose_file_button.grid(column=2, row=row_num, sticky=(tk.W + tk.E))
            elif constraints['kind'] == 'pathdir':
                right_field = WrappedEntry(grid, width=40)
                right_field.grid(column=1, row=row_num, sticky=(tk.W + tk.E))
                choose_file_button = ttk.Button(grid, text="Choose ...", command=fill_selected_directory_path_button_factory(right_field))
                choose_file_button.grid(column=2, row=row_num, sticky=(tk.W + tk.E))
            elif constraints['kind'] == list:
                assert constraints['validator'] is None, f"Item {name} requested from DataGetter is a ListBox, but was passed a VALIDATOR function, which is not allowed!"
                assert isinstance(constraints['initial'], Iterable), f"Item {name} requested from DataGetter is supposed to be a Combobox, but specified Combobox options don't make sense"
                assert len(constraints['initial']) >= 1, f"Item {name} is supposed to be a ListBox, but fewer than one option were provided to the constructor!"
                right_field = WrappedCombobox(grid, height=min(5, len(constraints['initial'])), exportselection=False)
                right_field['values'] = constraints['initial']
                right_field.state(['readonly'])
                right_field.bind('<<ComboboxSelected>>', lambda *args: right_field.selection_clear())
                right_field.grid(column=1, row=row_num, sticky=(tk.W + tk.E), columnspan=2)
            elif constraints['kind'] in (float, int):
                right_field = WrappedEntry(grid, width=16)
                right_field.grid(column=1, row=row_num, sticky=tk.W, columnspan=2)
                if not focus_given:
                    right_field.focus_set()
                    focus_given = True
            elif constraints['kind'] == str:
                right_field = WrappedEntry(grid, width=40)
                right_field.grid(column=1, row=row_num, sticky=(tk.W + tk.E), columnspan=2)
                if not focus_given:
                    right_field.focus_set()
                    focus_given = True
            elif constraints['kind'] == bool:
                right_field = WrappedCheckbutton(grid)
                right_field.grid(column=1, row=row_num, sticky=tk.W, columnspan=2)
            elif constraints['kind'] == ProcessingParameterPane:
                right_field = ProcessingParameterPane(grid)
                right_field.grid(column=1, row=row_num, sticky=(tk.W + tk.E), columnspan=2)
                if not focus_given:
                    right_field.params_field.focus_set()
                    focus_given = True
            elif constraints['kind'] == FileTaggerPane:
                right_field = FileTaggerPane(grid, suppress_label=True)
                right_field.grid(column=1, row=row_num, sticky=(tk.W + tk.E), columnspan=2)
                if not focus_given:
                    right_field.params_field.focus_set()
                    focus_given = True
            elif constraints['kind'] == DataGetter:
                right_field = SwitchableDataGetter(parent=self, data_needed=constraints['initial'])
                right_field.grid(column=1, row=row_num, sticky=(tk.W + tk.E), columnspan=2)
            elif constraints['kind'] == EditableListPane:
                addfunc = constraints['addfunc'] if ('addfunc' in constraints) else None
                right_field = EditableListPane(parent=grid, items=[str(i) for i in constraints['initial']],
                                               addfunc=addfunc)
                right_field.grid(column=1, row=row_num, sticky=(tk.W + tk.S + tk.E + tk.N), columnspan=2)
            else:
                raise RuntimeError(f"DataGetter was requested to get data of type {constraints['kind']} for field "
                                   f"{name}; no idea how to comply!")
            if constraints['tooltip']:
                constraints['tooltip'] = Tooltip(right_field, constraints['tooltip'])
            if ('initial' in constraints) and (constraints['initial'] is not None):
                if isinstance(constraints['initial'], str) and (isinstance(constraints['kind'], type)) and (constraints['kind'] != str):
                    try:
                        _ = constraints['kind'](constraints['initial'])
                    except (ValueError,):
                        raise RuntimeError(f'DataGetter was requested to get data of type {constraints["kind"]} for '
                                           f'label {name} but passed incompatible initial value {constraints["initial"]}!')
                if do_validate_defaults:
                    if (constraints['validator']) and (not constraints['validator'](constraints['initial'])):
                        raise RuntimeError(f"DataGetter was passed default value {constraints['initial']} for label "
                                           f"{name}, but that value doesn't validate!")
                if constraints['kind'] == bool:
                    right_field._setval(bool(constraints['initial']))
                elif constraints['kind'] == list:
                    right_field.current(0)
                elif constraints['kind'] not in (EditableListPane, 'text'):
                    right_field.insert(0, str(constraints['initial']))
            constraints['widget'] = right_field         # keep a reference to the created widget
            self.data_needed[name] = constraints        # we've been working with a modified copy. Copy it back.
            grid.rowconfigure(row_num, weight=1)
        grid.columnconfigure(1, weight=1)

    def validate_data(self) -> bool:
        """Validates that the data in the dialog constitutes an acceptable response. If it
        is, returns True. If it isn't, displays a message to the user and returns False.

        What "acceptable" means depends on the type of data being validated. At a minimum,
        it means that the data meets the promises made in the long docstring for the
        get_data_from_user() function, below, about what data types will be
        returned, and that any validator functions originally supplied in the
        data_needed dictionary validate the data.
        """
        for name, constraints in self.data_needed.items():
            try:
                if constraints['kind'] in (FileTaggerPane, ShellQuotedParametersPane, EditableListPane):
                    try:
                        _ = constraints['widget']._getval()
                    except (ValueError,) as errrr:
                        error_message_box(f'Cannot break the entered text "{constraints["widget"].params_field}" down into components.', None)
                        return False
                elif constraints['kind'] in ['pathdir',]:
                    _ = Path(constraints['widget']._getval())
                elif constraints['kind'] not in (bool, list, 'text'):
                    _ = constraints['kind'](constraints['widget']._getval())
            except (ValueError,) as errrr:
                error_message_box(f"Parameter {name} needs to be of type {constraints['kind'].__name__}!", errrr)
                return False
            except (BaseException,) as errrr:
                error_message_box(f"Unable to complete task! The system said: {errrr}")
            if constraints['validator']:
                if not constraints['validator'](constraints['widget']._getval()):
                    return False
        return True

    def extract_data(self) -> Dict[str, Any]:
        """Extract the data encoded in the SELF pane and return it. By the time this
        function is called, the entered data has already been validated as acceptable
        by self.validate_data().
        """
        ret = dict()
        for name, constraints in self.data_needed.items():
            if constraints['kind'] in [list, 'text', FileTaggerPane, ProcessingParameterPane, EditableListPane]:
                data = constraints['widget']._getval()      # The list type has a special meaning: _getval() doesn't RETURN a list, it returns a string.
            elif constraints['kind'] == 'pathdir':
                data = Path(constraints['widget']._getval())
            else:
                data = constraints['kind'](constraints['widget']._getval())
            if constraints['masseuse']:
                data = constraints['masseuse'](data)
            ret[name] = data
        return ret

    def _getval(self) -> Dict[str, Any]:
        """Alias this to extract_data() to maintain compatibility with the
        AbstractUnifiedWidget class's expected interface.
        """
        return self.extract_data()

    def activate(self) -> None:
        """Enable all the widgets in this pane. Useful if this is a sub-pane of another
        DataGetter pane, and that pane's main controlling checkbox has just been turned
        back on: all the widgets, which were previously disabled, need to be enabled
        again.

        The exception to this rule, of course, is that if this pane itself has
        sub-panes, they themselves are only activated if their controlling checkbox is
        checked.
        """
        for i in self.data_needed.values():
            i['widget'].activate()

    def deactivate(self) -> None:
        """Disable all widgets in this pane. Useful if this is a sub-pane of another
        DataGetter pane, and that pane's main controlling checkbox has just been turned
        off: all the widgets need to be set to "disabled" status.
        """
        for i in self.data_needed.values():
            i['widget'].deactivate()


class SwitchableDataGetter(ttk.Frame, AbstractUnifiedWidget):
    """A DataGetter subclass that is "switchable" in the sense that it can be enabled
    or disabled using a checkbox that turns the whole DataGetter pane off and on.
    This allows us to have one DataGetter inside another DataGetter that is only
    enabled if a checkbox is checked: that is, it allows for an option to be turned
    on that enables sub-options to be entered if the primary option is enabled. This
    makes it possible to set up DataGetters with "do X, yes or no? If yes, how?"
    sequences.

    The switchable state starts off with the button checked if ENABLED is True, or
    disabled if ENABLED is false. DATA_NEEDED is the dictionary specifying the data
    to be requested from the user, in the same format as a regular DataGetter frame
    requires.
    """
    def __init__(self, parent: Union[ttk.Frame, tk.Toplevel, tk.Tk],
                 data_needed: Dict[str, Any],
                 *pargs,
                 enabled: bool = True,
                 **kwargs):
        ttk.Frame.__init__(master=parent, *pargs, **kwargs)
        self.checkbox = WrappedCheckbutton(self)
        self.checkbox._setval(enabled)
        self.checkbox.grid(row=0, column=0)
        self.embedded_pane = DataGetter(parent=self, data_needed=data_needed)
        self.embedded_pane.grid(row=1, column=0)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

    def toggle_activation(self) -> None:
        """Callback for the checkbox embedded in the widget: when the box is checked
        or unchecked, activates or deactivates the embedded DataGetter pane.
        """
        if self._getval():
            self.activate()
        else:
            self.deactivate()

    def _getval(self) -> Union[Literal[False], Dict[str, Any]]:
        if self.checkbox._getval():
            return self.embedded_pane._getval()
        else:
            return False

    def activate(self) -> None:
        """Pass the activation request onto the embedded DataGetter pane.
        """
        self.embedded_pane.activate()

    def deactivate(self) -> None:
        """Pass the deactivation request onto the embedded DataGetter pane.
        """
        self.embedded_pane.deactivate()


def get_data_from_user(data_needed: Dict[str, dict],
                       window_title: Optional[str] = "Parameters",
                       supers: Optional[Iterable[Type[type]]] = (),
                       ) -> Union[bool, Dict[str, Any]]:
    """Get some information, specified by the DATA_NEEDED dictionary (format described
    below), from the user. This is a general routine that assembles a query pane
    specifying what information is needed and how to present it; the structure of
    the data is described below. It assembles a general dialog box, shows it to the
    user, validates it, and then returns the requested data. It also handles user
    interactions along the way. Returns False if the user cancels the operation.

    If SUPERS is specified, it must be a list of mix-in classes used to make the
    data-requesting dialog. This allows the window to be customized by making it
    possible for, say, BasicWindowMessagingMixIn to intervene in the window's
    behavior. However, the current underlying structure of the window is not
    particularly amenable to being mucked about with by mix-in classes. (# FIXME)

    In any case, to add additional superclasses to the dialog window, simply specify
    them as, say, supers=(BWMImplementationMixIn, AnotherMixIn). In that case,
    those classes will be added to the base class in the superclass list of the
    class instantiated to create the dialog window. That list of classes must
    contain all of the needed implementation code to do what it does (and therefore
    using BasicWindowMessagingMixIn directly is a bad idea, because it is an
    abstract class that expects to have some methods overridden. Instead of being
    used, it should be subclassed by a class that overrides its abstract methods).

    The data_needed dictionary:
        { 'label':
            { 'kind': type,         # currently allowed: float, int, str, bool, list, Path, FileTaggerPane,
                                        # ProcessingParameterPane, EditableListPane, and the strings "text" and
                                        # "pathdir"
              'validator': func,    # described below; None is also a valid option.
              'initial': value,     # initial value for this label. Need not be specified.
              'masseuse': func,     # a function that, if present, is called to "massage" the entered data as the last
                                        # step in data extraction; useful, to override automatic type coercion that the
                                        # DataGetter pane normally already does. (This will still happen; but the
                                        # 'masseuse' function will have the final say in what the data looks like.)
                                        # Not called during validation; only called when extracting values from the
                                        # pane, when validation has already succeeded. Need not be present.
              'addfunc': func,      # only for EditableListPane: a function that returns a new value to add to the
                                        # list after the currently selected item. Specifying None is equivalent
                                        # to not supplying the parameter at all.
            },
          'another label':
            [another dictionary],
          [...]
        }

    The function assembles a pane to request the data and validates that it is of
    the requested type, or can be coerced to the specified type, before returning it
    (after type coercion, if necessary).

    If 'kind' is the list type, then the 'initial' key *must* be specified, and must
    be a list. A combobox showing stringified versions of the elements of that list
    will be presented to the user, who will be made to choose exactly one item. The
    returned value will be a string regardless of the types of the items originally
    in the list. Validator functions (see below) are not allowed for list items.

    If 'kind' is the Path type, an interface for selecting a file will be presented,
    giving both a "choose file ..." selection button on an entry widget allowing the
    user to enter a full pathname. Automatic validation is performed (without
    needing to provide an additional validator function) to ensure that the data
    entered is a path to an actually existing regular file (or something that can be
    resolved to one, such as a valid symlink pointing to an actually existing
    regular file).

    If 'kind' is the (case-sensitive) string "pathdir", then there will be an
    interface for selecting a directory, much as with Path selection of individual
    files, above. Just as Path interfaces require an actually existing regular
    file, the result of a "pathdir" query must be an actually existing actual
    directory or something that Python thinks is equivalent.

    If 'kind' is the (case-sensitive) string "text", then there will be a non-
    editable label created instead of a control or text-entry field. In this case,
    'validator' must be None, and 'initial' must be the text of the label to be
    displayed. The displayed label will still have a two-column setup, like the rest
    of the dialog box, along the form of [text of 'label']: [text of 'initial']. (If
    [test of "label"] is a blank or whitespace-only string, it will be omitted, and
    so will the colon; but the resulting [text of "initial"] text will still only
    be in the second column.)  The return value for the 'text' label will be the
    contents of the 'initial' field.

    If 'kind' is the FileTaggerPane or ProcessingParameterPane types, that pane will
    be created and its relevant data will be returned.

    If 'kind' is the DataGetter class, then the "control" created will be another
    DataGetter pane that is a sub-pane of the top-level pane being created. In that
    case, the 'initial' value must be a dictionary that is a valid constructor
    dictionary for the DataGetter class. That is, it must be structured in the way
    described by this long docstring.   #FIXME! This is not yet fully implemented.

    If 'kind' is the EditableListPane class, then a multi-selection pane will be
    created, presenting the options given in the 'initial' parameter. These
    (stringified) options will be presented, in order, in a ListBox widget, next to
    a set of buttons allowing individual items to be moved up and down, or deleted.
    Optionally, an 'addfunc' parameter may be specified; if given, it must be a
    function that returns a new string to be added after the (last) currently
    selected item.

    If the VALIDATOR key is specified, that function will be called to validate the
    user's selection when the user presses OK and passed the value entered by the
    user; it should return True if the value is acceptable, or False if it is not.
    Validator functions are not allowed for list-type items; all options in the list
    are assumed to be valid selections. Validator functions returning False should
    also display a message to the user explaining what is wrong with the data
    entered by the user so that the user knows how to correct the problem.

    If 'initial' isn't specified, the default value for the type's constructor is
    used (zero, False, empty string). If it IS specified, it must pass validation
    according to the 'validator' parameter. Note that 'initial' has a different
    meaning if 'kind' is the list type: it specifies the options available in the
    combobox that is presented to the user.
    """
    assert data_needed, "No data requested in request to get_data_from_user()!"

    class DataEntryWindow(*([tk.Toplevel] + list(supers))):
        pass

    data_form_window = DataEntryWindow()
    returned_data = None

    def handle_OK():
        """Handle the OK button: destroy the window and, if there have been any changes,
        set the nonlocal EDIT_SUCCESSFUL flag so the new info can be integrated into the
        database.
        """
        nonlocal returned_data
        if data_form_window.data_input_frame.validate_data():
            returned_data = data_form_window.data_input_frame.extract_data()
            data_form_window.destroy()

    def handle_cancel():
        """Handle window-closing events that don't constitute "successful editing that
        results in changed information."
        """
        data_form_window.destroy()

    data_form_window.title(window_title)
    button_frame = ttk.Frame(data_form_window)
    ttk.Button(button_frame, text="OK", command=handle_OK).pack(side=tk.RIGHT)
    ttk.Button(button_frame, text="Cancel", command=handle_cancel).pack(side=tk.RIGHT)
    button_frame.grid(row=1, column=0, sticky=(tk.S + tk.E))
    data_form_window.data_input_frame = DataGetter(parent=data_form_window, data_needed=data_needed)
    data_form_window.data_input_frame.grid(row=0, column=0, sticky=(tk.S + tk.E + tk.W + tk.N), ipadx=15, ipady=10)
    data_form_window.columnconfigure(0, weight=1)
    data_form_window.rowconfigure(0, weight=1)
    data_form_window.bind('<Escape>', lambda e: handle_cancel())
    data_form_window.bind('<Return>', lambda e: handle_OK())
    data_form_window.lift()
    data_form_window.focus_set()
    data_form_window.grab_set()
    data_form_window.wait_window()

    if returned_data:                           # User entered valid data, then hit OK!
        return returned_data
    else:                                       # User canceled!
        return False


def get_incremental_tag_mode(which_store: 'MetadataStore') -> Iterable[Union[str, Path]]:
    """Presents the user with a dialog box asking the order in which they want to see
    files listed as those files are being incrementally_tagged. Returns a function
    that sorts a list of those files.

    The function must take a single parameter, a MetaDataStore; it must return a list of
    items to be examined, sorted in whatever way it needs to be sorted.
    """
    options = get_data_from_user(data_needed={
        'Video order': {
            'kind': list,
            'validator': None,
            'initial': ['Alphabetic', 'Random', 'By file date', 'Folder by folder', 'By video play time',
                        'By file size', 'By video frame size'],
        },
        'Reverse order': {
            'kind': bool,
            'validator': None,
            'initial': False,
        }
    })
    if not options:
        return list()
    if options['Video order'] == 'By file date':
        ret = sorted([i for i in which_store], key=lambda item: which_store[item]['file_metadata']['st_mtime'])
    elif options['Video order'] == "Alphabetic":
        ret = sorted([i for i in which_store], key=lambda item: Path(item).resolve().name)
    elif options['Video order'] == "Random":
        ret = [i for i in which_store]
        for _ in range(random.randint(4, 9)):
            random.shuffle(ret)
    elif options['Video order'] == 'Folder by folder':
        ret = sorted([i for i in which_store], key=str)
    elif options['Video order'] == 'By video play time':
        ret = [i for i in which_store]
        ret.sort(key=which_store.get_video_play_time)
    elif options['Video order'] == 'By file size':
        ret = [i for i in which_store]
        ret.sort(key=which_store.get_video_file_size)
    elif options['Video order'] == 'By video frame size':
        ret = [i for i in which_store]
        ret.sort(key=which_store.get_video_frame_size)
    else:
        raise RuntimeError("user somehow selected invalid option from 'how to sort?' Listbox!")
    if options['Reverse order']:
        ret = ret[::-1]
    return ret


def do_tag_files(which_files: Iterable[Path],
                 which_database: 'MetadataStore') -> Union[List[str], bool, None]:
    """Assemble a dialog box to ask for tags that will be applied to each file in
    WHICH_FILES. The tags are entered in a single text field, space-separated;
    POSIX-shell-like quoting allows whitespace inside of tags.

    If the user enters tags and clicks OK, returns a list of strings; these strings
    are the tags that should be applied to each file.

    If the user clicks Cancel, or leaves the field blank and clicks OK, returns
    False. (The function *never* returns the boolean value True.)

    If WHICH_FILES is empty, returns None, as a special case.
    """
    if not which_files:         # Passed an empty list? Silently do nothing.
        return

    multiple = (len(which_files) > 1)
    data = get_data_from_user(data_needed={
        '':
            {'kind': 'text',
             'validator': None,
             'initial': f"Enter tags for {'these' if multiple else 'this'} {len(which_files)} file{'s' if multiple else ''}",
             },
        "Tags to add":
            {'kind': FileTaggerPane, 'validator': None, 'initial': None},
    }, window_title=f"Enter tags ...")

    if not data:
        return False        # User canceled!
    return data['Tags to add']


class StatusBar(ttk.Label):
    default_text = "Ready."

    def __init__(self, parent: Type[tk.Widget],
                 *pargs,
                 initial_messages: Iterable[str] = ('No file open.',),
                 default_text: Optional[str] = None,
                 **kwargs):
        ttk.Label.__init__(self, parent, *pargs, **kwargs, anchor='w', relief=tk.SUNKEN)
        self.default_text = default_text or self.default_text
        self.config(font=pref('statusbar-font'))
        self.receptive = True
        self.message_queue = collections.deque(initial_messages)
        self.rotate_text_queue()

    def rotate_text_queue(self) -> None:
        """If there's any text waiting to be displayed in the status bar, display the next
        bit of text and schedule the next rotation. If there's no text waiting to be
        displayed, leave any existing text where it is.
        """
        if len(self.message_queue) == 0:
            self.receptive = True
            return
        self.config(text=self.message_queue.popleft())
        self.receptive = False
        self.after(1000 * int(pref('statusbar-delay')), self.rotate_text_queue)

    def set_text(self, what_text: str,
                 immediate: bool = False) -> None:
        """Set the text in the window's status bar to WHAT_TEXT. If IMMEDIATE is True,
        the text is displayed immediately, pre-empting any other messages that are
        waiting to be displayed, and emptying the queue of waiting status messages;
        otherwise, it is queued, and will roll in when other messages have cycled
        through already.
        """
        if immediate:
            self.config(text='')
            self.message_queue.clear()
            self.receptive = True
        self.message_queue.append(what_text)
        if self.receptive:
            self.rotate_text_queue()
        self.update_idletasks()

    def set_default_text(self, immediate: bool = False) -> None:
        """The easiest way to set the default text is to specify it as a construction
        parameter, or assign it to the relevant class-level attribute.
        """
        self.set_text(self.default_text, immediate=immediate)

    def queue_default_text(self) -> None:
        """Convenience function: more self-documenting code.
        """
        self.set_default_text(False)


# Here follows a series of classes used to display graphical information.
class ScrolledCanvas(tk.Canvas):
    """A scrollable frame, based on TKinter's Canvas widget. Based largely on Mark
    Lutz's example in *Programming Python*, 4th ed., ch. 11, p. 723ff.
    """

    def __init__(self, container: ttk.Frame, *pargs, **kwargs):
        tk.Canvas.__init__(self, master=container, *pargs, **kwargs)
        self.config(borderwidth=0)
        self.vbar = ttk.Scrollbar(container)
        self.hbar = ttk.Scrollbar(container, orient='horizontal')
        self.vbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.hbar.pack(side=tk.BOTTOM, fill=tk.X)
        self.pack(side=tk.TOP, fill=tk.BOTH, expand=tk.YES)
        self.vbar.config(command=self.yview)
        self.hbar.config(command=self.xview)
        self.config(yscrollcommand=self.vbar.set)
        self.config(xscrollcommand=self.hbar.set)


class GraphicDisplayWindow(tk.Toplevel, BasicWindowMessagingMixIn):
    """A window for displaying graphics -- not used directly by the main code, but
    useful for visualizations, etc.

    Based largely on sample code in Mark Lutz's *Programming Python*, 4th ed.,
    pp. 724ff.
    """
    def __init__(self, parent: Union[tk.Tk, tk.Toplevel, ttk.Frame, None],
                 image_location: Union[Path, str],
                 title: str,
                 forcesize: Tuple[int, int] = (),
                 *pargs, **kwargs):
        tk.Toplevel.__init__(self, master=parent, *pargs, **kwargs)
        self.title(title)
        self.zoom_factor = 1.0
        self.make_top_level_menus()
        self.make_early_widgets()
        self.canvas = ScrolledCanvas(self)
        self.set_image_from_file(image_location, forcesize)
        # self.graphic_object = PictureFrame(parent=self.canvas, image_loc=image_location)
        # self.graphic_object.pack(side=tk.TOP, fill=tk.BOTH, expand=tk.YES)
        self.canvas.pack(side=tk.TOP, fill=tk.BOTH, expand=tk.YES)
        # self.graphic_object.image_panel.draw()
        self.protocol("WM_DELETE_WINDOW", self.handle_close)
        self.focus()
        # FIXME: Lutz's code binds various events here for UI usability purposes. Implement at least some of this.

    def set_image_from_file(self, image_location: Path,
                            forcesize: Tuple[int, int] = ()) -> None:
        """Set the image in this window to be the image specified by IMAGE_LOCATION.
        Then draw the image.
        """
        assert isinstance(image_location, Path)
        self.image_location = image_location
        self.original_image = Image.open(self.image_location)  # the original, never-touched copy of the image.
        self.working_image_copy = Image.open(self.image_location)  # The working copy of the image.
        self.drawImage(forcesize)

    def make_early_widgets(self) -> None:
        """Does nothing. Subclasses can override this method to put widgets in the window
        before other widgets are constructed.
        """
        pass

    def drawImage(self, forcesize: Tuple[int, int] = ()) -> None:
        """Actually draw the image. If FORCESIZE is specified, the image is drawn to that
        exact (w, h) size; otherwise, a reasonable size is computed.
        """
        self.save_photo = ImageTk.PhotoImage(self.working_image_copy)
        scrwide, scrhigh = forcesize or self.maxsize()
        imgwide = self.save_photo.width()
        imghigh = self.save_photo.height()

        fullsize = (0, 0, imgwide, imghigh)
        viewwide = min(imgwide, scrwide)
        viewhigh = min(imghigh, scrhigh)

        canvas = self.canvas
        canvas.delete('all')
        canvas.config(height=viewhigh, width=viewwide)
        canvas.config(scrollregion=fullsize)
        canvas.create_image(0, 0, image=self.save_photo, anchor=tk.NW)

        if imgwide <= scrwide and imghigh <= scrhigh:
            self.state('normal')
        elif sys.platform[:3] == 'win':
            self.state('zoomed')

    def sizeToDisplaySide(self, scaler: Callable) -> None:
        """Uses SCALER to reize the image to its new size, then draws the image in its
        canvas. Selects an appropriate filtering algorithm. Updates the
        .working_image_copy of the image, not the no-touch original.
        """
        scrwide, scrhigh = self.maxsize()
        imgwide, imghigh = self.working_image_copy.size
        newwide, newhigh = scaler(scrwide, scrhigh, imgwide, imghigh)
        if (newwide * newhigh < imgwide * imghigh):
            filter = Image.ANTIALIAS
        else:
            filter = Image.BICUBIC
        self.working_image_copy = self.working_image_copy.resize((newwide, newhigh), filter)
        self.drawImage()

    def onSizeToDisplayHeight(self, event: tk.Event) -> None:
        """Resize, fitting to the computed new height of the embedded canvas.
        """
        def scaleHigh(scrwide: numbers.Number,
                      scrhigh: numbers.Number,
                      imgwide: numbers.Number,
                      imghigh: numbers.Number) -> Tuple[numbers.Number, numbers.Number]:
            newhigh = scrhigh
            newwide = int(scrhigh * (imgwide / imghigh))
            return (newwide, newhigh)

        self.sizeToDisplaySide(scaleHigh)

    def onSizeToDisplayWidth(self, event: tk.Event) -> None:
        """Resize, fitting ot the computed new width of the embedded canvas.
        """
        def scaleWide(scrwide: numbers.Number,
                      scrhigh: numbers.Number,
                      imgwide: numbers.Number,
                      imghigh: numbers.Number) -> Tuple[numbers.Number, numbers.Number]:
            newwide = scrwide
            newhigh = int(scrwide * (imghigh / imgwide))
            return (newwide, newhigh)

        self.sizeToDisplaySide(scaleWide)

    def zoom(self, delta: float) -> None:
        """Zoom in or out, based on the value of DELTA, the amount to apply geometrically
        to SELF's current .zoom_factor. Typical values for DELTA are 0.9 or 1.1.
        """
        wide, high = self.original_image.size
        self.zoom_factor = self.zoom_factor * delta
        if self.zoom_factor < 1.0:
            filter = Image.ANTIALIAS
        else:
            filter = Image.BICUBIC
        self.working_image_copy = self.original_image.resize(
            (int(wide * self.zoom_factor), int(high * self.zoom_factor)), filter)
        self.drawImage()

    def onZoomIn(self,
                 event: Optional[tk.Event] = None,
                 incr: float = 0.1) -> None:
        """High-level hook to be called to handle resizing when zooming in.
        """
        self.zoom(1.0 + incr)

    def onZoomOut(self,
                  event: Optional[tk.Event] = None,
                  decr: float = 0.1) -> None:
        """High-level hook to be called to handle resizing when zooming out.
        """
        self.zoom(1.0 - decr)

    def png_export(self) -> None:
        """Export the visualization as a PNG file.
        """
        filename = tk.filedialog.asksaveasfilename(parent=self)
        if filename:
            Path(filename).write_bytes(self.image_location.read_bytes())

    def make_file_menu(self, top_level_menu: tk.Menu) -> None:
        """Add a File menu with very basic options: Save As and Close.
        """
        file_menu = tk.Menu(top_level_menu, tearoff=pref('allow-tearoffs'))
        file_menu.add_command(label="Save image ...", command=self.png_export)  # , accelerator="Ctrl+N")
        file_menu.add_separator()
        file_menu.add_command(label="Close", command=self.handle_close, accelerator="Ctrl+W")
        file_menu.bind_all("<Control-w>", lambda *a: self.handle_close())
        top_level_menu.add_cascade(label="File", menu=file_menu)

    def make_edit_menu(self, top_level_menu: tk.Menu) -> None:
        """Currently, this method does nothing, but we'll eventually want to be able to
        copy the visualization to the clipboard.
        """
        pass

    def make_view_menu(self, top_level_menu: tk.Menu) -> None:
        """Make a 'View' menu for the visualization window.
        """
        view_menu = tk.Menu(top_level_menu, tearoff=pref('allow-tearoffs'))
        view_menu.add_command(label="Zoom in", command=self.onZoomIn)  # , accelertor="Ctrl-+"
        view_menu.bind_all("<Control-plus>", lambda *a: self.onZoomIn())
        view_menu.add_command(label="Zoom out", command=self.onZoomOut)  # , accelerator="Ctrl+-"
        view_menu.bind_all("<Control-minus>", lambda *a: self.onZoomOut())
        top_level_menu.add_cascade(label="View", menu=view_menu)

    def make_top_level_menus(self):
        """Create the top-level menu for this window.
        """
        top_level_menu = tk.Menu(self)
        self.config(menu=top_level_menu)
        self.make_file_menu(top_level_menu)
        self.make_edit_menu(top_level_menu)
        self.make_view_menu(top_level_menu)

    def handle_close(self) -> None:
        """Handle the window-closing event by destroying the window. Subclasses may need to
        delete temporary files or remove the window from the MainWindow's subwindows
        list, or do other clean-up, before inheriting from the superclass.
        """
        self.destroy()

    # Now, the application-events handling mechanism.
    def EVENT_file_deleted(self, which_file: Path) -> None:
        """If the file we're displaying was deleted, destroy the window.
        """
        assert isinstance(which_file, Path)

        which_file = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, which_file)
        if which_file == self.image_location:
            self.handle_close()

    def EVENT_filename_changed(self, old_name: Path,
                               new_name: Path) -> None:
        assert isinstance(old_name, Path)
        assert isinstance(new_name, Path)
        if old_name.samefile(self.image_location):
            self.image_location = new_name

    def EVENT_file_tags_change(self, which_file: Path) -> None:
        """Nothing to do here: we don't deal with file tags in any way.
        """
        assert isinstance(which_file, Path)        # intentionally ignore this event

    def EVENT_file_change_on_disk(self, which_file: Path) -> None:
        """If the file we're displaying changed on disk, reload it.
        """
        assert isinstance(which_file, Path)

        which_file = utils.relative_to_with_name(self.parent_window.displayed_database.file_location, which_file)
        if which_file == self.image_location:
            self.set_image_from_file(image_location=self.image_location)

    def EVENT_file_processing_parameters_change(self, which_file: Path) -> None:
        """Nothing to do here: we don't deal with file processing parameters.
        """
        assert isinstance(which_file, Path)        # intentionally ignore this event


def get_video_thumbnail(which_video: Union[str, Path],
                        try_hard: bool = False) -> Union[Path, Type[BaseException]]:
    """Given WHICH_VIDEO, a Path (or string representation of a path) to a video file
    that ffmpeg can process, generate a thumbnail in an OS-appropriate temporary
    directory. If TRY_HARD is True, instructs ffmpeg to put extra effort into
    finding a better thumbnail even if it takes longer. Otherwise, just uses a
    random frame.

    Returns a Path to that thumbnail file, which the calling code is responsible for
    deleting if deletion is important.
    """
    tempdir = Path(tempfile.gettempdir())
    rendered_image_path = None
    while not rendered_image_path:  # Not totally immune to race conditions, but should make them pretty unlikely
        new_path = tempdir / str(Path(str(uuid.uuid4())).with_suffix('.png'))
        if not new_path.exists():
            rendered_image_path = new_path
    arguments = [pref('ffmpeg_loc'), '-ss', str(random.random() * 0.8 * fu.video_duration_from_ffprobe(which_video)), '-i', str(which_video)]
    if try_hard:
        arguments += ['-vf', "thumbnail"]
    arguments += ['-frames:v', '1', str(rendered_image_path)]
    try:
        completed = subprocess.run(arguments, stderr=subprocess.STDOUT, stdout=subprocess.PIPE, universal_newlines=True)
        if completed.returncode:
            raise RuntimeError(f"Got non-zero return code {completed.returncode} from ffmpeg! It said: {completed.stdout}.")
        if not rendered_image_path.exists():
            raise RuntimeError("Asked ffmpeg to produce a thumbnail, but it was unable to!")
    except (Exception,) as errrr:
        return errrr
    return rendered_image_path


def get_video_trim_size(parent_window: Union[Type[tk.Tk], Type[tk.Toplevel], Type[ttk.Frame], None],
                        video_location: Union[Path, str]
                        ) -> utils.Rect:
    """Display a graphical window with a video thumbnail, allowing the user to click
    and crag to choose a cropping rectangle to apply, on the next processing run, to
    the video at VIDEO_LOCATION. PARENT_WINDOW is the parent window for the window
    to be created.

    IF canceled, returns None; otherwise, returns a Rect indicating the crop dimensions
    relative to the video frame.

    # FIXME: try guessing initial cropping rectangle with ffmpeg -cropdetect!
    See https://www.bogotobogo.com/FFMpeg/ffmpeg_cropdetect_ffplay.php
    """
    assert video_location
    ret = None

    class TrimVideoSelectionWindow(GraphicDisplayWindow):
        """Display a thumbnail of a particular video and allow the user to drag to select
        a rectangular area that will be used as the boundaries at which the video file
        will be trimmed.

        #FIXME: Currently we disable zooming in/out on these windows, but it would be
        better to allow it.
        """
        def __init__(self, parent: Union[tk.Tk, tk.Toplevel, ttk.Frame, None],
                     video_location: Union[Path, str],
                     title: str,
                     *pargs, **kwargs):
            self.which_video = video_location
            image_location = get_video_thumbnail(video_location, True)
            GraphicDisplayWindow.__init__(self, parent=parent, image_location=image_location, title=title,
                                          *pargs, **kwargs)

            self.canvas.bind('<ButtonPress-1>', self.start_dragging)
            self.canvas.bind('<B1-Motion>', self.grow_selection)
            self.selection_rect = None              # An ID on self.canvas.
            self.selection_rect_begin = None

        def get_coordinates(self) -> Tuple[int, int, int, int]:
            """Return a (T, L, B, R) tuple of the selection coordinates represented in the
            window.
            """
            return tuple(int(n._getval()) for n in [self.coords['top'], self.coords['left'], self.coords['bottom'], self.coords['right']])

        def handle_OK(self) -> None:
            nonlocal ret
            ret = utils.Rect.from_tlbr(*self.get_coordinates())
            self.destroy()

        def handle_cancel(self) -> None:
            self.destroy()

        def handle_new_thumbnail(self) -> None:
            """Get a new thumbnail for the video being cropped. Display the new thumbnail.
            Delete the file for the previous thumbnail.
            """
            old_thumb = self.image_location
            try:
                tries, new_thumb = 0, None
                while not isinstance(new_thumb, Path):
                    new_thumb = get_video_thumbnail(self.which_video)
                    if not isinstance(new_thumb, Path):
                        tries += 1
                        if tries > 10:
                            print(f"Unable to get a thumbnail for {self.which_video}! The most recent error is:\n\n{new_thumb}")
                            self.destroy()
                            return
                self.set_image_from_file(new_thumb)
            finally:
                if old_thumb and old_thumb.exists():
                    old_thumb.unlink()
                if self.selection_rect:
                    self.draw_sel_rect_from_coords()

        def check_coords_entry_validity(self, event: tk.Event, which_entry: WrappedEntry):
            if not hasattr(which_entry, 'prev_value'):
                which_entry.prev_value = '0'
            try:
                _ = int(which_entry._getval())
                which_entry.prev_value = which_entry._getval().strip()
            except (ValueError,):
                which_entry._setval(which_entry.prev_value)
                return
            y1, x1, y2, x2 = self.get_coordinates()
            self.set_coords_entries(utils.Rect(utils.Point(x1, y1), utils.Point(x2, y2)))
            self.draw_sel_rect_from_coords()

        def make_early_widgets(self) -> None:
            """Put a button or two on the bottom of the window before other widgets are built.
            """
            bottom_pane = ttk.Frame(self)
            bottom_pane.pack(side=tk.BOTTOM, expand=tk.YES, fill=tk.X)
            ttk.Button(bottom_pane, text="New thumbnail", command=self.handle_new_thumbnail).grid(column=0, row=0, sticky=(tk.W + tk.S + tk.E + tk.N))
            ttk.Button(bottom_pane, text="Zoom in", command=not_implemented_GUI).grid(column=1, row=0, sticky=(tk.W + tk.S + tk.E + tk.N))
            ttk.Button(bottom_pane, text="Zoom out", command=not_implemented_GUI).grid(column=2, row=0, sticky=(tk.W + tk.S + tk.E + tk.N))

            coords = {'top': WrappedEntry(bottom_pane, width=8),
                      'left': WrappedEntry(bottom_pane, width=8),
                      'bottom': WrappedEntry(bottom_pane, width=8),
                      'right': WrappedEntry(bottom_pane, width=8)}
            self.coords = coords
            for w in coords.values():
                w.bind('<FocusOut>', lambda e, widg=w: self.check_coords_entry_validity(e, widg))
            ttk.Label(bottom_pane, text="T").grid(column=10, row=0, sticky=(tk.S + tk.E + tk.N))
            coords['top'].grid(column=11, row=0, sticky=(tk.W + tk.S + tk.N))
            ttk.Label(bottom_pane, text="L").grid(column=12, row=0, sticky=(tk.S + tk.E + tk.N))
            coords['left'].grid(column=13, row=0, sticky=(tk.W + tk.S + tk.N))
            ttk.Label(bottom_pane, text="B").grid(column=14, row=0, sticky=(tk.S + tk.E + tk.N))
            coords['bottom'].grid(column=15, row=0, sticky=(tk.W + tk.S + tk.N))
            ttk.Label(bottom_pane, text="R").grid(column=16, row=0, sticky=(tk.S + tk.E + tk.N))
            coords['right'].grid(column=17, row=0, sticky=(tk.W + tk.S + tk.N))

            ttk.Label(bottom_pane, text="color: ").grid(column=18, row=0, sticky=(tk.S + tk.E + tk.N))
            self.current_color = 'black'
            self.current_color_widget = WrappedEntry(bottom_pane, width=12)
            self.current_color_widget.grid(column=19, row=0, sticky=(tk.W + tk.S + tk.N))
            self.current_color_widget._setval(self.current_color)
            self.current_color_widget.bind('<FocusOut>', self.validate_and_change_selection_color)

            ttk.Button(bottom_pane, text="OK", command=self.handle_OK).grid(column=30, row=0, sticky=(tk.W + tk.S + tk.E + tk.N))
            ttk.Button(bottom_pane, text="Cancel", command=self.handle_cancel).grid(column=31, row=0, sticky=(tk.W + tk.S + tk.E + tk.N))

            for r in (10, 19):
                bottom_pane.columnconfigure(r, weight=1)

        def validate_and_change_selection_color(self, event: tk.Event) -> None:
            """Callback that handles the focus-leaving-the-selection-color-chooser-widget
            event.
            """
            new_color = self.current_color_widget._getval().strip()
            try:
                self.canvas.winfo_rgb(new_color)        # Throw a TclError if new_color isn't a recognized color name
            except (tk.TclError,):
                # Color name unknown? Reset the widget's text to the previously understood color
                self.current_color_widget._setval(self.current_color)
                return
            if new_color == self.current_color:
                return

            self.current_color = new_color
            if self.selection_rect:
                self.canvas.itemconfig(self.selection_rect, outline=new_color)
            else:
                self.set_coords_entries(utils.Rect(utils.Point(0, 0), utils.Point(self.canvas.winfo_width(), self.canvas.winfo_height())))
                self.draw_sel_rect_from_coords()

        def start_dragging(self, event: tk.Event) -> None:
            """Handle the beginning of a trim selection.
            """
            self.selection_rect_begin = event
            if self.selection_rect:
                self.canvas.delete(self.selection_rect)
            self.selection_rect = None

        def grow_selection(self, event: tk.Event) -> None:
            """Handle mouse movement while the button is held down by updating the
            selection rectangle and the displayed coordinates.
            """
            if self.selection_rect:
                self.canvas.delete(self.selection_rect)
            self.set_coords_entries(utils.Rect(self.selection_rect_begin, event))
            self.draw_sel_rect_from_coords()

        def draw_sel_rect_from_coords(self) -> None:
            """Draw the selection rectangle based on the contents of the .coords dictionary.
            Erase any existing rectangle. Update the self.selection_rect attribute as
            necessary.
            """
            if self.selection_rect:
                self.canvas.delete(self.selection_rect)
            y1, x1, y2, x2 = self.get_coordinates()
            self.selection_rect = self.canvas.create_rectangle(x1, y1, x2, y2, fill=None, width=5, outline=self.current_color)

        def set_coords_entries(self, the_coords: utils.Rect):
            """Set the entries in the .coords Entry fields to the coordinates in the
            THE_COORDS Rect.
            """
            self.coords['top']._setval(the_coords.top)
            self.coords['left']._setval(the_coords.left)
            self.coords['bottom']._setval(the_coords.bottom)
            self.coords['right']._setval(the_coords.right)

        def make_top_level_menus(self) -> None:
            """Don't inherit from the superclass. Don't do anything. There is no menu bar here.
            """
            pass

        def zoom(self, delta: float) -> None:
            """Don't inherit from the superclass. Don't do anything. We don't zoom in or out in
            these windows.
            """
            pass

        # and handlers for the BasicWindowMessagingMixIn
        def EVENT_file_deleted(self, which_file: Path) -> None:
            """If the file we're displaying was deleted, destroy the window.
            """
            assert isinstance(which_file, Path)
            if which_file.samefile(self.which_video):
                self.handle_cancel()

        def EVENT_filename_changed(self, old_name: Path,
                                   new_name: Path) -> None:
            """If the name of the video we're displaying has been updated, or the
            current image thumbnail, update our references to it.
            """
            assert isinstance(old_name, Path)
            assert isinstance(new_name, Path)

            if old_name.samefile(self.which_video):
                self.which_video = new_name
                self.handle_new_thumbnail()
            if old_name.samefile(self.image_location):
                self.handle_new_thumbnail()

        def EVENT_file_tags_change(self, which_file: Path) -> None:
            """Nothing to do here: we don't deal with file tags in any way.
            """
            assert isinstance(which_file, Path)     # intentionally ignore this event

        def EVENT_file_change_on_disk(self, which_file: Path) -> None:
            """If the file we're displaying changed on disk, reload it.
            """
            assert isinstance(which_file, Path)     # probably, we need not do anything here.
            # If the user needs to, they can force re-creating the thumbnail with a button.

        def EVENT_file_processing_parameters_change(self, which_file: Path) -> None:
            """Nothing to do here: we don't deal with file processing parameters.
            """
            assert isinstance(which_file, Path)     # intentionally ignore this event

    box = TrimVideoSelectionWindow(parent=parent_window, video_location=video_location, title=f"Set trim size for {video_location.name}")
    box.lift()
    box.focus_set()
    box.grab_set()
    box.wait_window()
    return ret


class DatabaseInfoWindow(tk.Toplevel):
    """A window that presents an overview of database info, including allowing editing
    of certain metadata.
    """
    def __init__(self, which_database: 'MetadataStore',
                 parent_window: Union[tk.Tk, tk.Toplevel, 'MainWindow']):
        tk.Toplevel.__init__(self)
        self.parent_window = parent_window
        self.which_database = which_database
        self.protocol("WM_DELETE_WINDOW", self.do_close)

        # now, make the window's widgets
        content = ttk.Frame(self, padding=5)

        ttk.Label(content, text="Location: ").grid(row=0, column=0, sticky=tk.E)
        self.location_label = ttk.Label(content)
        self.location_label.grid(row=0, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Created: ").grid(row=1, column=0, sticky=tk.E)
        self.when_created_label = ttk.Label(content)
        self.when_created_label.grid(row=1, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Files tracked: ").grid(row=2, column=0, sticky=tk.E)
        self.num_files_tracked_label = ttk.Label(content)
        self.num_files_tracked_label.grid(row=2, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Queued for processing: ").grid(row=3, column=0, sticky=tk.E)
        self.num_to_process_label = ttk.Label(content)
        self.num_to_process_label.grid(row=3, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Incrementally tagged: ").grid(row=4, column=0, sticky=tk.E)
        self.tagged_files_label = ttk.Label(content)
        self.tagged_files_label.grid(row=4, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Unique tags: ").grid(row=6, column=0, sticky=tk.E)
        self.num_tags_label = ttk.Label(content)
        self.num_tags_label.grid(row=6, column=1, sticky=tk.W)

        self.tracks_videos_checkbutton = WrappedCheckbutton(content, text="Tracks videos")
        self.tracks_videos_checkbutton.grid(row=7, column=1, sticky=tk.W, columnspan=3)

        self.tracks_audio_checkbutton = WrappedCheckbutton(content, text="Tracks audio files")
        self.tracks_audio_checkbutton.grid(row=8, column=1, sticky=tk.W, columnspan=3)

        self.tracks_other_checkbutton = WrappedCheckbutton(content, text="Tracks other files")
        self.tracks_other_checkbutton.grid(row=9, column=1, sticky=tk.W, columnspan=3)

        ttk.Label(content, text="Database title: ").grid(row=10, column=0, sticky=tk.E)
        self.db_title_entry = WrappedEntry(content, width=80)
        self.db_title_entry.insert(0, self.which_database.metadata['database title'])
        self.db_title_entry.grid(row=10, column=1, sticky=(tk.W + tk.E), columnspan=3)

        ttk.Label(content, text="Database maintainer: ").grid(row=11, column=0, sticky=tk.E)
        self.db_maintainer_entry = WrappedEntry(content, width=80)
        self.db_maintainer_entry.insert(0, self.which_database.metadata['database maintainer'])
        self.db_maintainer_entry.grid(row=11, column=1, sticky=(tk.W + tk.E), columnspan=3)

        ttk.Label(content, text="Database description: ").grid(row=12, column=0, sticky=tk.E)
        self.db_desc_entry = WrappedText(content, width=80, height=10)
        self.db_desc_entry.insert(tk.END, self.which_database.metadata['database description'])
        self.db_desc_entry.grid(row=12, column=1, sticky=(tk.W + tk.E), columnspan=3)

        ttk.Button(content, text="Cancel", command=self.handle_cancel).grid(row=100, column=2, sticky=tk.E)
        ttk.Button(content, text="OK", command=self.handle_OK).grid(row=100, column=3, sticky=tk.E)

        content.columnconfigure(1, weight=1)
        content.grid(row=0, column=0, sticky=(tk.W + tk.N + tk.E + tk.S))
        self.update_displayed_data()
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.parent_window.subwindows['database info'] = self
        self.lift()
        parent_window.set_default_window_status(True)

    @status_bar_announce_bracket('Analyzing database ...')
    def update_displayed_data(self) -> None:
        """Update the database info we're displaying. Called when the dialog box is set up,
        and sometimes when data-changed events occur.
        """
        self.location_label.config(text=str(self.which_database.file_location.resolve().parent))
        self.when_created_label.config(text=self.which_database.metadata['database created'])
        self.num_files_tracked_label.config(text=str(len(self.which_database)))
        self.num_to_process_label.config(text=str(self.which_database._num_videos_to_process))
        self.tagged_files_label.config(text=f"{self.which_database._num_incrementally_tagged_files} "
                                            f"({self.which_database._num_incrementally_skipped_files} "
                                            f"temporarily skipped)")
        self.num_tags_label.config(text=str(len(self.which_database.all_tags)))
        self.tracks_videos_checkbutton._setval(self.which_database.settings['include video'])
        self.tracks_audio_checkbutton._setval(self.which_database.settings['include audio'])
        self.tracks_other_checkbutton._setval(self.which_database.settings['include others'])

    def handle_OK(self) -> None:
        """Handle the OK button in the dialog box.
        """
        re_scan_files = False
        if self.which_database.settings['include video'] != self.tracks_videos_checkbutton._getval():
            re_scan_files = True
        if self.which_database.settings['include audio'] != self.tracks_audio_checkbutton._getval():
            re_scan_files = True
        if self.which_database.settings['include others'] != self.tracks_other_checkbutton._getval():
            re_scan_files = True

        self.which_database.settings['include video'] = self.tracks_videos_checkbutton._getval()
        self.which_database.settings['include audio'] = self.tracks_audio_checkbutton._getval()
        self.which_database.settings['include others'] = self.tracks_other_checkbutton._getval()
        self.which_database.metadata['database title'] = self.db_title_entry._getval().strip()
        self.which_database.metadata['database maintainer'] = self.db_maintainer_entry._getval().strip()
        self.which_database.metadata['database description'] = self.db_desc_entry._getval().strip()

        if re_scan_files:
            if ask_yes_or_no("You have changed which types of files are being tracked in this database. Would you like "
                             "to re-scan the folders containing files and update the database?",
                             title="Update database?", parent=self):
                self.parent_window.set_window_status("Updating database ...", True, False)
                redirect_prints_to_status_bar(self.parent_window.status_bar, False,
                                              self.which_database.prune_missing_files)
                redirect_prints_to_status_bar(self.parent_window.status_bar, False,
                                              self.which_database.scan_for_new_files)
                self.parent_window.rebuild_list()
                self.parent_window.set_default_window_status(immediate=True)
            else:
                self.parent_window.set_window_status("Database not updated. Use File/Re-scan .. and File/Remove "
                                                     "missing ... to update manually.", True, True)
        self.which_database.write_data()
        self.do_close()

    def _is_changed(self) -> bool:
        """Returns True if any of the editable information in the dialog box has
        changed, or False otherwise
        """
        if self.which_database.settings['include video'] != self.tracks_videos_checkbutton._getval():
            return True
        if self.which_database.settings['include audio'] != self.tracks_audio_checkbutton._getval():
            return True
        if self.which_database.settings['include others'] != self.tracks_other_checkbutton._getval():
            return True
        if self.which_database.metadata['database title'] != self.db_title_entry._getval().strip():
            return True
        if self.which_database.metadata['database maintainer'] != self.db_maintainer_entry._getval().strip():
            return True
        if self.which_database.metadata['database description'] != self.db_desc_entry._getval().strip():
            return True
        return False

    def do_close(self) -> None:
        """Handles the window-destroying moment. Does not extract and update data. Does not
        ask the user if they want to cancel changes. Just destroys the window and
        updates the parent window's window list.
        """
        self.parent_window.subwindows['database info'] = None
        self.destroy()

    def handle_cancel(self) -> None:
        """Handle the cancel button in the dialog box (or the close-window event).
        """
        if self._is_changed() and not ask_yes_or_no("Discard changes to file data?", "Cancel?", parent=self):
            return
        self.do_close()

    def EVENT_file_deleted(self, which_file: Union[str, Path]) -> None:
        """If we've deleted a file, we need to recalculate displayed stats.
        """
        self.update_displayed_data()

    def EVENT_filename_changed(self, old_name: Union[str, Path],
                               new_name: Union[str, Path]) -> None:
        """No need to worry here, we're not displaying any file names.

        #FIXME: Unless we're moving the database itself!
        """
        pass  # intentionally ignore this event

    def EVENT_file_tags_change(self, which_file: Union[str, Path]) -> None:
        """If a file's been re-tagged, we need to recalculate displayed stats.
        """
        self.update_displayed_data()

    def EVENT_file_change_on_disk(self, which_file: Union[str, Path]) -> None:
        """If a file-s changed on disk, we may need to recalculate displayed data.
        """
        self.update_displayed_data()


# Other special-purpose window-creation code.
class BatchProcessingProgressWindow(tk.Toplevel):
    """A window used to show the progress of batch files when running in the GUI.

    When initializing, PARENT *must* be specified, and *must* be a MainWindow. This
    is not checked by the code because coding such an assert would require
    refactoring, but it's important anyway.
    """
    def __init__(self, parent, *pargs, **kwargs):
        tk.Toplevel.__init__(self, parent, *pargs, **kwargs)
        self.actual_cancel_func = None
        self.parent = parent

        # make the window's widgets
        button_pane = ttk.Frame(self)
        button_pane.pack(side=tk.BOTTOM, fill=tk.X)
        self.OK_button = ttk.Button(button_pane, text="OK", command=self.destroy)
        self.OK_button.state(['disabled'])
        self.OK_button.pack(side=tk.RIGHT, expand=tk.NO)
        self.cancel_button = ttk.Button(button_pane, text="Cancel", command=self.handle_cancel)
        self.cancel_button.pack(side=tk.RIGHT, expand=tk.NO)
        self.canceling_label = ttk.Label(self, text='')
        self.canceling_label.config(font=utils.prefs['label-font'])
        self.canceling_label.pack(side=tk.LEFT, expand=tk.NO)

        self.redirector = ThreadSafeStreamRedirector(scheduler=self.parent.scheduler, parent=self)

    def handle_cancel(self) -> None:
        self.parent.set_window_status("Canceling batch processing ...", True, False)
        if self.actual_cancel_func:
            self.actual_cancel_func()
            self.parent.set_window_status("Batch processing canceled!", True, True)
        else:
            print('\n\n\n\nWARNING: Unable to cancel batch processing!')
            print('No cancellation procedure was supplied to the batch processing dialog box!')
            print('\n(This should never happen.)\n\n\n\n')
            self.parent.set_window_status("Unable to cancel batch processing!", True, True)

    def set_cancel_func(self, func: Callable,
                        num_videos_to_process: int) -> None:
        self.actual_cancel_func = func

    def enable_OK_button(self) -> None:
        self.parent.scheduler.queue_task(self.OK_button.state, ['!disabled'])


# Miscellaneous window-launching code.
@only_if_DB_loaded
@trap_and_report_errors
def edit_database_info(main_window: 'MainWindow', event=None) -> None:
    """Display a "database info" informative box.
    """
    if main_window.subwindows['database info']:
        main_window.subwindows['database info'].lift()
    else:
        main_window.subwindows['database info'] = DatabaseInfoWindow(which_database=main_window.displayed_database,
                                                                     parent_window=main_window)


class PrefsWindow(tk.Toplevel):
    """Display and interpret a Preferences window.

    Currently, this is ugly, but at least it's there.   # FIXME
    """
    # First: this dict is used as a template to fill in DataGetter requests for individual items that use the
    # dictionary format (as opposed to the simple string format).
    data_point_template = {
        'label': None,              # key in the data_requested dictionary (becomes a label in the DataGetter pane)
        'validator': None,          # validator func (None is left as None if unspecified)
        'kind': None,               # data type; if None, infer from current prefs
        'initial': None,            # initial value passed to DataGetter; if None, infer from current prefs
    }

    # Next: this class-level dict indicates which pref() data bit goes in each notebook page. It maps
    # pane name -> list of prefs keys on that pane. Items that are simple strings are filled out by inferring
    # other information from current prefs values.

    panes = {
        'file handling':
            ['confirm_delete_db_entry', 'delete_file_with_db_entry', 'confirm_file_deletion', 'auto-play-when-tagging',
             'strippable_separators'],
        'file locations':
            [
                {'label': 'ffmpeg_loc', 'validator': executable_file_validator,
                 'kind': Path, 'masseuse': none_or_str},
                {'label': 'ffprobe_loc', 'validator': executable_file_validator,
                 'kind': Path, 'masseuse': none_or_str},
                {'label': 'nice_loc', 'validator': blank_or_executable_file_validator,
                 'kind': Path, 'masseuse': none_or_str},
                {'label': 'plugins_loc', 'validator': directory_exists_validator,
                 'kind': Path, 'masseuse': none_or_str},
                {'label': 'media-viewer', 'validator': blank_or_executable_file_validator,
                 'kind': Path, 'masseuse': none_or_str},
            ],
        "media specs":
            [
                {'label': 'known_video_types', 'kind': EditableListPane, 'addfunc': do_get_suffix},
                {'label': 'known_audio_types', 'kind': EditableListPane, 'addfunc': do_get_suffix},
                {'label': 'never_process_types', 'kind': EditableListPane, 'addfunc': do_get_suffix},
                {'label': 'deprecated_containers', 'kind': EditableListPane, 'addfunc': do_get_suffix},
                {'label': 'deprecated_audio_codecs', 'kind': EditableListPane, 'addfunc': do_get_suffix},
            ],
        'compression':
            [
                'max_postcomp_size_ratio', 'max_kush_gauge_leeway', 'kush_gauge_motion_prediction', 'video_size_factor',
                'max_video_width', 'max_video_height',
                'ffmpeg_preset', 'single_CRF_value', 'proc_file_ext',
                'default_video_codec', 'default_audio_codec'
            ],
        'batch processing':
            [
                'num_ffmpeg_threads', 'nice_value',
                {'label': 'max-consecutive-batch-errors', 'validator': blank_or_nonnegative_int_validator,
                 'kind': int, 'masseuse': none_or_int},
            ],
        'UI':
            [
                'right-click-mode', 'statusbar-delay', 'filter-delay', 'tooltip-width',
            ],
        'windows':
            [
                'window-geometry', 'default-vis-width', 'default-vis-height', 'max-windows-opened-unwarned',
            ],
        'saving and loading':
            ['UNSAFE_use_pickle_save', 'UNSAFE_allow_pickle_load', 'UNSAFE_pickle_version'],
        'advanced':
            [
                'debugging', 'allow-tearoffs',
            ],
    }

    # These prefs are in the Prefs mapping, but not editable through the GUI.
    undisplayed_prefs = [
        'statusbar-font', 'output-font', 'column-weights', 'hidden-columns', 'helper-apps',
        'title-font', 'label-font', 'small-label-font', 'tooltip-font'
    
        # This particular key is computed during startup and is not manually listed in the dict; needs to be listed
        # here to prevent the "all data points are accounted for" assertion below from choking.
        'all_processable_types'
    ]

    @classmethod
    def check_prefs_tab_validity(cls) -> None:
        """Check to be sure that every Prefs key in utils. defaults is either assigned
        to a tab, or in the undisplayed_prefs list.
        """
        known_data_points = set(cls.undisplayed_prefs)
        for tab in cls.panes:
            for item in cls.panes[tab]:
                if isinstance(item, dict):
                    known_data_points.add(item['label'])
                else:
                    assert isinstance(item, str)
                    known_data_points.add(item)
        assert known_data_points == set(utils.defaults.keys())

    def __init__(self, *pargs, **kwargs):
        self.check_prefs_tab_validity()
        tk.Toplevel.__init__(self, *pargs, **kwargs)
        self.protocol("WM_DELETE_WINDOW", self.handle_cancel)

        buttons_pane = ttk.Frame(self)
        ttk.Button(buttons_pane, text="OK", command=self.handle_OK).pack(side=tk.RIGHT)
        ttk.Button(buttons_pane, text="Cancel", command=self.handle_cancel).pack(side=tk.RIGHT)
        buttons_pane.pack(side=tk.BOTTOM, fill=tk.X, expand=tk.YES)

        self.notebook, self.tabs = ttk.Notebook(self), dict()
        for tab, datapoints in self.panes.items():
            tab_data = dict()
            for item in self.panes[tab]:
                if isinstance(item, str):
                    tab_data[item] = {'kind': type(pref(item)),
                                      'initial': pref(item),
                                      'validator': None}
                else:
                    assert isinstance(item, dict)
                    label = item['label']
                    tab_data[label] = dict(collections.ChainMap(item, self.data_point_template))
                    if not tab_data[label]['kind']:
                        tab_data[label]['kind'] = type(pref(label))
                    if not tab_data[label]['initial']:
                        tab_data[label]['initial'] = pref(label)

            self.tabs[tab] = DataGetter(parent=self.notebook, data_needed=tab_data)
            self.notebook.add(self.tabs[tab], text=tab)

        self.notebook.pack(side=tk.BOTTOM, fill=tk.BOTH, expand=tk.YES)

    def validate_data(self) -> bool:
        """Validates that the data in the dialog is acceptable. If it is, returns True.
        If the entered data does not validate, displays a dialog box and returns False

        For data to be "acceptable" means that each DataGetter tab validates its own data as
        acceptable.
        """
        for tab in self.tabs.values():
            if not tab.validate_data():
                # dialog box will already have been displayed, but bring relevant tab to the front
                self.notebook.select(tab)
                return False

        return True

    def extract_data(self) -> Dict[str, Any]:
        """Extract the data encoded in the SELF window and return it. By the time this
        function is called, the entered data has already been validated as acceptable
        by self.validate_data().
        """
        return dict(collections.ChainMap(*[tab.extract_data() for tab in self.tabs.values()]))

    def handle_OK(self) -> None:
        """Validate that the in the entered preferences data is in an acceptable format; if
        not, complain and return. If so, extract the new data, store it, and save the
        preferences data to disk.
        """
        if not self.validate_data():
            return

        changed_data = {key: value for key, value in self.extract_data().items() if value != utils.prefs[key]}
        utils.prefs.update(changed_data)
        utils.prefs.save_preferences()

        self._root().subwindows['preferences'] = None
        self.destroy()

    def handle_cancel(self) -> None:
        self._root().subwindows['preferences'] = None
        self.destroy()
