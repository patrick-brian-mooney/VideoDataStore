#!/usr/bin/env python3
# -*- coding: utf-8 -*-
""""Provides basic GUI functionality for the VideoDataStore project.
"""

import pyximport; pyximport.install()           # FIXME! decide whether we actually want to do this


import collections
import datetime
import io
import json
import os
from pathlib import Path
import platform
import pprint
import random
import shlex
import shutil
import subprocess
import sys
import threading
import typing
import webbrowser

import tkinter as tk
from tkinter import ttk
import tkinter.messagebox as tk_msgbox
import tkinter.filedialog as filedialog
import tkinter.simpledialog as simpledialog
from tkinter.dialog import Dialog
from tkinter.scrolledtext import ScrolledText


import metadata_handling as mh
import utils
from utils import pref              # Used frequently enough that the short alias is worthwhile


# Utility decorators
def only_if_DB_loaded(func: typing.Callable) -> typing.Callable:
    """A decorator for methods of the MainWindow class. It checks to see whether the
    MainWindow has a video database associated with it; if not, it prints a warning
    to stdout and returns without doing anything visible other than printing that
    warning.

    If multiple decorators are applied to a method, this should be the outermost:
    eventually, menu items will be auto-enabled and -disabled when decorated with
    this decorator. #FIXME: make that happen.
    """
    def on_call(inst: 'MainWindow', *args, **kwargs) -> typing.Any:
        assert isinstance(inst, MainWindow)
        if inst.displayed_database is not None:
            return func(inst, *args, **kwargs)
        else:
            inst.set_window_status(f"WARNING! {func.__name__} called when no database was loaded! Doing nothing ...", True, True)
    return on_call


def trap_and_report_errors(func: typing.Callable) -> typing.Callable:
    """A decorator for methods (primarily of the MainWindow class, but should be useful
    for other classes as well). It runs the FUNC method call, trapping any uncaught
    errors and reporting them by popping up a dialog box.

    This is a rough way to report errors, but it's better than nothing.
    """
    def on_call(inst: object, *args, **kwargs) -> typing.Any:
        try:
            func(inst, *args, **kwargs)
        except Exception as errrr:
            error_message_box("Unable to complete task!", errrr)
    return on_call


def not_under_windows(message: str = 'It is not possible to do that under Microsoft Windows.') -> typing.Callable:
    """A decorator for methods that are not worth bothering to try to run under Windows.
    Under windows, simply displays an error message.

    Based partly on https://www.geeksforgeeks.org/decorators-with-parameters-in-python/
    """
    def Windoze(func):
        def wrapper(*args, **kwargs):
            error_message_box(message)
        return wrapper

    def NonWindoze(func):
        def wrapper(*args, **kwargs):
            func(*args, **kwargs)
        return wrapper

    return Windoze if utils.running_under_windows() else NonWindoze


# small and medium utility functions next
def error_message_box(explanatory_text: str, system_error: typing.Optional[Exception] = None) -> None:
    """Show an error message box, reporting the system error as well.
    #FIXME: ugly dialog box.
    """
    tk_msgbox.showwarning('Error', '{}\n\nThe system said:\n{}.'.format(explanatory_text, system_error or "error not caught"))


def confirm_prompt(message: str, title: str = "Confirm") -> bool:
    """Ask the user to conform the action.
    """
    return tk_msgbox.askokcancel(title=title, message=message)


def not_implemented_GUI() -> None:
    """Complains that a function is not yet implemented in code.
    """
    tk_msgbox.showwarning('Sorry', 'That function is not implemented yet.')


def do_about_box() -> None:
    """Display an about box.
    """
    box = tk.Toplevel()

    title_label = tk.Label(box, text='{} ({})'.format(utils.__progname__, utils.__version__))
    title_label.config(font=utils.prefs['title-font'])
    title_label.grid(columnspan=5, row=0)
    URL_label = tk.Label(box, text=utils.website_URL + '\n', fg='blue', font=utils.prefs['statusbar-font'])
    URL_label.bind('<1>', func=lambda *e: open_program_website())
    URL_label.grid(columnspan=5, row=1)

    subheading = tk.Message(box, text='Metadata tracker and batch-processing utility for video files.\n\nCopyright ©'
                                      ' 2021 by Patrick Mooney. This program is released under the GNU GPL, either'
                                      ' version 3 or (at your option) any later version. See the file LICENSE.txt'
                                      ' for details.',
                            width=500, justify=tk.LEFT, padx=10, pady=5)
    subheading.grid(row=2, column=0, columnspan=5, sticky=tk.W)

    tk.Label(box, text='\nDetails:').grid(row=3, columnspan=2, sticky=tk.E)

    this_label = tk.Label(box, text='Python version:')
    this_label.grid(sticky=tk.E, columnspan=2, row=4)
    this_label.config(font=utils.prefs['label-font'])
    tk.Label(box, text='{} ({}; {})'.format(platform.python_implementation(), platform.python_version(),
                                            platform.python_build())).grid(row=4, column=2, columnspan=3, sticky=tk.W)

    this_label = tk.Label(box, text='Tcl/Tk version:')
    this_label.grid(sticky=tk.E, columnspan=2, row=5, column=0)
    this_label.config(font=utils.prefs['label-font'])
    tk.Label(box, text='{} / {}'.format(tk.TclVersion, tk.TkVersion)).grid(row=5, column=2, columnspan=3, sticky=tk.W)

    this_label = tk.Label(box, text='Platform:')
    this_label.grid(sticky=tk.E, columnspan=2, row=6, column=0)
    this_label.config(font=utils.prefs['label-font'])
    tk.Label(box, text='{}'.format(platform.platform(aliased=True))).grid(row=6, column=2, columnspan=3, sticky=tk.W)

    this_label = tk.Label(box, text='Windowing system:')
    this_label.grid(sticky=tk.E, columnspan=2, row=7, column=0)
    this_label.config(font=utils.prefs['label-font'])
    tk.Label(box, text="{}".format(box.tk.call('tk', 'windowingsystem'))).grid(row=7, column=2, columnspan=3, sticky=tk.W)

    next_row = 8
    if any(utils.flatten_list(platform.java_ver())):
        tk.Label(box, text='Java version:').grid(sticky=tk.E, columnspan=2, row=next_row, column=0)
        tk.Label(box, text='{}'.format(platform.java_ver())).grid(row=next_row, columnspan=3, sticky=tk.W, column=2)
        next_row += 1
    if any(utils.flatten_list(platform.win32_ver())):
        tk.Label(box, text='Windows version:').grid(sticky=tk.E, columnspan=2, row=next_row, column=0)
        tk.Label(box, text='{}'.format(platform.win32_ver())).grid(columnspan=3, sticky=tk.W, row=next_row, column=2)
        next_row += 1
    if any(utils.flatten_list(platform.mac_ver())):
        tk.Label(box, text='macOS version:').grid(sticky=tk.E, columnspan=2, row=next_row, column=0)
        tk.Label(box, text='{}'.format(platform.mac_ver())).grid(columnspan=3, sticky=tk.W, row=next_row, column=2)
        next_row += 1

    tk.Button(box, text="Got it", command=box.destroy).grid(sticky=tk.E, column=3, columnspan=2)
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


def open_program_website() -> None:
    """Open the the program's website in the user's default web browser.
    """
    webbrowser.open(utils.website_URL)


def right_click_bind(w: tk.Widget, callback: typing.Callable) -> None:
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
        elif pref('right-click-mode') == 1:  # prefs specify Windows/X11-type bevhior, explicitly.
            return False
        else:                                       # auto-detect
            return (w.tk.call('tk', 'windowingsystem') == 'aqua')

    if honor_macOS_customs():
        w.bind('<2>', callback)
        w.bind('<Control-1>', callback)
    else:
        w.bind('<3>', callback)


@trap_and_report_errors
def view_media(which_files: typing.List[typing.Union[str, Path]]) -> None:
    """Open the files in WHICH_FILES using the editor configured in the preferences
    chain.

    Files listed in WHICH_FILES must either be absolute paths or relative to the
    current working directory.
    """
    for p in which_files:
        assert isinstance(p, (str, Path))
    files = [str(p) for p in which_files]
    subprocess.Popen([pref('media-viewer')] + files)


def text_to_clipboard(source_widget,                    # Any widget or window or other Tkinter object, since Tkinter calls have to be made on an object
                      the_text: str) -> None:
    """Push THE_TEXT to the system clipboard. Requires that a widget be specified
    because that's how the Tkinter bindings work in Python.
    """
    assert isinstance(the_text, str)
    source_widget.clipboard_clear()
    source_widget.clipboard_append(the_text)
    source_widget.update_idletasks()


# Utility functions that provide an abstract interface to database functionality that's still more friendly and
# GUI-centric than directly calling database functions.
def delete_video(which_database: mh.MetadataStore,
                 which_file: Path,
                 suppress_write: bool = False) -> None:
    """Delete the entry with NODE_ID as its ID from the database, permanently
    (after confirming, if we are allowed to confirm).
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
        if pref('confirm_file_deletion'):
            if not confirm_prompt("Do you also want to delete the file %s from disk ?" % which_file):
                return
        which_file.unlink()
    finally:
        if not suppress_write:
            which_database.write_data()


def rename_video(old_name: Path,
                 which_database: mh.MetadataStore) -> typing.Union[Path, bool]:
    """Handle a "rename video" event.
    """
    new_name = filedialog.asksaveasfilename(title=f"Rename {old_name.name} to ...", initialfile=str(old_name.name),
                                            initialdir=old_name.resolve().parent)
    if new_name:
        which_database.rename_file(Path(old_name), Path(new_name))
        return Path(new_name)
    else:
        return False

def schedule_video_resize(which_database: mh.MetadataStore,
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
                }}, window_title=f"New video dimensions for {utils.relative_to(which_database.file_location, which_file)}")
    if data:
        which_database.schedule_video_resize(which_file, new_height=data['height'], new_width=data['width'], suppress_write=True)


def schedule_audio_downsampling(which_database: mh.MetadataStore,
                                which_file: Path,
                                suppress_write: bool = False) -> None:
    """Friendly, GUI-centric interface to scheduling audio downsampling.
    """
    data = get_data_from_user(data_needed={'bitrate':
                                               {'kind': int,
                                                'validator': acceptable_audio_bitrate_validator_func,
                                                'initial': which_database[which_file]['movie_metadata']['audio sample rate']}
                                           },
                              window_title=f'New audio bitrate for {utils.relative_to(which_database.file_location, which_file)}')
    if data:
        which_database.schedule_audio_downsampling(which_file, bitrate=data['bitrate'], suppress_write=suppress_write)


@trap_and_report_errors
def schedule_aspect_ratio_change(database: mh.MetadataStore,
                                 which_files: typing.Iterable[typing.Union[str, Path]]) -> None:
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
    finally:
        if changed:
            database.write_data()


def generic_add_ffmpeg_parameters(which_database: mh.MetadataStore,
                                  which_file: Path) -> None:
    """Prompt the user to free-enter parameters to be passed to ffmpeg on the next
    processing run. Does no validation.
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


def rename_tag(database: mh.MetadataStore,
               main_window: 'MainWindow',
               tags_window: typing.Optional['TagsInDatabaseWindow'] = None,
               tag_to_rename: str = '',
               new_tag_after_renaming: str = '') -> None:
    """Prompt the user for an existing tag and a tag to replace it. The existing tag
    will be replaced with the new tag in all tags for every file throughout the
    database.
    """
    data = get_data_from_user(data_needed={
        'tag to rename': {'kind': str, 'validator': None, 'initial': tag_to_rename, },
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

        for f in database:
            cmp_tags = [cmp_func(s) for s in database[f]['tags']]
            if cmp_func(to_rename) in cmp_tags:
                where = cmp_tags.index(cmp_func(to_rename))                             # preserve relative location of tag
                database[f]['tags'][where] = rename_to
                database[f]['tags'] = list(collections.OrderedDict.fromkeys(database[f]['tags']).keys())      # eliminate duplicates
                main_window.video_list.scroller.rebuild_single_list_item(which_file=f, which_database=database)
                changed += 1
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


def delete_tag(database: mh.MetadataStore,
               main_window: 'MainWindow',
               tags_window: typing.Optional['TagsInDatabaseWindow'] = None,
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


# Wrapper classes to make Tkinter controls have a consistent interface so they can be called abstractly.
class WrappedCheckbutton(tk.Checkbutton):
    """Wrapper for the TK Checkbutton class that automatically creates the necessary
    Tkinter variable to track its state and provides a .get() method to get that state.
    """
    def __init__(self, *pargs, **kwargs):
        assert 'variable' not in kwargs, "The WrappedCheckbutton constructor cannot take a VARIABLE parameter! Use a standard Tkinter Checkbutton if you want to do that."
        self.underlying_variable = tk.IntVar()
        tk.Checkbutton.__init__(self, variable=self.underlying_variable, *pargs, **kwargs)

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


class WrappedListbox(tk.Listbox):
    """Just a wrapper for a Listbox that presents a consistent interface for use with
    a DataGetter frame.
    """
    def __init__(self, *pargs,
                 options: typing.List,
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


class WrappedEntry(tk.Entry):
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


class WrappedText(tk.Text):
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

class WrappedLabel(tk.Label):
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


# GUI tools for redirecting output streams to GUI widgets
#
# This first redirects streams to a text box. It is based on Mark Lutz, *Programming Python*, pp. 624-25.
class TextBoxStreamRedirector(object):
    """Wraps a TKinter ScrolledText object to manage output from a function printing to
    stdout/stderr.
    """
    def __init__(self, parent: typing.Optional[typing.Union[tk.Toplevel, tk.Frame]] = None):
        self.text = None
        if parent:
            self.popupnow(parent)

    def popupnow(self, parent: typing.Optional[typing.Union[tk.Toplevel, tk.Frame]] = None) -> None:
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

    def writelines(self, lines: typing.List[str]) -> None:
        for line in lines:
            self.write(line)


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

    def writelines(self, lines: typing.List[str]) -> None:
        for line in lines:
            self.write(line)


def redirect_prints_to_text_box(func: typing.Callable, *pargs, **kwargs) -> typing.Any:
    """Call a function, re-routing stdout and stderr to a TextBoxStreamRedirector
     object. Note that, unlike in Lutz's example code and perhaps counter-
     intuitively, stdin is not rerouted here.
    """
    save_streams = sys.stdout, sys.stderr
    try:
        sys.stdout = TextBoxStreamRedirector()
        sys.stderr = sys.stdout
        return func(*pargs, **kwargs)
    finally:
        sys.stdout, sys.stderr = save_streams


def TextBoxRedirector(func: typing.Callable) -> typing.Callable:
    """Wraps the function redirect_prints_to_text_box in a decorator so it can easily
    be used to wrap functions and methods and director their text output to a pop-up
    window.
    """
    def on_call(*args, **kwargs):
        return redirect_prints_to_text_box(func, *args, **kwargs)
    return on_call


def redirect_prints_to_status_bar(the_status_bar: 'StatusBar',
                                  also_redirect_stderr: bool,
                                  func: typing.Callable, *pargs, **kwargs) -> typing.Any:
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


# General-purpose dialog for requesting user input, and utility functions, including a friendly interface that creates,
# handles, and destroys a data-requesting dialog and returns the requested data.
def sample_validator_func(value: typing.Any) -> bool:
    """Accepts any VALUE passed to it. By the time this has been called, VALUE will
    already be known to be of the appropriate type. Returns True if the value is
    acceptable, or False if it is not.
    """
    return True


def acceptable_audio_bitrate_validator_func(value: typing.Any) -> bool:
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


def positive_integer_validator_func(value: typing.Any) -> bool:
    """Determines whether VALUE is a positive integer, or can be type-coerced into
    a positive integer.
    """
    try:
        assert int(value) > 0
        assert abs(float(value) - int(value)) < 0.00000001
        return True
    except (ValueError, AssertionError):
        error_message_box(f"The value {value} must be a positive integer.", None)
        return False


def file_exists_validator(value: typing.Any) -> bool:
    """Determine whether VALUE is a path to a regular file that actually exists (or a
    symlink to one). If this is not the case, complain to the user.
    """
    try:
        p = Path(value)
        assert p.exists()
        assert p.is_file()
        return True
    except (TypeError, AssertionError) as errrr:
        error_message_box(f"The value {value} is not a path to an existing file.", errrr)
        return False


def directory_exists_validator(value: typing.Any) -> bool:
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


def executable_file_validator(value: typing.Any) -> bool:
    """Determine whether VALUE is a path to an actually existing regular file that is
    executable, or a symlink to one.
    """
    if not file_exists_validator(value):            # Will have reported an error already.
        return False
    if not os.access(str(value), os.X_OK):
        error_message_box(f"The file {value} does not seem to be an existing program!", None)
        return False
    return True


class ShellQuotedParametersPane(tk.Frame):
    """A pane that contains a few widgets allowing the user to specify a series of
    string-type parameters in manner analogous to shell-quoting syntax. For
    instance, this is the ancestor of a pane allowing files to be tagged with space-
    separated tags that can be quoted to allow tags to contain spaces.
    """
    label_text = ''  # These are overridden by subclasses
    note_text = ''

    def __init__(self, parent: typing.Optional[typing.Union[tk.Frame, tk.Toplevel, tk.Tk]] = None,
                 suppress_label: bool = False,
                 suppress_note: bool = False, *pargs, **kwargs):
        """A Frame containing widgets that, together, prompt the user for the data needed.
           A PARENT Frame must be passed in, and a data_needed dictionary, which has the same
           structure as is documented in the helper function get_data_from_user(), below.
           """
        tk.Frame.__init__(self, parent, *pargs, **kwargs)
        self.make_widgets(suppress_label=suppress_label, suppress_note=suppress_note)

    def make_widgets(self, suppress_label: bool = False,
                     suppress_note: bool = False):
        """Sets up the frame.
        """
        if not suppress_label:
            tk.Label(self, text=self.label_text).grid(row=0, column=0, sticky=tk.E)
        self.params_field = tk.Entry(self, width=80)
        self.params_field.grid(row=0, column=1, sticky=tk.W + tk.E)
        if not suppress_note:
            the_note = tk.Label(self, text=self.note_text)
            the_note.config(font=pref('small-label-font'))
            the_note.grid(row=1, column=1, sticky=tk.W)
        self.columnconfigure(1, weight=1)

    def _extract_quoted_params(self) -> typing.List[str]:
        """Extract the text from the tags field of SELF and turn it into a list of tags.
        """
        return shlex.split(self.params_field.get())

    def _set_params(self, params: typing.List[str]) -> None:
        """Set the value of the tags field to a properly expressed set of tag strings,
        where "properly expressed" means "quoted as necessary in a shell-like way."
        """
        self.params_field.delete(0, tk.END)
        self.params_field.insert(0, shlex.join(params))


class FileTaggerPane(ShellQuotedParametersPane):
    """A frame containing widgets asking for tags to be applied to one or more files.
    Note that this is not itself a dialog box -- it does not contain OK/Cancel buttons
    or have a title bar -- but rather a pane that goes in a window.

    Has a _getval() method so it can be used in a DataGetter window.
    """
    label_text = "Tags: "
    note_text = "Separate tags with spaces. Shell-style quoting or escaping allows tags to contain whitespace."

    def extract_tags(self) -> typing.List[str]:
        return list(collections.OrderedDict.fromkeys(self._extract_quoted_params()).keys())

    def _getval(self) -> typing.List[str]:
        return self.extract_tags()

    def set_tags(self, tags: typing.List[str]) -> None:
        self._set_params(tags)


class ProcessingParameterPane(ShellQuotedParametersPane):
    label_text = "Parameters: "
    note_text = "Enter parameters exactly as they will be passed to ffmpeg. Use quotes around parameters containing spaces or special characters."

    def extract_params(self) -> typing.List[str]:
        return self._extract_quoted_params()

    def _getval(self) -> typing.List[str]:
        return self.extract_params()

    def set_params(self, params: typing.List[str]) -> None:
        self._set_params(params)


def fill_selected_file_path_button_factory(text_field: tk.Entry) -> typing.Callable:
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


def fill_selected_directory_path_button_factory(text_field:tk.Entry) -> typing.Callable:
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


class DataGetter(tk.Frame):
    """A Frame full of widgets that make up a dialog box for getting information from
    the user. Needs to be put into a dialog window, of course; get_data_from_user(),
    below, does that and handles the resulting user actions.
    """
    def __init__(self, parent: typing.Union[tk.Frame, tk.Toplevel, tk.Tk],
                 data_needed: typing.Dict[str, typing.Any],
                 *pargs, **kwargs):
        """A Frame containing widgets that, together, prompt the user for the data_needed.
        A PARENT Frame must be passed in, and a data_needed dictionary, which has the same
        structure as is documented in the helper function get_data_from_user(), below.
        """
        assert data_needed, "No data requested from DataGetter.__init__()!"
        tk.Frame.__init__(self, parent, *pargs, **kwargs)
        self.data_needed = data_needed
        self.make_widgets()

    def make_widgets(self):
        """Iterates over the (key, data) pairs in self.data_needed and constructs a form
        requesting that information. If there are at least as many options as in
        pref('options-for-scrollbar'), a vertical scroll bar is created so that the
        options pane can be scrolled vertically.

        #FIXME! Currently, the supplied default values are validated. This is a bad
        idea, though I'm leaving it in place during development: I want to catch any of
        my own errors in this regard. But there are times when the database stores, for
        instance, "???" instead of an integer because ffmpeg or os.stat() can't
        determine a real value, and we need the dialog-box UI to not barf at the data
        when this happens.
        """
        canvas = tk.Canvas(self)        # Put it on a Canvas, in case we need to scroll it. Christ, we CAN'T scroll a FRAME! What monster would want to do that?
        scroll = tk.Scrollbar(self, orient=tk.VERTICAL, command=canvas.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH)
        canvas['yscrollcommand'] = scroll.set
        grid = tk.Frame(canvas)
        grid.pack(side=tk.LEFT, fill=tk.BOTH)
        for row_num, (name, constraints) in enumerate(self.data_needed.items()):
            left_label = tk.Label(grid, text=(name.strip() + ": " if name.strip() else name.strip()))
            left_label.grid(column=0, row=row_num, sticky=(tk.E, tk.N))
            if constraints['kind'] == 'text':
                right_field = WrappedLabel(grid, text=constraints['initial'])
                right_field.grid(column=1, row=row_num, sticky=tk.W, columnspan=2)
            elif constraints['kind'] == Path:
                right_field = WrappedEntry(grid, relief=tk.SUNKEN, width=40)
                right_field.grid(column=1, row=row_num, sticky=(tk.W, tk.E))
                choose_file_button = tk.Button(grid, text="Choose ...", command=fill_selected_file_path_button_factory(right_field))
                choose_file_button.grid(column=2, row=row_num, sticky=(tk.W, tk.E))
            elif constraints['kind'] == 'pathdir':
                right_field = WrappedEntry(grid, relief=tk.SUNKEN, width=40)
                right_field.grid(column=1, row=row_num, sticky=(tk.W, tk.E))
                choose_file_button = tk.Button(grid, text="Choose ...", command=fill_selected_directory_path_button_factory(right_field))
                choose_file_button.grid(column=2, row=row_num, sticky=(tk.W, tk.E))
            elif constraints['kind'] == list:
                assert ('validator' not in constraints) or (constraints['validator'] is None), f"Item {name} requested from DataGetter is a ListBox, but was passed a VALIDATOR function, which is not allowed!"
                assert isinstance(constraints['initial'], typing.Iterable), f"Item {name} requested from DataGetter is supposed to be a ListBox, but specified ListBox options don't make sense"
                assert len(constraints['initial']) >= 1, f"Item {name} is supposed to be a ListBox, but fewer than one option were provided to the constructor!"
                right_field = WrappedListbox(grid, options=constraints['initial'], height=min(5, len(constraints['initial'])), selectbackground='Black', selectforeground='White', activestyle='none', exportselection=False)
                right_field.grid(column=1, row=row_num, sticky=(tk.W, tk.E), columnspan=2)
            elif constraints['kind'] in (float, int):
                right_field = WrappedEntry(grid, relief=tk.SUNKEN, width=16)
                right_field.grid(column=1, row=row_num, sticky=tk.W, columnspan=2)
            elif constraints['kind'] == str:
                right_field = WrappedEntry(grid, relief=tk.SUNKEN, width=40)
                if constraints['initial']:
                    right_field.insert(0, constraints['initial'])
                right_field.grid(column=1, row=row_num, sticky=(tk.W, tk.E), columnspan=2)
            elif constraints['kind'] == bool:
                right_field = WrappedCheckbutton(grid, anchor=tk.W, relief=tk.SUNKEN)
                right_field.grid(column=1, row=row_num, sticky=tk.W, columnspan=2)
                if constraints['initial']:
                    right_field._setval(True)
            elif constraints['kind'] == ProcessingParameterPane:
                right_field = ProcessingParameterPane(grid)
                right_field.grid(column=1, row=row_num, sticky=(tk.W, tk.E), columnspan=2)
            elif constraints['kind'] == FileTaggerPane:
                right_field = FileTaggerPane(grid, suppress_label=True)
                right_field.grid(column=1, row=row_num, sticky=(tk.W, tk.E), columnspan=2)
            else:
                raise RuntimeError(f"make_widgets() was requested to get data of type {constraints['kind']} for field "
                                   f"{name}; no idea how to comply!")
            if ('initial' in constraints) and (constraints['initial']) and (not isinstance(constraints['initial'], str)):            # FIXME! 'initial' values for type 'str' are never set!
                try:
                    _ = constraints['kind'](constraints['initial'])
                except (ValueError,):
                    raise RuntimeError(f'make_widgets() was requested to get data of type {constraints["kind"]} for '
                                       f'label {name} but passed incompatible initial value {constraints["initial"]}!')
                if (constraints['validator']) and (not constraints['validator'](constraints['initial'])):
                    raise RuntimeError(f"make_widgets() was passed default value {constraints['initial']} for label "
                                       f"{name}, but that value doesn't validate!")
                if constraints['kind'] == bool:
                    right_field.underlying_variable.set(int(constraints['initial']))
                elif constraints['kind'] == list:
                    right_field.selection_set(0)
                else:
                    right_field.insert(0, str(constraints['initial']))
            constraints['widget'] = right_field                # keep a reference to the created widget
            grid.rowconfigure(row_num, weight=1)
        grid.columnconfigure(1, weight=1)
        canvas.configure(scrollregion=canvas.bbox("all"))

    def validate_data(self) -> bool:
        """Validates that the data in the dialog constitutes an acceptable response. If it
        is, returns True. If it isn't, displays a message to the user and returns False.

        What "acceptable" means depends on the type of data being validated. At a minimum,
        it means that the data meets the promises made in the long comment for the
        get_data_from_user() function, below, about what data types be returned, and
        that any validator functions originally supplied in the data_needed dictionary
        pass the data the user has supplied.
        """
        for name, constraints in self.data_needed.items():
            try:
                if constraints['kind'] in (FileTaggerPane, ShellQuotedParametersPane):
                    try:
                        _ = constraints['widget']._getval()
                    except (ValueError,) as errrr:
                        error_message_box(f'Cannot break the entered text "{constraints["widget"].params_field}" down into components.', None)
                        return False
                elif constraints['kind'] == 'pathdir':
                    _ = Path(constraints['widget']._getval())
                elif constraints['kind'] not in (bool, list, 'text'):
                    _ = constraints['kind'](constraints['widget']._getval())
            except (ValueError,) as errrr:
                error_message_box(f"Parameter {name} needs to be of type {constraints['kind'].__name__}!", errrr)
                return False
            if constraints['validator']:
                if not constraints['validator'](constraints['widget']._getval()):
                    return False
        return True

    def extract_data(self) -> typing.Dict[str, typing.Any]:
        """Extract the data encoded in the SELF pane and return it. By the time this
        function is called, the entered data has already been validated as acceptable
        by self.validate_daa().
        """
        ret = dict()
        for name, constraints in self.data_needed.items():
            if constraints['kind'] in [list, 'text', FileTaggerPane, ProcessingParameterPane]:
                data = constraints['widget']._getval()      # The list type has a special meaning: _getval() doesn't RETURN a list, it returns a string.
            elif constraints['kind'] == 'pathdir':
                data = Path(constraints['widget']._getval())
            else:
                data = constraints['kind'](constraints['widget']._getval())
            ret[name] = data
        return ret


def get_data_from_user(data_needed: typing.Dict[str, dict],
                       window_title: typing.Optional[str] = "Parameters") -> typing.Union[bool, typing.Dict[str, typing.Any]]:
    """Get some information from the user. This is a general routine that assembles a
    query pane specifying what information is needed and how to present it; the
    structure of the data is described below. It assembles a general dialog box,
    shows it to the user, validates it, and then returns the requested data. It also
    handles user interactions along the way. Returns False if the user cancels the
    operation.

    Structure of the data_needed dictionary:
        { 'label':
            { 'kind': type,         # currently allowed: float, int, str, bool, list, Path, FileTaggerPane,
                        # ProcessingParameterPane, and the strings "text" and "pathdir".
              'validator': func,    # described below; None is also a valid option.
              'initial': value,     # initial value for this label. Need not be specified.
            },
        }

    The function assembles a pane to request the data and validates that it is of
    the requested type, or can be coerced to the specified type, before returning it
    (after type coercion, if necessary).

    If 'kind' is the list type, then the 'initial' key *must* be specified, and must
    be a list. A listbox showing stringified versions of the elements of that list
    will be presented to the user, who will be made to choose exactly one item. The
    returned value will be a string regardless of the types of the items originally
    in the list. Validator functions (see below) are not allowed for list items.

    If 'kind' is the Path type, an interface for selecting a file will be presented,
    giving both a "choose file ..." selection button an an entry widget allowing the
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
    of the dialog box, along the form of [text of 'label']: [text of 'initial'].
    The return value for the 'text' label will be the contents of the 'initial'
    field.

    If 'kind' is the FileTaggerPane or ProcessingParameterPane types, that pene will
    be created and its relevant data will be returned.

    If the VALIDATOR key is specified, that function will be called to validate the
    user's selection when the user presses OK and passed the value entered by the
    user; it should return True if the value is acceptable, or False if it is not.
    Validator functions are not allowed for list-type items; all options in the list
    are assumed to be valid selections. Validator functions returning False should
    also display a message to the user explaining what is wrong with the data
    entered by the user so that the user knows how to correct the problem.

    If 'initial' isn't specified, the default value for the type's constructor is
    used (zero, False, empty string). If it is, must pass validation according to
    the 'validator' parameter. Note that 'initial' has a different meaning of 'kind'
    is the list type: it specifies the options in the listbox presented.
    """
    assert data_needed, "No data requested in request to get_data_from_user()!"
    data_form_window = tk.Toplevel()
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
    button_frame = tk.Frame(data_form_window)
    tk.Button(button_frame, text="OK", command=handle_OK).pack(side=tk.RIGHT)
    tk.Button(button_frame, text="Cancel", command=handle_cancel).pack(side=tk.RIGHT)
    button_frame.grid(row=1, column=0, sticky=(tk.S, tk.E))
    data_form_window.data_input_frame = DataGetter(parent=data_form_window, data_needed=data_needed)
    data_form_window.data_input_frame.grid(row=0, column=0, sticky=(tk.S, tk.E, tk.W, tk.N))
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


# Next, definitions of tKinter-based classes used to construct the main window.
class FlexibleTreeview(ttk.Treeview):
    """A Treeview with a set of methods to help implement flexible column behavior.
    """
    def __init__(self, master = None, *pargs, **kwargs):
        ttk.Treeview.__init__(self, master=master, selectmode='extended', *pargs, **kwargs)
        self.default_sort = None
        self.filtered = list()
        self.make_popups()

    def get_children(self, item=None) -> typing.Tuple[str]:
        """Gatekeeper function, checking that we are in fact dealing with a Treeview
        having the expected zero-depth tree-hidden structure, or at least that the
        caller is not trying to do something incompatible with that assumption, before
        delegating to the superclass.
        """
        assert item is None
        return ttk.Treeview.get_children(self, item)

    def _children(self, item = None) -> typing.List:      #FIXME: what type?
        """Returns all children of the Treeview, including those currently filtered out.
        Mimics the syntax of get_children, but makes sure the user isn't trying to get
        the children of an individual item.
        """
        assert item is None
        return list(ttk.Treeview.get_children(self, item)) + self.filtered      # FIXME: annotate return type

    def filter(self, filter_proc: typing.Optional[typing.Callable] = None) -> None:
        """Filter this Treeview using FILTER_PROC, a function which takes a Node and
        returns False if the Node should appear in the Treeview's visible list (i.e., if
        if should not be filtered out), or True if the Node should not appear (i.e, if
        it should be filtered out). Nodes that are filtered out are detached from the
        tree and saved in the FlexibleTreeView's .filtered list.

        This function filters the top-level list by applying FILTER_PROC to ALL Nodes
        including those that have previously been filtered out: calling .filter() on an
        already-filtered list applies a new filter to the whole list, not a secondary
        filter to a list that has already been filtered. There is no need to call
        .filter(None) manually before re-filtering, because this function already looks
        at all elements of the list, even if they're disconnected.

        If FILTER_PROC is None (the default), all Nodes are restored to the top level
        of the list, i.e. the list is now entirely unfiltered.

        #FIXME: re-write docstring! There are no Nodes!
        """
        if not filter_proc:
            for i in self.filtered:
                self.reattach(i, '', -1)
            self.filtered = list()
            self.re_sort_list()
            return

        # If we're actually filtering things out, start by clearing the list.
        for i in self.get_children():
            if filter_proc(i):
                self.detach(i)
                self.filtered.append(i)

        self.re_sort_list()

    def re_sort_list(self, new_sort: typing.Optional[typing.Tuple[str, bool]]=None) -> None:
        """Method that re-sorts the TreeView. If NEW_SORT is None, the previous default
        sort is used again; if there has never been a previous default sort, a sensible
        one is chosen and becomes the default sort for the future. If NEW_SORT *is*
        specified, that sorting method is used, and it also becomes the default sort for
        future sorts.

        If specified, NEW_SORT should be a 2-tuple: (column name, True or False),
        where the second parameter is a bool that is passed to the REVERSE parameter
        of the underlying list's .sort() method.
        """
        if len(self['columns']) < 1:                # If there are no columns, there no data loaded: no point sorting.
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
        right_click_bind(self, self.popup)

    def popup(self, event) -> None:
        """Handle popping up the column header menu if the click was in the column header.
        Otherwise, do nothing. Note that un-popping the menu is a separate task handled
        when the menu loses focus. #FIXME: we really need to test this on a non-Linux
        system. (All of the popup menu code needs to be tested on another OS, really.)
        """
        region = self.identify("region", event.x, event.y)
        if region == "heading":
            self._last_selected_column = self.identify_column(event.x)          # FIXME: stuffing the column number into a widget attribute is kind of hacky. There has to be a better way to do this.
            self.rebuild_column_heading_popup_menu()
            self.column_header_popup.post(event.x_root, event.y_root)
            self.column_header_popup.focus_set()


class FileInfoWindow(tk.Toplevel):
    """Window allowing for the display and editing of the info for a single file.
    """
    def __init__(self, which_file: Path,
                 which_database: mh.MetadataStore,
                 parent_window: typing.Union[tk.Toplevel, tk.Tk], *pargs, **kwargs):
        assert isinstance(which_file, Path)
        tk.Toplevel.__init__(self, *pargs, **kwargs)
        self.which_file = which_file
        self.which_database = which_database
        self.parent_window = parent_window
        self.protocol("WM_DELETE_WINDOW", self.handle_cancel)
        self.title(f"Details: {which_file.name}")
        self.make_widgets()

    def make_widgets(self) -> None:
        file_info = self.which_database[self.which_file]

        tk.Label(self, text="Full path: ").grid(row=0, column=0, sticky=tk.E)
        tk.Label(self, text=str(self.which_file.resolve().parent)).grid(row=0, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Originally cached: ").grid(row=1, column=0, sticky=tk.E)
        tk.Label(self, text=utils.time_str_from_timestamp(file_info['file_metadata']['cache_time'])).grid(row=1, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Cached info updated: ").grid(row=2, column=0, sticky=tk.E)
        tk.Label(self, text=utils.time_str_from_timestamp(file_info['original_mdate'])).grid(row=2, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Last file modification: ").grid(row=3, column=0, sticky=tk.E)
        tk.Label(self, text=utils.time_str_from_timestamp(file_info['file_metadata']['st_mtime'])).grid(row=3, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="File size: ").grid(row=4, column=0, sticky=tk.E)
        tk.Label(self, text=str(file_info['file_metadata']['st_size'])).grid(row=4, column=1, sticky=tk.W, columnspan=3)

        tk.Label(self, text="Media playtime: ").grid(row=10, column=0, sticky=tk.E)
        tk.Label(self, text=file_info['movie_metadata']['length']).grid(row=10, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Media bitrate: ").grid(row=11, column=0, sticky=tk.E)
        tk.Label(self, text=file_info['movie_metadata']['bitrate']).grid(row=11, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Total number of streams: ").grid(row=12, column=0, sticky=tk.E)
        tk.Label(self, text=str(len(file_info['movie_metadata']['all_streams']))).grid(row=12, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Number of audio streams: ").grid(row=13, column=0, sticky=tk.E)
        tk.Label(self, text=str(file_info['movie_metadata']['audio stream count'])).grid(row=13, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Audio sample rate: ").grid(row=14, column=0, sticky=tk.E)
        tk.Label(self, text=str(file_info['movie_metadata']['audio sample rate'])).grid(row=14, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Audio channels: ").grid(row=15, column=0, sticky=tk.E)
        tk.Label(self, text=str(file_info['movie_metadata']['audio channels'])).grid(row=15, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Number of video streams: ").grid(row=16, column=0, sticky=tk.E)
        tk.Label(self, text=str(file_info['movie_metadata']['video stream count'])).grid(row=16, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Video dimensions: ").grid(row=17, column=0, sticky=tk.E)
        tk.Label(self, text=f"{file_info['movie_metadata']['frame width']} x {file_info['movie_metadata']['frame height']}").grid(row=17, column=1, sticky=tk.W, columnspan=3)

        tk.Label(self, text="Recompressed: ").grid(row=20, column=0, sticky=tk.E)
        tk.Label(self, text=str(file_info['recompressed'] if 'recompressed' in file_info else str(False))).grid(row=20, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Incrementally tagged: ").grid(row=21, column=0, sticky=tk.E)
        inc_tagged_str = str(file_info['incrementally_tagged'] if 'incrementally_tagged' in file_info['movie_metadata'] else False)
        if ('incremental_temp_skip' in file_info) and (file_info['incremental_temp_skip']):
            inc_tagged_str += " (skipped during this tagging pass)"
        tk.Label(self, text=inc_tagged_str).grid(row=21, column=1, sticky=tk.W, columnspan=3)

        tk.Label(self, text="Tags: ").grid(row=30, column=0, sticky=(tk.E + tk.N))
        self.tags_pane = FileTaggerPane(self, suppress_label=True)
        self.tags_pane.grid(row=30, column=1, columnspan=3, sticky=(tk.E + tk.W))
        self.tags_pane.set_tags(self.which_database[self.which_file]['tags'])

        self.which_database._ensure_next_processing(self.which_file)
        tk.Label(self, text="Parameters:").grid(row=40, column=0, sticky=(tk.E + tk.N))
        self.params_pane = ProcessingParameterPane(self, suppress_label=True)
        self.params_pane.grid(row=40, column=1, columnspan=3, sticky=(tk.E + tk.W))
        self.params_pane.set_params(self.which_database[self.which_file]['next_processing'])

        tk.Button(self, text="Cancel", command=self.handle_cancel).grid(row=100, column=2, sticky=tk.E)
        tk.Button(self, text="OK", command=self.handle_OK).grid(row=100, column=3, sticky=tk.E)

        self.columnconfigure(1, weight=1)

    def close_window(self) -> None:
        """Handles the window-destroying moment. Does not extract and update data. Does not
        ask the user if they want to cancel changes. Just destroys the window and
        updates the parent window's window list.
        """
        del self.parent_window.subwindows[self.which_file]
        self.destroy()

    @trap_and_report_errors
    def handle_OK(self) -> None:
        """Handle the OK button in the dialog box.
        """
        # make sure both are extractable before assigning the value of either to the relevant database entry.
        tags = self.tags_pane.extract_tags()
        params = self.params_pane.extract_params()

        self.which_database[self.which_file]['tags'] = tags
        self.which_database[self.which_file]['next_processing'] = params
        self.close_window()

    def handle_cancel(self) -> None:
        """Handle the cancel button in the dialog box (or the close-window event).
        """
        if confirm_prompt("Discard changes to file data?"):
            self.close_window()


class MultiFileTaggingWindow(tk.Toplevel):
    """Window that presents a UI for incrementally tagging files, one by one, handling
    user actions and putting changes into the underlying database.
    """
    def __init__(self, files_to_tag: typing.Iterable[typing.Union[str, Path]],
                 database_to_modify: mh.MetadataStore,
                 num_already_tagged_files: int,
                 parent_window: typing.Union[tk.Tk, tk.Toplevel], *pargs, **kwargs):
        tk.Toplevel.__init__(self, *pargs, **kwargs)
        self.protocol("WM_DELETE_WINDOW", self.done_tagging)
        self.title(f"Tagging {database_to_modify.file_location.name}")

        self.files_to_skip = [f if (isinstance(f, str)) else str(f) for f in files_to_tag if (('incremental_temp_skip' in database_to_modify[f] and (database_to_modify[f]['incremental_temp_skip'])))]
        # testing for inclusion is a set is much faster than in a lit, so build a set to test
        files_to_skip = set(self.files_to_skip)
        self.files_to_tag = [f if (isinstance(f, str)) else str(f) for f in files_to_tag if str(f) not in files_to_skip]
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
        top_pane = tk.Frame(self)
        self.make_window_menus()
        self.completion_label = tk.Label(top_pane)
        self.completion_label.grid(row=0, column=0, sticky=tk.W)
        self.current_file_name_label = tk.Label(top_pane)
        self.current_file_name_label.grid(row=1, column=0, sticky=tk.W)
        self.columnconfigure(0, weight=1)
        top_pane.pack(side=tk.TOP, expand=True, fill=tk.BOTH)

        self.tags_pane = FileTaggerPane(self)
        self.tags_pane.pack(side=tk.TOP, expand=tk.YES, fill=tk.BOTH)
        bottom_pane = tk.Frame(self)
        self.next_file_button = tk.Button(bottom_pane, text="Next file", command=self.display_next_file)
        self.next_file_button.pack(side=tk.RIGHT)
        self.skip_this_file_button = tk.Button(bottom_pane, text="Skip this file", command=self.skip_this_file)
        self.skip_this_file_button.pack(side=tk.RIGHT)
        self.stop_button = tk.Button(bottom_pane, text="Done tagging", command=self.done_tagging)
        self.stop_button.pack(side=tk.RIGHT)
        self.view_button = tk.Button(bottom_pane, text="View file", command=self.view_current_file_button_handler)
        self.view_button.pack(side=tk.LEFT)
        bottom_pane.pack(side=tk.BOTTOM, expand=True, fill=tk.BOTH)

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
        schedule_menu.add_command(label="Schedule video resize ...", command=lambda: schedule_video_resize(self.database_to_modify, self.current_file))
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
        base_menu.add_cascade(label="Schedule processing", menu=schedule_menu)

    @trap_and_report_errors
    def clear_all_processing(self) -> None:
        """Clear out any processing plans for the currently displayed file.
        """
        self.database_to_modify.clear_next_processing(self.current_file)

    @trap_and_report_errors
    def schedule_audio_removal(self) -> None:
        """Friendly wrapper for database functionality.
        """
        self.database_to_modify.schedule_audio_removal(self.current_file, suppress_write=True)

    @trap_and_report_errors
    def schedule_audio_downsampling(self) -> None:
        """Wrapper for friendly interface to audio-downsampling code above.
        """
        schedule_audio_downsampling(self.database_to_modify, self.current_file, suppress_write=False)

    @trap_and_report_errors
    def schedule_video_rotation(self, how_much: int) -> None:
        """Wrapper for friendly interface to video-rotation code above.
        """
        self.database_to_modify.schedule_video_rotation(self.current_file, how_much=how_much, suppress_write=False)

    @trap_and_report_errors
    def schedule_video_flip(self, horizontal: bool = False,
                            vertical: bool = False) -> None:
        """Wrapper for friendly interface to video-flipping code above.
        """
        self.database_to_modify.schedule_video_flip(self.current_file, horizontal=horizontal, vertical=vertical, suppress_write=False)

    @trap_and_report_errors
    def schedule_raw_ffmpeg_params(self) -> None:
        """Wrapper for friendly interface to "add raw FFmpeg parameters" dialog, above.
        """
        generic_add_ffmpeg_parameters(self.database_to_modify, self.current_file)
        self.database_to_modify.write_data()

    @trap_and_report_errors
    def schedule_aspect_ratio_change(self) -> None:
        """Convenience wrapper for top-level function near beginning of this module.
        """
        schedule_aspect_ratio_change(self.database_to_modify, [self.current_file])

    @trap_and_report_errors
    def do_rename(self) -> None:
        """Rename the file we're currently tagging.
        """
        new_name = rename_video(self.current_file, self.database_to_modify)
        if new_name:
            try:
                if len(self.files_to_tag) > 0:
                    if self.files_to_tag[0] == self.current_file:
                        self.files_to_tag[0] = new_name
                else:
                    self.files_to_tag = [new_name]
            except (TypeError,):
                pass
            self.current_file = new_name        # CHECKME: is it a Path?
            self.update_status_labels()

    @trap_and_report_errors
    def do_delete(self, suppress_write: bool = False) -> None:
        """Delete the file we're currently tagging, then move on to the next file.
        """
        delete_video(self.database_to_modify, self.current_file, suppress_write=suppress_write)
        # Now move on to the next video that needs to be tagged: no point in tagging a video that doesn't exist any more.
        self.skip_this_file()

    def update_status_labels(self) -> None:
        """Update the counts of tagged/untagged files in the dialog box, and also the
        name of the file currently being edited.
        """
        if self.current_file:
            self.current_file_name_label['text'] = f"Currently tagging: {self.current_file}"
        self.completion_label['text'] = f"Tagged / Remaining: {self.num_already_tagged_files} / {len(self.files_to_tag) + len(self.files_to_skip)}"

    def _populate_tags(self, tags: typing.List[str]) -> None:
        """Put the tags from TAGS into SELF's tags pane's editable tags field.
        """
        self.tags_pane.set_tags(tags)

    def _extract_tags(self) -> typing.List[str]:
        """Just delegate to the tags pane's method
        """
        return self.tags_pane.extract_tags()

    def wrap_up(self) -> None:
        """Do any finalization that needs to happen, then destroy the window.
        """
        self.parent_window.rebuild_list()
        self.parent_window.subwindows['incremental tag'] = None
        self.destroy()      # FIXME! Does anything else need to happen here?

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
            if (self._extract_tags()) and (self.database_to_modify[self.current_file]['tags'] != self._extract_tags()):
                # Only treat this file as tagged if we've actually tagged it.
                self.database_to_modify[self.current_file]['tags'] = self._extract_tags()
                if self.current_file in self.files_to_tag:
                    self.files_to_tag.remove(self.current_file)
                self.database_to_modify[self.current_file]['incrementally_tagged'] = True
                self.num_already_tagged_files += 1
                if 'incremental_temp_skip' in self.database_to_modify[self.current_file]:
                    del self.database_to_modify[self.current_file]['incremental_temp_skip']
                self.database_to_modify.write_data()
            else:                           # Otherwise, if tags field is empty, act as if we're skipping this file.
                self.skip_this_file()

    @trap_and_report_errors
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
            error_message_box("Cannot move on to next file: Unbalanced quotation marks!", errrr)
            return
        if (self.files_to_skip) and (not self.files_to_tag):
            for f in self.files_to_skip:
                if 'incremental_temp_skip' in self.database_to_modify[f]:
                    del self.database_to_modify[f]['incremental_temp_skip']
            self.files_to_tag.extend(self.files_to_skip)
            self.files_to_skip = list()
        if self.files_to_tag:
            while (len(self.files_to_tag) > 0) and (not self.files_to_tag[0].exists()):
                self.files_to_tag.pop(0)    # Underlying db may have changed; make sure the file we're switching to still exists.
            self.current_file = self.files_to_tag[0]
            self._populate_tags(self.database_to_modify[self.current_file]['tags'])
            self.update_status_labels()
            self.parent_window.video_list.scroller.the_list.selection_set(self.current_file)
            self.parent_window.video_list.scroller.the_list.see(self.current_file)
        else:
            self.wrap_up()
        if pref('auto-play-when-tagging'):
            self.view_current_file_button_handler()

    def skip_this_file(self) -> None:
        """Do not modify the tags for this file. Ignore any data entry that has occurred.
        Put it at the end of the list of files to be tagged, and move on to the next file,
        setting up the dialog box for that file.
        """
        if self.current_file in self.database_to_modify:
            # Theoretically, the file could have disappeared (been deleted, etc.) If so, nothing to do but move on.
            if (self._extract_tags() != self.database_to_modify[self.current_file]['tags']):
                if not confirm_prompt("Really abandon existing tags?"):
                    return
            skipped_file = self.current_file
            if skipped_file in self.files_to_tag:
                self.files_to_tag.remove(skipped_file)
            self.files_to_skip.append(skipped_file)
            self.database_to_modify[skipped_file]['incremental_temp_skip'] = True
        self.current_file = None
        self.display_next_file()

    def done_tagging(self) -> None:
        """Confirm that the user is done tagging, then call the final wrap-up routines.
        """
        if (self._extract_tags()) and (self._extract_tags() != self.database_to_modify[self.current_file]['tags']):
            if not (confirm_prompt(f"Save changes to tags for {Path(self.current_file).name} and stop tagging?")):
                return
            self._approve_current_tags()
        elif not confirm_prompt("Stop tagging?"):
            return
        self.wrap_up()

    def view_current_file_button_handler(self) -> None:
        """Handle the 'view' button.
        """
        view_media([self.current_file])
        self.parent_window.video_list.scroller.the_list.see(self.current_file)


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
        if not l:  # If we're dealing with an empty database, don't bother trying to sort, which will throw errors anyway.
            return
        if col == "tag":
            l.sort(key=lambda t: utils.default_sort(t[0]), reverse=reverse)
        elif col == "count":
            l.sort(key=lambda t: int(t[0]), reverse=reverse)

        for index, (_, k) in enumerate(l):  # rearrange items in sorted positions
            self.move(k, '', index)

        self.heading(col, command=lambda *args: self.sort_by_column(col, not reverse))  # next time, reverse sort

    def empty_list(self) -> None:
        """Empty the list by deleting all of the children.
        """
        self.delete(*self.get_children())

    def rebuild_list(self) -> None:
        """Rebuild the list, based on the tags in the currently displayed database.
        """
        self.empty_list()
        for t, count in self.master.database_to_display.all_tags_with_counts(sorted_order=True).items():
            self.insert('', 'end', iid=t, text=t, values=(t, str(count)))

    def do_rename_tag(self) -> None:
        """Rename the currently selected tag.
        """
        for t in self.selection():
            rename_tag(database=self.master.database_to_display, main_window=self._root(),
                       tags_window=self.master, tag_to_rename=t)

    def do_delete_tag(self) -> None:
        """Delete the currently selected tag from the database.
        """
        for t in self.selection():
            delete_tag(database=self.master.displayed_database, tags_window=self,
                       main_window=self.master, tag_to_delete=t)

    def do_select_items_with_tag(self) -> None:
        """Find all items in the database that have a specified tag and select them in the
        main window's items list, unselecting any items that are already selected.
        """
        tags, new_sel_files = self.selection(), set()
        for t in tags:
            for entry in (f for f in self.master.database_to_display if f not in new_sel_files):
                if t in self.master.database_to_display[entry]['tags']:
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
        self.column_body_popup.add_command(label="Delete tag ...", command=self.do_delete_tag())
        self.column_body_popup.add_separator()
        self.column_body_popup.add_command(label="Refresh tag list", command=self.rebuild_list)
        right_click_bind(self, self.popup)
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


class TagsInDatabaseWindow(tk.Toplevel):
    """A window that displays all of the tags in the current database
    """
    def __init__(self, database_to_display: mh.MetadataStore,
                 parent_window: typing.Union[tk.Tk, tk.Toplevel], *pargs, **kwargs):
        tk.Toplevel.__init__(self, *pargs, **kwargs)
        self.parent_window = parent_window
        self.title(f"Tags in {database_to_display.file_location.name}")
        self.database_to_display = database_to_display
        self.protocol("WM_DELETE_WINDOW", self.do_close)
        self.make_widgets()

    def make_widgets(self) -> None:
        """Put together the widgets for the window.
        """
        button_frame = tk.Frame(self)
        self.refresh_button = tk.Button(button_frame, text="Refresh", command=self.rebuild_tags_list)
        self.refresh_button.pack(side=tk.RIGHT)
        self.rename_tag_button = tk.Button(button_frame, text="Rename tag...", command=self.rename_tag)
        self.rename_tag_button.pack(side=tk.LEFT)
        self.delete_tag_button = tk.Button(button_frame, text="Delete tag...", command=self.delete_tag)
        self.delete_tag_button.pack(side=tk.LEFT)
        button_frame.pack(side=tk.BOTTOM, fill=tk.X)
        self.vscrollbar = tk.Scrollbar(self)
        self.vscrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tags_list = TagsTreeView(self, yscrollcommand=self.vscrollbar.set)
        self.tags_list.pack(side=tk.TOP, expand=tk.YES, fill=tk.BOTH)
        self.vscrollbar.config(command=self.tags_list.yview)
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


def get_incremental_tag_mode(which_store: mh.MetadataStore) -> typing.Iterable[typing.Union[str, Path]]:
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
            'initial': ['Alphabetic', 'Random', 'By file date', 'Folder by folder'],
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
    else:
        raise RuntimeError("user somehow selected invalid option from 'how to sort?' Listbox!")
    if options['Reverse order']:
        ret = ret[::-1]
    return ret


def do_tag_files(which_files: typing.Iterable[Path],
                 which_database: mh.MetadataStore) -> typing.Union[typing.List[str], bool, None]:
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

    tags_window = tk.Toplevel()
    entered_tags = list()

    def handle_OK():
        """Handle the OK button: destroy the window and, if there have been any changes,
        set the nonlocal EDIT_SUCCESSFUL flag so the new info can be integrated into the
        database.
        """
        nonlocal entered_tags
        entered_tags = shlex.split(tags_window.data_input_frame.params_field.get().strip())
        tags_window.destroy()

    def handle_cancel():
        """Handle window-closing events that don't constitute "successful editing that
        results in changed information."
        """
        tags_window.destroy()

    window_title = "Enter tags for "
    if len(which_files) == 1:
        window_title += f"{which_files[0].name}"
    else:
        window_title = f"these {len(which_files)} files"
    tags_window.title(window_title)
    tags_window.data_input_frame = FileTaggerPane(parent=tags_window)
    tags_window.data_input_frame.pack(expand=tk.YES, fill=tk.BOTH)
    tk.Button(tags_window, text="OK", command=handle_OK).pack(side=tk.RIGHT)
    tk.Button(tags_window, text="Cancel", command=handle_cancel).pack(side=tk.RIGHT)
    tags_window.bind('<Escape>', lambda e: handle_cancel())
    tags_window.bind('<Return>', lambda e: handle_OK())
    tags_window.lift()
    tags_window.focus_set()
    tags_window.grab_set()
    tags_window.wait_window()

    if entered_tags:                           # User entered valid data, then hit OK!
        return entered_tags
    else:                                       # User canceled!
        return False


class MainTreeview(FlexibleTreeview):
    """A FlexibleTreeview customized to be the main display of the video list.
    """
    def delete_video(self, which_file: Path,
                     suppress_write: bool = True) -> None:
        """Delete the entry with NODE_ID as its ID from the database, permanently
        (after confirming, if we are allowed to confirm).
        """
        delete_video(which_database=self.master.master.master.displayed_database,
                     which_file=which_file, suppress_write=suppress_write)

    @trap_and_report_errors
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
        view_media(self.master.master.master.entire_current_selection())

    def do_video_info(self) -> None:
        """Pop up a "media info" window for each selected file. If there are too many files
        selected, confirm that that's what the user really wants to pop up (however
        many) windows. ("Too many" is configurable in the preferences.) If any of the
        windows are already open, bring it to the front instead of popping up a new
        copy of the same window.
        """
        if len(self._root().entire_current_selection()) > pref('max-windows-opened-unwarned'):
            if not confirm_prompt(f"Really open {len(self._root().entire_current_selection())} windows?"):
                return
        for f in self._root().yield_current_selection():
            if f in self._root().subwindows:
                self._root().subwindows[f].lift()
            else:
                self._root().subwindows[f] = FileInfoWindow(which_file=f, parent_window=self._root(),
                                                            which_database=self._root().displayed_database)

    @trap_and_report_errors
    def handle_rename(self) -> None:
        """Ask for a new name for the selected file, then rename it, keeping track of
        the file's old information under the new name.
        """
        db = self._root().displayed_database
        for id in self.master.master.master.entire_current_selection():
            rename_video(id, db)
            # self.master.rebuild_single_list_item(id, db)      # FIXME: this won't work! we're changing the name of the file, which is how it's indexed!
        self.master.master.master.rebuild_list()                # FIXME! Really, we should be deleting and then re-adding rows in the same position each time through the loop!

    @trap_and_report_errors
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
        data = get_data_from_user(data_needed=data_requested, window_title=f'Create playlist for {len(which_files)}...')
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
        save_location = filedialog.asksaveasfilename()
        if not save_location:
            self._root().set_window_status_to_canceled(True, True)
            return
        save_location = Path(save_location)
        utils.produce_playlist([Path(p) for p in which_files], save_location, format, not relative)
        for a in apps_to_open:
            subprocess.Popen([str(a), str(save_location)])

    @trap_and_report_errors
    def handle_tag(self) -> None:
        """Handle the 'Tag files ...' right-click command.

        We should maybe scan all selected videos and pre-populate the entry field with
        tags common to all, but we don't currently do this. (#FIXME?)
        """
        sel = self._root().entire_current_selection()
        db = self._root().displayed_database
        tags = do_tag_files(sel, db)
        if tags:
            for f in sel:
                for tag in [t.strip() for t in tags]:
                    if tag not in db[f]['tags']:
                        db[f]['tags'].append(tag)
                        self.master.rebuild_single_list_item(f, db)
            self.master.master.master.displayed_database.write_data()

    @trap_and_report_errors
    def clear_tags(self) -> None:
        """Handle the 'Remove tags ...' right-click command.
        """
        sel = self.master.master.master.entire_current_selection()
        db = self.master.master.master.displayed_database
        if confirm_prompt(f"Really clear tags from {len(sel)} file(s)?"):
            for p in sel:
                db[p]['tags'] = list()
                db[p]['incrementally_tagged'] = False
                self.master.rebuild_single_list_item(p, db)

    @trap_and_report_errors
    def schedule_audio_removal(self) -> None:
        """Schedule removal of audio from this video on the next processing run.
        """
        for f in self._root().yield_current_selection():
            self._root().displayed_database.schedule_audio_removal(f, suppress_write=True)
        self._root().displayed_database.write_data()

    @trap_and_report_errors
    def schedule_audio_downsampling(self) -> None:
        """Schedule the downsampling of audio to prefs-specified maximums, to happen on the
        next processing run.
        """
        for f in self.master.master.master.yield_current_selection():
            schedule_audio_downsampling(self._root().displayed_database, f, suppress_write=True)
        self._root().displayed_database.write_data()

    @trap_and_report_errors
    def schedule_video_resize(self) -> None:
        """Schedule the resizing of the video for the next processing run, based on
        settings configured in user preferences.
        """
        changed = False
        database = self._root().displayed_database

        try:
            for f in self.master.master.master.yield_current_selection():
                movie_metadata = database[f]['movie_metadata']
                ini_width, ini_height = movie_metadata['frame width'], movie_metadata['frame height']
                data = get_data_from_user({
                    'new width':  {'kind': int, 'validator': positive_integer_validator_func, 'initial': ini_width},
                    'new height': {'kind': int, 'validator': positive_integer_validator_func, 'initial': ini_height},
                }, window_title=f"Enter new dimensions for {f.name}")
                if data:
                    changed = True
                    database.schedule_video_resize(which_file=f, new_width=data['new width'], new_height=data['new height'], suppress_write=True)
        finally:
            if changed:
                self.master.master.master.displayed_database.write_data()

    def schedule_aspect_ratio_change(self) -> None:
        """A convenience wrapper for the friendly version near the top of this module.
        """
        schedule_aspect_ratio_change(self._root().displayed_database, self.master.master.master.yield_current_selection())

    @trap_and_report_errors
    def schedule_video_rotation(self, how_much: int) -> None:
        """Schedule a video rotation by HOW_MUCH degrees, with the same meaning and
        constraints as in the underlying function it's passed to.
        """
        for f in self._root().yield_current_selection():
            self._root().displayed_database.schedule_video_rotation(f, how_much=how_much, suppress_write=True)
        self._root().displayed_database.write_data()

    @trap_and_report_errors
    def schedule_video_flip(self, horizontal: bool = False,
                            vertical: bool = False) -> None:
        """Schedule a horizontal and/or vertical flip of the video(s) selected for the
        next processing run.
        """
        for f in self.master.master.master.yield_current_selection():
            self.master.master.master.displayed_database.schedule_video_flip(f, horizontal=horizontal,
                                                                             vertical=vertical, suppress_write=True)
        self.master.master.master.displayed_database.write_data()

    @trap_and_report_errors
    def clear_scheduled_processing(self) -> None:
        """Clear the scheduled processing plans for all selected files.
        """
        for f in self.master.master.yield_current_selection():
            self.master.master.displayed_database.schedule_video_resize[f] = list()
        self.master.master.displayed_database.write_data()

    @trap_and_report_errors
    def schedule_raw_ffmpeg_params(self) -> None:
        """Wrapper for routine that adds free-entry parameters to the FFmpeg invocation on
        the next processing run.
        """
        for f in self._root().yield_current_selection():
            generic_add_ffmpeg_parameters(self._root().displayed_database, f)
        self._root().displayed_database.write_data()

    @trap_and_report_errors
    def do_execute_with(self, prog: Path) -> None:
        """Open the currently selected files using PROG, which is the full path to
        a program.
        """
        assert isinstance(prog, Path)
        assert prog.is_file(), f"Helper app {prog} is a not a regular file!"
        files = [str(p) for p in self._root().entire_current_selection()]
        subprocess.Popen([str(prog.resolve())] + files)

    @trap_and_report_errors
    def do_add_new_helper_app(self) -> None:
        """Add a new helper app to the Open With ... menu.
        """
        data = get_data_from_user(data_needed={
            'displayed name':
                { 'kind': str,
                  'validator': None,
                  'initial': '' },
            'program location':
                { 'kind': Path,
                  'validator': executable_file_validator,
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
        redirect_prints_to_status_bar(self._root().status_bar, True, utils.prefs.save_preferences)
        self.rebuild_helper_apps_menu()

    @trap_and_report_errors
    def do_remove_helper_apps(self) -> None:
        """View and edit the list of helper apps.
        """
        data = get_data_from_user(data_needed={name: {'kind': bool, 'validator': None, 'initial': True} for name in utils.prefs['helper-apps']})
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
        menu_resize.add_separator()
        menu_resize.add_command(label="Add raw FFmpeg parameters ...", command=self.schedule_raw_ffmpeg_params)
        self.column_body_popup.add_separator()

        menu_schedule.add_separator()
        menu_schedule.add_command(label="Change aspect ratio ...", command=self.schedule_aspect_ratio_change)

        self.column_body_popup.add_command(label="Clear scheduled processing ...", command=self.clear_scheduled_processing)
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

    def filter(self, filter_proc: typing.Optional[typing.Callable] = None):
        """Override the superclass's method: we inherit, then update the status bar after
        filtering is done.
        """
        if not self.master.master.master.displayed_database:        # If we're not yet displaying a database, nothing needs to be filtered.
            return
        FlexibleTreeview.filter(self, filter_proc)

        s, p = len(self.get_children()), len(self.master.master.master.displayed_database)
        if s < p:
            self._root().set_window_status(f"Showing {s} of {p} media in this database", True, False)
        else:
            self._root().set_window_status(f"Showing {p} media in this database", True, False)


class VideoFilter(tk.Frame):
    """A filter box for the top of the database window, to help find items quickly.
    """
    def __init__(self,
                 parent: tk.Frame,
                 *pargs, **kwargs):
        tk.Frame.__init__(self, parent, *pargs, **kwargs)
        self.config(background="#eee")
        self.make_widgets()

    def _list_filter(self, what_filter: str, id: str) -> bool:
        """Loosely matches the items in the MainTreeView against the string WHAT_FILTER.
        More specifically, WHAT_FILTER matches an item with ID if WHAT_FILTER case-
        insensitively and without considering diacritics appears in the name of that
        item, or if that string appears in a tag attached to that item. If it matches,
        then _list_filter() returns FALSE, meaning that the item *should not be
        filtered out* (because it matches); otherwise, it returns True, indicating that
        the item *should be filtered out* (because it does not match). This is perhaps
        counterintuitive: it is the boolean inverse of the question "should this item
        be in the list?"
        """
        assert id in self.master.master.displayed_database
        comparator = utils.default_sort(what_filter).strip()
        if comparator in id:
            return False
        for t in self.master.master.displayed_database[id]['tags']:
            if comparator in utils.default_sort(t).strip():
                return False
        return True

    def handle_entry_change(self, event: tk.Event) -> None:
        """Handle the keystroke event inside the VideoFilter's entry field by displaying
        a newly filtered list of videos.
        """
        # First: avoid re-filtering a full list to full based on an empty filter.
        scroller = self.master.master.video_list.scroller.the_list
        if not self.entry_text.get().strip():   # if the text field is empty ...
            if not scroller.filtered:           # and the list of entries that have been filtered out is also empty ...
                return                          # we need not do anything.

        try:
            old_sel = scroller.selection()
        except (IndexError,):
            old_sel = None

        if self.entry_text.get().strip():
            scroller.filter(filter_proc=lambda item: self._list_filter(self.entry_text.get().strip(), item))
        else:
            scroller.filter(None)

        if old_sel and (old_sel in scroller.get_children()):
            scroller.selection_set(old_sel)
            scroller.see(old_sel)

    def clear_filter(self, event: tk.Event) -> None:
        """Handle events (e.g., the Esc key) that clear the quick filter list by clearing
        the quick filter.
        """
        self.entry_text.delete(0, 'end')
        self.handle_entry_change(event)

    def make_widgets(self):
        self.filter_label = tk.Label(self, text="Quick filter: ")
        self.filter_label.pack(side=tk.LEFT, expand=tk.NO)
        self.entry_text = tk.Entry(self)
        self.entry_text.pack(side=tk.RIGHT, expand=tk.YES, fill=tk.X)
        self.entry_text.bind('<Key>', func=lambda e: self.after(500, self.handle_entry_change, e))
        self.entry_text.bind('<Escape>', func=lambda e: self.after(500, self.clear_filter, e))
        self.pack(side=tk.TOP, expand=tk.NO, fill=tk.X)


class VideoScroller(tk.Frame):
    """A Frame that implements the list of known media known in the currently displayed
    database. It includes references to the Treeview and Scrollbar widgets that it
    initializes.
    """
    def __init__(self, parent=None, *pargs, **kwargs):
        """Create the Frame, then populate it with subordinate widgets."""
        tk.Frame.__init__(self, parent, *pargs, **kwargs)
        self.config(height=8, width=60, background="white")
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
        """Handle a double-click on an item in the Treeview by identifying which media
        file is being double-clicked, then opening it in the configured external editor.
        """
        if not event:
            return

        region = self.the_list.identify("region", event.x, event.y)
        if region == "heading":                 # Double-clicking on a column heading should do nothing but sort twice.
            return
        try:
            view_media(self.master.master.entire_current_selection())
        except (IndexError,):                                   # nothing selected? nothing to do.
            pass

    def make_widgets(self) -> None:
        """Handle widget creation for the VideoScroller. Creates a Treeview and a
        Scrollbar that's linked to it.
        """
        the_list = MainTreeview(self)
        the_list['show'] = 'headings'

        sbar = tk.Scrollbar(self)
        sbar.config(command=the_list.yview)
        the_list.config(yscrollcommand=sbar.set)
        sbar.pack(side=tk.RIGHT, fill=tk.Y)
        sbar = tk.Scrollbar(self, orient='horizontal')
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
                    which_database: typing.Optional[mh.MetadataStore] = None) -> typing.List[str]:
        """Get the list of items that need to be inserted into the VideoScroller list for
        WhiCH_FILE. It looks up the data in  WHICH_DATABASE, which may be omitted; if it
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
        if 'tags' in file_data:
            ret.append(', '.join(file_data['tags']))
        else:
            ret.append('')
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

    def rebuild_single_list_item(self, which_file: str,
                                 which_database: typing.Optional[mh.MetadataStore] = None) -> None:
        """Rebuild the display of a single item, representing WHICH_FILE, in the list
        that represents WHICH_DATABASE. If WHICH_DATABASE is None, it is (more slowly)
        computed from the main program window's displayed database.
        """
        self.the_list.item(which_file, text=which_file, values=self._entry_data(which_file, which_database))

    def delete_list_item(self, which_file: typing.Union[str, Path]) -> None:
        """Delete a single entry from the list.
        """
        self.the_list.delete(str(which_file))

    def rebuild_list(self) -> None:
        """Rebuild the list, based on the contents of the root window's displayed_database
        MetadataStore

        # FIXME: preserve the current selection.
        """
        self.empty_list()

        columns = ['Name', 'Duration', 'Tags', 'Last Modified', 'File Size', 'Location']      # FIXME: mo' columns, mo' info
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

        self.re_sort_list()


class VideoList(tk.Frame):
    """A Frame that handles the interaction between a Treeview and a Scrollbar.
    """
    def __init__(self, parent: tk.Frame, *pargs, **kwargs):
        """Create the new VideoList, pack it, and create its subordinate widgets.
        """
        tk.Frame.__init__(self, parent, *pargs, **kwargs)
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
        self.scroller.view_media()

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
        self.scroller.rebuild_list()

    def do_delete(self):
        """Pass this on to the embedded widget that handles it.
        """
        self.scroller.do_delete()


class StatusBar(tk.Label):
    def __init__(self, parent, *pargs, **kwargs):
        tk.Label.__init__(self, parent, *pargs, **kwargs, anchor='w', relief=tk.SUNKEN)
        self.config(font=pref('statusbar-font'))
        self.receptive = True
        self.message_queue = collections.deque(['no file open'])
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

    def set_default_text(self, immediate=False) -> None:
        """Set the status bar text to its default value."""
        self.set_text(f'{len(self.master.displayed_database) if self.master.displayed_database else "No"} media files in this database.', immediate=immediate)

    def queue_default_text(self) -> None:
        """Convenience function: more self-documenting code.
        """
        self.set_default_text(False)


class DatabaseInfoWindow(tk.Toplevel):
    """A window that presents an overview of database info, including allowing editing
    of certain metadata.
    """
    def __init__(self, which_database: mh.MetadataStore,
                 parent_window: typing.Union[tk.Tk, tk.Toplevel], *pargs, **kwargs):
        tk.Toplevel.__init__(self, *pargs, **kwargs)
        self.parent_window = parent_window
        self.which_database = which_database
        self.protocol("WM_DELETE_WINDOW", self.do_close)
        self.make_widgets()

    def make_widgets(self) -> None:
        """Set up the widgets describing the database and allowing the metadata to be
        edited.
        """
        tk.Label(self, text="Location: ").grid(row=0, column=0, sticky=tk.E)
        tk.Label(self, text=str(self.which_database.file_location.resolve().parent)).grid(row=0, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Created: ").grid(row=1, column=0, sticky=tk.E)
        tk.Label(self, text=self.which_database.metadata['database created']).grid(row=1, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Files tracked: ").grid(row=2, column=0, sticky=tk.E)
        tk.Label(self, text=str(len(self.which_database))).grid(row=2, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Queued for processing: ").grid(row=3, column=0, sticky=tk.E)
        tk.Label(self, text=str(self.which_database._num_videos_to_process)).grid(row=3, column=1, sticky=tk.W, columnspan=3)
        tk.Label(self, text="Incrementally tagged: ").grid(row=4, column=0, sticky=tk.E)
        tk.Label(self, text=f"{self.which_database._num_incrementally_tagged_files} ({self.which_database._num_incrementally_skipped_files} temporarily skipped)").grid(row=4, column=1, sticky=tk.W, columnspan=3)

        tk.Label(self, text="Unique tags: ").grid(row=6, column=0, sticky=tk.E)
        tk.Label(self, text=str(len(self.which_database.all_tags))).grid(row=6, column=1, sticky=tk.W)
        self.tracks_videos_checkbutton = WrappedCheckbutton(self, text="Tracks videos")
        if self.which_database.settings['include video']:
            self.tracks_videos_checkbutton._setval(True)
        self.tracks_videos_checkbutton.grid(row=7, column=1, sticky=tk.W, columnspan=3)
        self.tracks_audio_checkbutton = WrappedCheckbutton(self, text="Tracks audio files")
        if self.which_database.settings['include audio']:
            self.tracks_audio_checkbutton._setval(True)
        self.tracks_audio_checkbutton.grid(row=8, column=1, sticky=tk.W, columnspan=3)
        self.tracks_other_checkbutton = WrappedCheckbutton(self, text="Tracks other files")
        if self.which_database.settings['include others']:
            self.tracks_other_checkbutton._setval(True)
        self.tracks_other_checkbutton.grid(row=9, column=1, sticky=tk.W, columnspan=3)

        tk.Label(self, text="Database title: ").grid(row=10, column=0, sticky=tk.E)
        self.db_title_entry = WrappedEntry(self, width=80)
        self.db_title_entry.insert(0, self.which_database.metadata['database title'])
        self.db_title_entry.grid(row=10, column=1, sticky=(tk.W + tk.E), columnspan=3)
        tk.Label(self, text="Database maintainer: ").grid(row=11, column=0, sticky=tk.E)
        self.db_maintainer_entry = WrappedEntry(self, width=80)
        self.db_maintainer_entry.insert(0, self.which_database.metadata['database maintainer'])
        self.db_maintainer_entry.grid(row=11, column=1, sticky=(tk.W + tk.E), columnspan=3)
        tk.Label(self, text="Database description: ").grid(row=12, column=0, sticky=tk.E)
        self.db_desc_entry = WrappedText(self, width=80, height=10)
        self.db_desc_entry.insert(tk.END, self.which_database.metadata['database description'])
        self.db_desc_entry.grid(row=12, column=1, sticky=(tk.W + tk.E), columnspan=3)

        tk.Button(self, text="Cancel", command=self.handle_cancel).grid(row=100, column=2, sticky=tk.E)
        tk.Button(self, text="OK", command=self.handle_OK).grid(row=100, column=3, sticky=tk.E)

        self.columnconfigure(1, weight=1)

    def handle_OK(self) -> None:
        """Handle the OK button in the dialog box.
        """
        re_scan_files = False
        if (self.which_database.settings['include video'] != self.tracks_videos_checkbutton._getval()):
            re_scan_files = True
        if (self.which_database.settings['include audio'] != self.tracks_audio_checkbutton._getval()):
            re_scan_files = True
        if (self.which_database.settings['include others'] != self.tracks_other_checkbutton._getval()):
            re_scan_files = True

        self.which_database.settings['include video'] = self.tracks_videos_checkbutton._getval()
        self.which_database.settings['include audio'] = self.tracks_audio_checkbutton._getval()
        self.which_database.settings['include others'] = self.tracks_other_checkbutton._getval()
        self.which_database.metadata['database title'] = self.db_title_entry._getval().strip()
        self.which_database.metadata['database maintainer'] = self.db_maintainer_entry._getval().strip()
        self.which_database.metadata['database description'] = self.db_desc_entry._getval().strip()

        if re_scan_files:
            if confirm_prompt("You have changed which types of files are being tracked in this database. Would you like to re-scan the folders containing files and update the database?", title="Update database?"):
                self.parent_window.set_window_status("Updating database ...", True, False)
                redirect_prints_to_status_bar(self.parent_window.status_bar, False, self.which_database.prune_missing_files)
                redirect_prints_to_status_bar(self.parent_window.status_bar, False, self.which_database.scan_for_new_files)
                self.parent_window.rebuild_list()
                self.parent_window.set_default_window_status(immediate=True)
            else:
                self.parent_window.set_window_status("Database not updated. Use File/Re-scan .. and File/Remove missing ... to update manually.", True, True)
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
        if self._is_changed() and not confirm_prompt("Discard changes to file data?"):
            return
        self.do_close()


class TaskScheduler(object):
    """An object that schedules tasks in a queue and periodically executes them. It
    executes the tasks from whichever thread launches it, of course, and its primary
    purpose is to be started from the main Tkinter thread and allow non-time-
    critical tasks to be scheduled for execution from the main TKinter thread. That
    is, this object allows Tkinter actions to be scheduled from outside of the main
    thread.

    It uses the Tkinter .after() method to execute at most a few actions per second,
    and only during idle time, so it's not suitable for actions that need to happen
    very soon. Still, actions that it executes should be quick.
    """
    def __init__(self, parent: 'MainWindow'):
        self.parent_window = parent
        self.to_execute = collections.deque()
        self.mutex = threading.Lock()
        self.parent_window.after(1, self.execute_one)       # schedule our first run as immediately as possible.

    def queue_task(self, task: typing.Callable, *pargs, **kwargs) -> None:
        """Adds TASK, a callable function, to the to_execute queue, along with its
        positional and keyword arguments.

        JSON encoding is done by the _write method because it is relatively slow, and
        doing this in the background helps to keep the process responsive when dealing
        with large files.
        """
        with self.mutex:
            self.to_execute.append({'task': task, 'pargs': pargs, 'kwargs': kwargs})

    def execute_one(self) -> None:
        """Pops a task off of the queue and executes it, if there the queue holds a
        waiting task. Executes only one task from the queue, no matter how many are
        waiting to be executed. Schedules itself to run again in a few hundred
        milliseconds.
        """
        if len(self.to_execute) == 0:
            self.parent_window.after(200, self.execute_one)
            return
        with self.mutex:
            data = self.to_execute.popleft()
            data['task'](*data['pargs'], **data['kwargs'])
            self.parent_window.after(100, self.execute_one)


class MainWindow(tk.Tk):
    """A top-level window that displays a MetadataStore object.
    """
    def __init__(self, database_to_display: typing.Optional[Path] = None,
                 *pargs, **kwargs):
        if database_to_display:
            assert isinstance(database_to_display, Path)

        tk.Tk.__init__(self, *pargs, **kwargs)
        self.minsize(150, 100)          # FIXME: is this good enough?
        self.wm_geometry(pref('window-geometry'))
        self.displayed_database = None  # Or a references to a MetadataStore.
        self.dirty = False              # True if unsaved changes have been made.
        self.subwindows = {'incremental tag': None, 'tags in database': None, 'database info': None}
        self.set_title()
        self.make_top_level_menu()
        self.status_bar = StatusBar(self)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        self.video_list = VideoList(self)
        self.video_list.scroller.the_list.bind("<Delete>", lambda *e: self.video_list.do_delete())
        self.video_list.pack(side=tk.BOTTOM, expand=tk.YES, fill=tk.BOTH)
        self.protocol("WM_DELETE_WINDOW", self.quit)
        self.scheduler = TaskScheduler(self)
        if database_to_display:
            self._load_file(database_to_display)

    def _destroy_subwindows(self) -> None:
        """Destroy any sub-windows for the MainWindow, in preparation for opening a new
        file.
        """
        for w in self.subwindows:
            if self.subwindows[w]:
                self.subwindows[w].destroy()
                self.subswindows[w] = None

    def set_window_status(self, what_text: str,
                          immediate: bool = False,
                          then_set_default: bool = False) -> None:
        """Convenience function to set the status in the status bar without having to
        dereference the SELF object to get its STATUS_BAR attribute.
        """
        self.status_bar.set_text(what_text=what_text, immediate=immediate)
        if then_set_default:
            self.set_default_window_status(immediate=False)

    def set_default_window_status(self, immediate=True):
        """Convenience function to set the window's status bar to its default text.
        """
        self.status_bar.set_default_text(immediate=immediate)

    def set_window_status_to_canceled(self, immediate=True, then_set_default=True):
        """Convenience function to set the window's status bar to display the text
        "Canceled."
        """
        self.set_window_status("Canceled.", immediate=immediate, then_set_default=then_set_default)

    def yield_current_selection(self) -> typing.Generator[Path, None, None]:
        """Generator function that yields index-IDs for the currently selected rows in
        SELF's scrolling listbox.
        """
        for ret in self.video_list.scroller.the_list.selection():
            yield Path(ret)

    def entire_current_selection(self) -> typing.List[Path]:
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
        self.video_list.rebuild_list()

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
        ans = Dialog(self, title="Discard changes?",
                     text="Save changes to {} before closing?".format(filename),
                     bitmap='questhead',
                     default=0,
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
            self.set_window_status("Waiting for save to finish ...", immediate=True)
            self.displayed_database.writer.join()
        except (AttributeError,):           # If displayed_database.writer is None, or becomes None, never mind: we don't need to wait for the writer to finish.
            pass
        tk.Tk.quit(self)

    def do_quit(self, *pargs) -> None:
        """Friendly interface to the Tkinter .quit() method for nomenclatural consistency.
        """
        self.quit(*pargs)

    def do_copy_name(self) -> None:
        """Copy the name(s) of any selected files to the clipboard.
        """
        sel = self.entire_current_selection()
        if len(sel) == 0:
            return
        elif len(sel) == 1:
            data = sel[0].name
        else:
            data = pprint.pformat([f.name for f in sel], compact=True)
        text_to_clipboard(self, data)

    def do_copy_name_and_path(self) -> None:
        """Copy the name(s) of any selected files to the clipboard, including the fully-
        qualified canonical paths to those names.
        """
        sel = self.entire_current_selection()
        if len(sel) == 0:
            return
        elif len(sel) == 1:
            data = str(sel[0].resolve())
        else:
            data = pprint.pformat([str(f.resolve()) for f in sel], compact=True)
        text_to_clipboard(self, data)

    def do_copy_JSON_data(self) -> None:
        """Copy the full data stored about any selected files in the database to the
        clipboard, in JSON format for easy parsing by other applications.
        """
        sel = self.entire_current_selection()
        if len(sel) == 0:
            return
        elif len(sel) == 1:
            data = dict(self.displayed_database[sel[0]])
        else:
            data = {str(f): dict(self.displayed_database[f]) for f in sel}
        text_to_clipboard(self, json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True))

    @trap_and_report_errors
    def do_new(self, event = None) -> None:
        """Handle the File/New command by closing the current document (saving first if
        necessary), emptying the displayed list, and resetting file-based information
        about the current save file.
        """
        if self.dirty and not self.confirm_close():        # Unsaved data? check with user first to see if we want to proceed!
            return
        loc = filedialog.askdirectory(title="Directory to save metadata in")
        if not loc:
            return
        self.displayed_database = mh.MetadataStore(file_location=Path(loc), ignore_existing_and_overwrite=True)
        options = get_data_from_user({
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

    @trap_and_report_errors
    def do_save(self, event=None) -> None:
        """Handle the File/Save command (and other pathways that do the same thing) by
        writing the database to disk. Unlike very early versions, this
        """
        if not self.displayed_database:
            self._save_as()           # We'll wind up back here after the file dialog ...
            return                      # ... so by the time that call returns, we will have already saved.
        try:
            self.displayed_database.write_data(completion_notification_func=self.say_save_finished)
            self.untarnish()
            self.update_GUI_prefs()
        except (Exception,) as errrr:
            error_message_box("Unable to save file!", errrr)

    def _save_as(self) -> None:
        """Handle the File/Save As command by asking the user where to save the
        currently displayed data, setting the relevant attributes in the object's
        instance to point to data-storage parameters, then issuing a do_save() call.

        Note that there is currently no GUI interface directly to this function: there
        should be no direct File/Save As ... command, because moving the MetadataStore
        to a new location requires a full File / Move ... operation.
        """
        filename = filedialog.asksaveasfilename()
        if filename:
            self.displayed_database.file_location = Path(filename)
            self.dirty = True
            self.do_save()
            self.set_title()
        else:
            self.set_window_status_to_canceled(True, True)

    @trap_and_report_errors
    def do_open(self, *event) -> None:
        """Handle the File/Open command by choosing a new file and opening it.
        """
        if self.dirty and not self.confirm_close():
            return                                  # Unsaved data? check with user first to see if we want to proceed!
        filename = filedialog.askopenfilename()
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
            self.set_window_status(f'File opened. {len(self.displayed_database)} media files in this database.', immediate=True, then_set_default=True)
            self.set_title()
        except (BaseException,) as errrr:
            self.set_window_status('Unable to open file.', True, True)
            error_message_box("Unable to open file!", errrr)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_revert(self) -> None:
        """Handle the Revert command."""
        if confirm_prompt("Discard all changes and revert to saved version?"):
            self._load_file(self.displayed_database.file_location)

    @only_if_DB_loaded
    @trap_and_report_errors
    def edit_database_info(self, event=None) -> None:
        """Display a "database info" informative box.
        """
        if self.subwindows['database info']:
            self.subwindows['database info'].lift()
        else:
            self.set_window_status('Gathering database info ...', True, False)
            self.subwindows['database info'] = DatabaseInfoWindow(which_database=self.displayed_database, parent_window=self)
            self.subwindows['database info'].lift()
            self.set_default_window_status(immediate=True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_move_database(self) -> None:
        """Relocate the database to a new location, adjusting the internal references
        to external files to match their new relative location.
        """
        new_path = filedialog.asksaveasfilename()
        if new_path:
            self.displayed_database.move_database(new_location=Path(new_path))
            self.rebuild_list()
        else:
            self.set_window_status_to_canceled(True, True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_recontainerize_deprecated(self) -> None:
        """Schedule recontainerization of all files in "deprecated" formats, a decision
        made by looking at the 'deprecated_containers' prefs key.
        """
        redirect_prints_to_text_box(mh.schedule_deprecated_recontainerizing, self.displayed_database)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_schedule_large_downsizing(self) -> None:
        """Schedule resizing of known videos that exceed the prefs-configured maximum
        size.
        """
        data = get_data_from_user({
            'maximum width': {'kind': int,
                              'validator': positive_integer_validator_func,
                              'initial': pref('max_video_width')},
            'maximum height': {'kind': int,
                               'validator': positive_integer_validator_func,
                               'initial': pref('max_video_height')},
            "": {'kind': 'text', 'validator': None, 'initial': 'Videos larger in either dimension will be resized to fit within the specified size'},
        })
        if data:
            redirect_prints_to_text_box(mh.schedule_large_downsizing, which_store=self.displayed_database,
                                        max_width=data['maximum width'], max_height=data['maximum height'])

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_schedule_hi_bitrate_downsizing(self) -> None:
        """Schedule re-encoding of "high bitrate" videos, a determination made based on
        the Kush-gauge characteristics defined in the preferences.
        """
        redirect_prints_to_text_box(mh.schedule_hi_bitrate_downsizing, self.displayed_database)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_schedule_spurious_stream_elimination(self) -> None:
        """Find videos with more streams than expected and check with the user to see which
        streams to keep when the next processing run happens.
        """
        redirect_prints_to_text_box(mh.schedule_spurious_stream_elimination, self.displayed_database)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_incremental_tag(self) -> None:
        """Display the Incremental Tagging window: create one if there isn't yet one, or
        bring the existing one to the top, if there is an exisint one.
        """
        if self.subwindows['incremental tag']:
            self.subwindows['incremental tag'].lift()
        else:
            files_to_tag = get_incremental_tag_mode(self.displayed_database)
            if not files_to_tag:
                return
            pruned_files = [f for f in files_to_tag if ('incrementally_tagged' not in self.displayed_database[f]) or (not self.displayed_database[f]['incrementally_tagged'])]
            if not pruned_files:
                error_message_box('There are no files that need to be incrementally tagged in this database!', None)
                return
            self.subwindows['incremental tag'] = MultiFileTaggingWindow(files_to_tag=pruned_files,
                                                                        database_to_modify=self.displayed_database,
                                                                        num_already_tagged_files=len(files_to_tag) - len(pruned_files),
                                                                        parent_window=self)

    @only_if_DB_loaded
    @trap_and_report_errors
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
        if not confirm_prompt("Really mark all files as having been incrementally tagged?"):
            self.set_window_status_to_canceled(immediate=True, then_set_default=True)
            return
        self.set_window_status('Marking all files as incrementally tagged ...', immediate=True)
        for i, f in enumerate(self.displayed_database):
            if (i + 1) % 100 == 0:
                self.set_window_status(f"Marked {i+1} files incrementally tagged", immediate = True)
            self.displayed_database[f]['incrementally_tagged'] = True
        self.set_window_status("Marked all files as incrementally tagged!", immediate=True)
        self.do_save()

    def do_mark_all_not_inc_tagged(self) -> None:
        """Mark all files in the database as not incrementally tagged.
        """
        if not confirm_prompt("Really mark all files as not being incrementally tagged?"):
            self.set_window_status_to_canceled(immediate=True, then_set_default=True)
            return
        self.set_window_status('Marking all files as not incrementally tagged ...', immediate=True)
        for i, f in enumerate(self.displayed_database):
            if (i + 1) % 100 == 0:
                self.set_window_status(f"Marked {i + 1} files not incrementally tagged", immediate=True)
            self.displayed_database[f]['incrementally_tagged'] = False
        self.set_window_status("Marked all files as not incrementally tagged!", immediate=True)
        self.do_save()

    def do_mark_any_tagged_as_inc_tagged(self) -> None:
        """Mark every file in the database that has any tags at all as being incrementally
        tagged.
        """
        if not confirm_prompt("Really mark all tagged files as having already been incrementally tagged?"):
            self.set_window_status_to_canceled(immediate=True, then_set_default=True)
            return
        self.set_window_status("Marking all files with tags as incrementally tagged", immediate=True)
        previously_marked = len([f for f in self.displayed_database if (('incrementally_tagged' in self.displayed_database[f]) and self.displayed_database[f]['incrementally_tagged'])])
        for f in self.displayed_database:
            if 'tags' in self.displayed_database[f] and self.displayed_database[f]['tags']:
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
        if not confirm_prompt("Really mark all untagged files as not being incrementally tagged?"):
            self.set_window_status_to_canceled(immediate=True, then_set_default=True)
            return
        self.set_window_status("Marking all files without tags as not incrementally tagged ...", immediate=True)
        previously_marked = len([f for f in self.displayed_database if (('incrementally_tagged' in self.displayed_database[f]) and self.displayed_database[f]['incrementally_tagged'])])
        for f in self.displayed_database:
            if ('tags' not in self.displayed_database[f]) or (not self.displayed_database[f]['tags']):
                self.displayed_database[f]['incrementally_tagged'] = False
        now_marked = len([f for f in self.displayed_database if (('incrementally_tagged' in self.displayed_database[f]) and self.displayed_database[f]['incrementally_tagged'])])
        self.set_window_status(f'Marked {previously_marked - now_marked} as not incrementally tagged.', immediate=True)
        self.do_save()

    def _get_copy_params(self, include_copy_symlinks_option: bool = True) -> dict:
        """Utility function for the next few methods: get the copy-or-symlink-to parameters
        and return them to the calling method.
        """
        data_needed={
            'Destination': {'kind': "pathdir", 'validator': directory_exists_validator, 'initial': None,},
            '': {'kind': 'text', 'validator': None, 'initial': 'Relative positions of files will be lost in copying.'},
            'Only files with these tags': {'kind': FileTaggerPane, 'validator': None, 'initial': None},
            'Skip files with these tags': {'kind': FileTaggerPane, 'validator': None, 'initial': None},
            'Copy symlinks as symlinks (not files)': {'kind': bool, 'validator': None, 'initial': False},
            'Infer tags from file names': {'kind': bool, 'validator': None, 'initial': False},
        }
        if not include_copy_symlinks_option:
            del data_needed['Copy symlinks as symlinks (not files)']
        return get_data_from_user(data_needed, window_title="Files to copy?")

    def _do_copy_or_whatever(self, which_files: typing.List[typing.Union[str, Path]],
                             new_dest: Path,
                             copy_func: typing.Callable[[Path, Path], None],
                             action_name: str) -> None:
        """Selectively copy, or symlink of whatever, files to/in another location.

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
                new_loc = new_dest / Path(f).name       # FIXME: Or is F already a Path?
                skip = False

                while (not skip) and new_loc.exists():
                    new_loc = filedialog.asksaveasfilename(initialdir=new_dest,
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
            self.set_window_status('{action_name} finished', immediate=True, then_set_default=True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_selective_copy(self) -> None:
        """Selectively copy files to another location. This collapses any directory
        structure that might exist amongst the relative files. If any files already exist
        with the same names in the destination directory, the user can rename the files to
        be copied, skip the files, or cancel the process.

        In some cases, esoteric file metadata is not copied, in the standard way of things
        that Python's shutil.copy2 routine can't copy, especially under Windows.
        """
        data = self._get_copy_params(True)
        self.set_window_status('Gathering files ...', immediate=True)
        which_files = list(self.displayed_database.complex_video_select_by_tags(data['Only files with these tags'],
                                                                                data['Skip files with these tags'],
                                                                                data['Infer tags from file names']))
        self._do_copy_or_whatever(which_files, data['Destination'], action_name="Copying",
                                  copy_func=lambda src, dest: shutil.copy2(str(src), str(dest), follow_symlinks=not data['Copy symlinks as symlinks (not files)']))

    @only_if_DB_loaded
    @not_under_windows('Microsoft Windows does not support symbolic links.')
    @trap_and_report_errors
    def do_create_selected_symlinks(self) -> None:
        """Create symlinks to selected files in another location.
        """
        data = self._get_copy_params(False)
        self.set_window_status('Gathering files ...', immediate=True)
        which_files = list(self.displayed_database.complex_video_select_by_tags(data['Only files with these tags'],
                                                                                data['Skip files with these tags'],
                                                                                data['Infer tags from file names']))
        self._do_copy_of_whatever(which_files, data['Destination'], action_name="Linking",
                                  copy_func=lambda src, dest: dest.symlink_to(src))

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_create_windows_batch_file(self) -> None:
        """Create a Windows batch script to handle copying selected files under Windows.
        """
        data = self._get_copy_params(False)
        self.set_window_status("Gathering files ...", immediate=True)
        which_files = list(self.displayed_database.complex_video_select_by_tags(data['Only files with these tags'],
                                                                                data['Skip files with these tags'],
                                                                                data['Infer tags from file names']))
        batch_file_name = filedialog.asksaveasfilename(initialfile='script.bat', title="Save batch file as ...")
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
        self.set_window_status('Windows batch file created!', immediate=True, then_set_default=True)

    @only_if_DB_loaded
    @trap_and_report_errors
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
        self.set_window_status("Gathering files ...", immediate=True)
        which_files = list(self.displayed_database.complex_video_select_by_tags(data['Only files with these tags'],
                                                                                data['Skip files with these tags'],
                                                                                data['Infer tags from file names']))
        batch_file_name = filedialog.asksaveasfilename(initialfile='script.sh', title="Save copying script as ...")
        if not batch_file_name:
            self.set_window_status_to_canceled(immediate=True, then_set_default=True)
            return
        destination = str(data['Destination'].resolve()).strip()
        if not destination.endswith(os.path.sep):
            destination += os.path.sep
        with open(batch_file_name, mode='wt', encoding='utf-8') as batch_file:
            batch_file.write('#!/bin/sh\n\n')
            batch_file.writelines([f'cp {shlex.quote(str(Path(f).resolve()))} {shlex.quote(destination)}\n' for f in which_files])
            batch_file.write('\n\necho "Copying finished!')

        # Now make it world-executable.
        os.chmod(batch_file_name, os.stat(batch_file_name).st_mode | 0o111)
        self.set_window_status("Script created!", immediate=True, then_set_default=True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_clear_processing_queue(self) -> None:
        """Clear the processing queue, so that we no longer have any plans to process any
        videos.
        """
        if confirm_prompt("Are you sure you want to empty the processing queue and forget all plans to reprocess videos?", "Really Empty Queue?"):
            self.displayed_database.empty_processing_queue(confirm=True)
            self.set_window_status("Processing queue emptied.", True, True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_process_videos(self) -> None:
        """Go ahead and start the video-processing process.
        """
        redirect_prints_to_text_box(self.displayed_database.process_videos)
        self.set_window_status("All videos processed!", True, False)
        self.rebuild_list()
        self.status_bar.queue_default_text()

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_scan_for_new_files(self) -> None:
        """Go ahead and scan known directories to see if new files have appeared. Also
        remove any files in the database that are beneath any ignore directories.
        """
        oldlen = len(self.displayed_database)
        redirect_prints_to_status_bar(self.status_bar, False, self.displayed_database.scan_for_new_files)
        self.rebuild_list()
        self.set_window_status(f"Added {len(self.displayed_database) - oldlen} files!", True, True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_prune_missing_files(self) -> None:
        """Go ahead and prune files that have disappeared from the database. Also remove
        files in the database that are beneath any ignore directories.
        """
        oldlen = len(self.displayed_database)
        redirect_prints_to_text_box(self.displayed_database.prune_missing_files)
        self.rebuild_list()
        self.set_window_status(f"Pruned {oldlen - len(self.displayed_database)} entries!", True, True)

    @only_if_DB_loaded
    @trap_and_report_errors
    @TextBoxRedirector
    def do_force_update_file_status(self) -> None:
        """Force all of the data in the database to match what's on disk in the same-named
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
        if not confirm_prompt("Are you SURE you want to force-update the database to match the files as they exist on disk? (Read the manual to see what you're getting into before doing ihis.)"):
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
                print(f"Can't operate on {Path(f).name}: the system said: {errrr}")         # FIXME: wrap in a pop-up text box!
            if ((i + 1) % 1000) == 0:
                self.set_window_status(f"Updated {i+1} entries.", True)
        self.rebuild_list()
        self.set_window_status("Finished!", True, False)
        self.do_save()

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_add_ignore_directory(self) -> None:
        """Add a directory to the "directories to ignore" list for this database.
        """
        dir = filedialog.askdirectory(title="Directory to ignore")
        if not dir:
            return
        dir = Path(dir)
        if not (dir.exists() and dir.is_dir()):
            return
        dir = utils.relative_to(self.displayed_database.file_location.resolve(), dir.resolve())
        if dir not in self.displayed_database.settings['skipped_dirs']:
            self.displayed_database.settings['skipped_dirs'].append(dir)
        self.displayed_database.prune_missing_files()
        self.displayed_database.write_data()
        self.set_window_status(f"Added {dir} to list of directories to ignore.", False, True)
        self.status_bar.queue_default_text()

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_edit_ignore_directories(self) -> None:
        """View the list of "directories to ignore" for this database.
        """
        if not self.displayed_database.settings['skipped_dirs']:
            assert False, "There are no directories currently in the ignore list!"
        directories = {str(Path(p).resolve()): {'kind': bool, 'validator': None, 'initial': True} for p in sorted(self.displayed_database.settings['skipped_dirs'])}
        validated_dirs = get_data_from_user(directories, 'View/Edit Ignore Directories')
        if validated_dirs:
            self.displayed_database.settings['skipped_dirs'] = [key for key in validated_dirs if validated_dirs[key]]
        self.displayed_database.write_data()

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_specify_holding_directory(self) -> None:
        """Specify a "holding directory," the directory from which files are imported.
        """
        dir = filedialog.askdirectory(title="Directory to move files from")
        if dir:
            dir = utils.relative_to(self.displayed_database.file_location.resolve(), Path(dir).resolve())
            self.displayed_database.settings['holding directory'] = str(dir)
            self.set_window_status(f"Set holding directory for imported files to {dir}", True, True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_forget_holding_directory(self) -> None:
        """Forget the already-specified 'holding directory,' if there is one.
        """
        if not self.displayed_database.settings['holding directory']:
            self.set_window_status('No holding directory set! Nothing to forget ...', True, True)
        elif confirm_prompt(f"Forget existing holding directory {self.displayed_database.settings['holding directory']}?"):
            self.displayed_database.settings['holding directory'] = None
            self.set_window_status("Forgot database's holding directory!", True, True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_add_strip_phrase(self) -> None:
        """Add a strip phrase to the database. A "strip phrase" is a phrase to strip from
        the beginning and end of file names as files are moved from the holding
        directory into the database.
        """
        which_str = simpledialog.askstring(title="Phrase to strip", prompt="Exact phrase to (case-insensitively) strip from the beginning and end of file names?")
        if which_str:
            self.displayed_database.add_strip_phrase(which_str)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_import_strip_phrases_from_file(self) -> None:
        """Import a list of strip phrases from a text file. The text file must be a list of
        phrases to add to the "strip phrases" list for the database, one per line.
        Leading and trailing whitespace are stripped from the strip phrases before
        they're added to the database list.

        I'ts just a plain-text list of strip phrases, not regexes or anything else
        fancy. For now, anyway.         # FIXME
        """
        which_file = filedialog.askopenfilename(title="File to import strip phrases from")
        if which_file:
            with open(Path(which_file), 'rt') as strips_file:
                strips = [l.strip() for l in strips_file.readlines() if (l.strip()) and not (l.strip().startswith('#'))]
                for s in sorted(strips, key=str.casefold):
                    self.displayed_database.add_strip_phrase(s, suppress_write=True)
            self.set_window_status(f'Added {len(strips)} strip phrases to database.', True, True)
            self.displayed_database.write_data()
        else:
            self.set_window_status_to_canceled(True, True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_edit_strip_phrases(self) -> None:
        """View (and, optionally, remove) the strip phrases that are associated with the
        current database.
        """
        if not self.displayed_database.settings['strip phrases']:
            assert False, "There are no strip phrases currently associated with the database"
        strip_phrases = {phrase.strip(): {'kind': bool, 'validator': None, 'initial': True} for phrase in sorted(self.displayed_database.settings['strip phrases'], key=str.casefold)}
        validated_phrases = get_data_from_user(strip_phrases, 'View/Edit Strip Phrases')
        if validated_phrases:
            self.displayed_database.settings['strip phrases'] = [key for key in validated_phrases if validated_phrases[key]]
        self.displayed_database.write_data()

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_move_files_from_holding_directory(self) -> None:
        """Move all files (of appropriate type) from the designated holding directory into
        a directory specified by the user, and track them in the current database.
        """
        if not self.displayed_database.settings['holding directory']:
            if not confirm_prompt('No holding directory is specified! Choose one now?'):
                self.set_window_status('Importing files from holding directory canceled.', True, True)
            self.do_specify_holding_directory()
            if not self.displayed_database.settings['holding directory']:
                self.set_window_status('Importing files from holding directory canceled.', True, True)
        data = get_data_from_user(
            {
                'Auto-rename files': {'kind': bool, 'validator': None, 'initial': True},
                'Remove strip phrases from file names': {'kind': bool, 'validator': None, 'initial': True},
                'Incrementally tag files after moving': {'kind': bool, 'validator': None, 'initial': True},
                'Include video files': {'kind': bool, 'validator': None, 'initial': self.displayed_database.settings['include video']},
                'Include audio files': {'kind': bool, 'validator': None, 'initial': self.displayed_database.settings['include audio']},
                'Include other files': {'kind': bool, 'validator': None, 'initial': self.displayed_database.settings['include others']},
                'Manually approve each file name during move': {'kind': bool, 'validator': None, 'initial': True}
             })
        if not data:
            return

        tracking_settings_modified = False
        for dialog_key, settings_key, textual_desc in (('Include video files', 'include video', 'video'),
                                                       ('Include audio files', 'include audio', 'audio'),
                                                       ('Include other files', 'include others', 'non-audio, non-video files')):
            if data[dialog_key] and not self.displayed_database.settings[settings_key]:
                if confirm_prompt(f"You checked '{dialog_key}', but this database is not currently tracking {textual_desc} files. Do you want to start tracking {textual_desc} files? (Answering 'no' will skip this time, too.)"):
                    tracking_settings_modified, self.displayed_database.settings[settings_key] = True, True
                    self.set_window_status(f'Database is now tracking {textual_desc} files.', True, True)
        if tracking_settings_modified:
            self.set_window_status('Scanning for files of newly specified types.', True, False)
            self.do_scan_for_new_files()
            self.status_bar.queue_default_text()
        dir_to_move_files_to = filedialog.askdirectory(title="Directory to move files into", initialdir=self.displayed_database.file_location.parent)
        if not dir_to_move_files_to:
            self.set_window_status_to_canceled(True, True)
            return
        dir_to_move_files_to = Path(dir_to_move_files_to)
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
            return

        always_just_cancel_one = False                          # FIXME! We currently do nothing with this!
        moved_files = list()
        while files_to_move:
            current_file = files_to_move.pop(0)
            new_file_path = utils.clean_name(suggested_name=dir_to_move_files_to / current_file.name,
                                             fixes_to_strip=self.displayed_database.settings['strip phrases'] if data['Remove strip phrases from file names'] else None,
                                             auto_rename=data['Auto-rename files'])
            if data['Manually approve each file name during move']:
                at_least_once = False
                while (new_file_path.exists()) or not at_least_once:
                    at_least_once = True
                    new_file = filedialog.asksaveasfilename(initialdir=dir_to_move_files_to,
                                                            initialfile=str(new_file_path.name),
                                                            title=f"Move {current_file.name} to ...")
                    if not new_file:
                        self.set_window_status_to_canceled(True, True)
                        return                                      # FIXME! Should we just move along to next file instead?
                    new_file_path = Path(new_file)
            new_file_path = shutil.move(src=current_file, dst=new_file_path)        # Move the file, get its new Path.
            new_file_path = Path(utils.relative_to(from_where=self.displayed_database.file_location, to_where=new_file_path))
            moved_files.append(new_file_path)
            self.displayed_database.add_file_to_database(new_file_path)

        if moved_files and data['Incrementally tag files after moving']:
            if self.subwindows['incremental tag']:
                if not confirm_prompt("Tagging the imported files will cancel the incremental tagging operation already in progress. Do you want to do that?"):
                    return
                self.subwindows['incremental tag'].done_tagging()
            self.subwindows['incremental tag'] = MultiFileTaggingWindow(files_to_tag=moved_files,
                                                                        database_to_modify=self.displayed_database,
                                                                        num_already_tagged_files=0, parent_window=self)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_scan_new_directory(self) -> None:
        """Ask the user for a directory to scan recursively for files, then scan it
        recursively, adding files found to the database
        """
        dir = filedialog.askdirectory(title="Directory to add")
        if dir:
            oldlen = len(self.displayed_database)
            redirect_prints_to_text_box(self.displayed_database.populate_all_data, which_folder=Path(dir),
                                        recurse=True, include_audio_files=self.displayed_database.settings['include audio'],
                                        include_video_files=self.displayed_database.settings['include video'],
                                        include_other_files=self.displayed_database.settings['include others'])
            self.rebuild_list()
            self.set_window_status("Added {len(self.displayed_database) - oldlen} files!", True, True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_export_JSON(self) -> None:
        """Export the database in JSON format.
        """
        file_to_save = filedialog.asksaveasfilename()
        if file_to_save:
            self.displayed_database.export_metadata(Path(file_to_save))
            self.set_window_status(f"Exported database to {file_to_save}.", True, True)

    @only_if_DB_loaded
    @trap_and_report_errors
    def do_merge_exported_JSON(self) -> None:
        """Merge an exported JSON file into the database.
        """
        file_to_merge = filedialog.askopenfilename()
        if file_to_merge:
            oldlen = len(self.displayed_database)
            self.displayed_database.import_metadata(Path(file_to_merge))
            self.rebuild_list()
            self.set_window_status(f"Added {len(self.displayed_database) - oldlen} files by merging {file_to_merge}", True, True)

    @trap_and_report_errors
    def do_current_debugging_command(self) -> None:
        """A frequently rewritten harness that just calls whatever code is needed to help
        debug whatever's currently being debugged.
        """
        print('Here is a breakpoint, do with it as you will')

    def make_top_level_menu(self) -> None:
        """Set up the top-level menus, linking them to callback handlers.

        #FIXME: we need to handle platform-specific menus better: https://tkdocs.com/tutorial/menus.html#platformmenus
        """
        top_level_menu = tk.Menu(self)
        self.config(menu=top_level_menu)

        file_menu = tk.Menu(top_level_menu, tearoff=pref('allow-tearoffs'))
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
        tracked_dirs_menu.add_command(label="Add new ignore directory ...", command=self.do_add_ignore_directory)
        tracked_dirs_menu.add_command(label="View/remove ignore directories ...", command=self.do_edit_ignore_directories)
        file_menu.add_cascade(label="Track/ignore directories ...", menu=tracked_dirs_menu)
        file_menu.add_separator()

        holding_directory_menu = tk.Menu(file_menu, tearoff=pref('allow-tearoffs'))
        holding_directory_menu.add_command(label="Specify holding directory ...", command=self.do_specify_holding_directory)
        holding_directory_menu.add_command(label="Forget holding directory ...", command=self.do_forget_holding_directory)
        holding_directory_menu.add_separator()
        holding_directory_menu.add_command(label="Add phrase to strip from beginning/end of imported files ...", command=self.do_add_strip_phrase)
        holding_directory_menu.add_command(label="Import phrases to strip from text file ...", command=self.do_import_strip_phrases_from_file)
        holding_directory_menu.add_command(label="View/remove phrases to strip from imported files ...", command=self.do_edit_strip_phrases)
        holding_directory_menu.add_separator()
        holding_directory_menu.add_command(label="Move files from holding directory to ...", command=self.do_move_files_from_holding_directory)
        file_menu.add_cascade(label="Import from holding directory ...", menu=holding_directory_menu)
        file_menu.add_separator()

        file_menu.add_command(label="Move database ...", command=self.do_move_database)

        file_menu.add_command(label='Database info ...', command=self.edit_database_info, accelerator='Ctrl+I')
        file_menu.bind_all('<Control-i>', self.edit_database_info)
        file_menu.add_separator()
        file_menu.add_command(label="Quit", command=self.do_quit, accelerator="Ctrl+Q")
        file_menu.bind_all("<Control-q>", self.do_quit)
        top_level_menu.add_cascade(label="File", menu=file_menu)

        edit_menu = tk.Menu(top_level_menu, tearoff=pref('allow-tearoffs'))
        copy_menu = tk.Menu(edit_menu, tearoff=pref('allow-tearoffs'))
        copy_menu.add_command(label="File name", command=self.do_copy_name)
        copy_menu.add_command(label="File name and full path", command=self.do_copy_name_and_path)
        copy_menu.add_command(label="All database info as JSON", command=self.do_copy_JSON_data)
        edit_menu.add_cascade(label="Copy", menu=copy_menu)

        edit_menu.add_command(label="Select All", command=not_implemented_GUI)
        edit_menu.add_separator()
        edit_menu.add_command(label="Preferences ...", command=not_implemented_GUI)    # FIXME: macOS handling?
        top_level_menu.add_cascade(label="Edit", menu=edit_menu)

        tracked_dirs_menu = tk.Menu(top_level_menu, tearoff=pref('allow-tearoffs'))
        tracked_dirs_menu.add_command(label="Process scheduled files", command=self.do_process_videos)
        tracked_dirs_menu.add_command(label="Show processing queue ...", command=not_implemented_GUI)
        tracked_dirs_menu.add_command(label="Clear processing queue...", command=self.do_clear_processing_queue)
        tracked_dirs_menu.add_separator()
        tracked_dirs_menu.add_command(label="Re-containerize deprecated formats ...", command=self.do_recontainerize_deprecated)
        tracked_dirs_menu.add_command(label="Schedule large-video downsizing ...", command=self.do_schedule_large_downsizing)
        tracked_dirs_menu.add_command(label="Schedule high-bitrate downsizing ...", command=self.do_schedule_hi_bitrate_downsizing)
        tracked_dirs_menu.add_command(label="Schedule extra stream elimination ... [#FIXME]", command=self.do_schedule_spurious_stream_elimination)
        top_level_menu.add_cascade(label="Processing", menu=tracked_dirs_menu)

        utils_menu = tk.Menu(top_level_menu, tearoff=pref('allow-tearoffs'))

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

        top_level_menu.add_cascade(label="Utilities", menu=utils_menu)
        help_menu = tk.Menu(top_level_menu, tearoff=pref('allow-tearoffs'))
        help_menu.add_command(label='About {} ...'.format(utils.__progname__), command=do_about_box)
        help_menu.add_command(label=utils.__progname__ + ' website ...', command=open_program_website)
        top_level_menu.add_cascade(label="Help", menu=help_menu)        # FIXME: additional handling on macOS?

        if pref('debugging'):
            debugging_menu = tk.Menu(top_level_menu, tearoff=True)
            debugging_menu.add_command(label="Force-rebuild file list", command=self.rebuild_list)
            debugging_menu.add_command(label="Show preferences ...", command=lambda: redirect_prints_to_text_box(pprint.pprint, dict(utils.prefs.data), indent=2))
            debugging_menu.add_separator()
            debugging_menu.add_command(label="Current test harness", command=self.do_current_debugging_command)
            top_level_menu.add_cascade(label="Debugging", menu=debugging_menu)



def setup(database_to_display: typing.Optional[Path] = None) -> MainWindow:
    """Do all required setup before the main program runs.
    """
    if database_to_display:
        assert isinstance(database_to_display, Path)

    ret = MainWindow(database_to_display)
    # any other setup goes here!
    return ret


if __name__ == "__main__":
    force_test = False
    if force_test:
        print(get_data_from_user({'name': {'kind': str, 'validator': None}, 'age': {'kind': int, 'validator': None}, 'is awesome?': {'kind': bool, 'validator': None}}))
        sys.exit(0)

    if len(sys.argv) == 1:      # Just the program name specified on the command line, no database to open.
        setup().mainloop()
    elif len(sys.argv) == 2:    # Open database specified on command line.
        setup().mainloop(Path(sys.argv[1]))
    else:
        print("Only one database can be opened from the command line!")
        sys.exit(3)
