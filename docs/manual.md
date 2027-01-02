<!--
SPDX-FileCopyrightText: [2026] [Patrick Brian Mooney]
SPDX-License-Identifier: CC-BY-SA-4.0 OR GPL-3.0-or-later
-->

# VideoDataStore Manual

This manual documents the alpha (development) version of VideoDataStore, a program by Patrick Mooney for tracking and maintaining a collection of video files. Because this is an alpha version of the program, it may change at any time. You should exercise caution when using this program to store important information and should always keep backups of information you cannot afford to lose.

Like VideoDataStore itself, this manual is still in its alpha version, and is subject to change at any time. An effort is made to keep this manual up-to-date, but inaccuracies may occasionally occur. Please [report](#appendix-reporting-bugs) any inaccuracies in this manual as if they were software bugs.

VideoDataStore is copyright 2022-26 by Patrick Mooney. It is free software released under the GNU GPL, either version 3 or (at your option) any later version. See the file [LICENSE.md](https://github.com/patrick-brian-mooney/VideoDataStore/blob/master/LICENSE.md) for details.

## Introduction

VideoDataStore is a Python (3.8 or later) program used to keep a database of information about a collection of video files. It has functions for tracking, classifying, and processing video media, as well as for maintaining a collection as a whole. VideoDataStore (VDS) is best suited to collections with well-defined boundaries that are already subdivided into folders in a common root folder on a storage medium, such as a hard disk. (I use it myself to track and maintain collections of video files on my media server and in my digital photos collection.) It assumes that the files it tracks are stored in a stable location and will not be moved by users or other programs that are not invoked directly by VDS. Collections that change frequently (other than via the addition of new items) or that have items that may be moved manually by users or by other programs may not be well-suited to using VDS to track, categorize, and maintain them.

VideoDataStore can also track audio files and other types of media, but its emphasis is on storing and processing video files. Not all functionality is yet available for audio files (and not all video-related functionality makes sense when applied to audio files!). Though VDS can maintain collections of graphics or even of non-media files, it is not well suited to doing so, and many functions will not be available for file types that are not video files.

<img src="img/icons/closed.svg" align="right" width="48">VideoDataStore stores its data about collections in invisible files with the filename `.metadata.dat`. You must avoid moving or deleting these files if you happen to see them. Deleting these files will erase all of the information stored about the collection, including (but not limited to) which files are tracked, how they have been tagged and categorized, their processing history, and plans for future processing. Moving a `.metadata.dat` (other than by using VDS's built-in functionality to perform this task) file destroys its relationships to the files it is tracking.

VideoDataStore was developed and most extensively tested under Linux. Additional testing has been performed under Windows and macOS. Functionality that does not work properly under Windows, macOS, or other non-Linux operating systems should be [reported](#appendix-reporting-bugs) as  a bug, just as any other failure to function properly would be.

VideoDataStore relies on [ffmpeg](https://www.ffmpeg.org/), a video-processing program. You should install a recent version of `ffmpeg` using your operating system's normal process for installing programs. Much of VDS's functionality is unavailable if `ffmpeg` is not installed.

<img src="img/icons/Caution.svg" align="right" width="48">In case this is not already apparent: VideoDataStore is a program intended for advanced users and requires some patience and skill to install, configure, and productively use. If you are not an advanced user, or if you find the requirements imposed by VDS as this manual describes them to be onerous, then you may find that VideoDataStore is not the right choice for tracking and maintaining your media collection.

## Contents

<!-- START doctoc generated TOC please keep comment here to allow auto update -->
<!-- DON'T EDIT THIS SECTION, INSTEAD RE-RUN doctoc TO UPDATE -->

- [Getting Started](#getting-started)
    - [Installation](#installation)
    - [Creating a new database](#creating-a-new-database)
    - [The main database window](#the-main-database-window)
- [Working With Files](#working-with-files)
    - [The File menu](#the-file-menu)
    - [Importing and exporting metadata from the database](#importing-and-exporting-metadata-from-the-database)
        - [Export format details](#export-format-details)
    - [Updating which files the database tracks](#updating-which-files-the-database-tracks)
    - [Choosing directories that are tracked or ignored](#choosing-directories-that-are-tracked-or-ignored)
    - [Working with a holding directory](#working-with-a-holding-directory)
    - [Working with the database file](#working-with-the-database-file)
        - [Displaying information about the database](#displaying-information-about-the-database)
        - [Moving a database file](#moving-a-database-file)
    - [The file information window](#the-file-information-window)
- [The Edit Menu](#the-edit-menu)
    - [Copying file metadata to the system clipboard](#copying-file-metadata-to-the-system-clipboard)
    - [Altering the file selection](#altering-the-file-selection)
    - [Application preferences](#application-preferences)
        - [The "file handling" tab](#the-file-handling-tab)
        - [The "file locations" tab](#the-file-locations-tab)
        - [The "media specs" tab](#the-media-specs-tab)
        - [The "compression" tab](#the-compression-tab)
        - [The "batch processing" tab](#the-batch-processing-tab)
        - [The "UI" tab](#the-ui-tab)
        - [The "windows" tab](#the-windows-tab)
        - [The "advanced" tab](#the-advanced-tab)
- [Processing Video Files](#processing-video-files)
    - [The Processing Menu](#the-processing-menu)
    - [The "Schedule processing" submenu](#the-schedule-processing-submenu)
    - [Processing during the incremental tagging process](#processing-during-the-incremental-tagging-process)
    - [Manually specifying parameters and constraints](#manually-specifying-parameters-and-constraints)
- [The Utility Menu](#the-utility-menu)
    - [Tagging files](#tagging-files)
        - [Incremental tagging](#incremental-tagging)
        - [Displaying and editing tags in the database](#displaying-and-editing-tags-in-the-database)
        - [Controlling marking as incrementally tagged](#controlling-marking-as-incrementally-tagged)
    - [Selective file copying](#selective-file-copying)
    - [Working with plug-ins](#working-with-plug-ins)
        - [Plug-in basics](#plug-in-basics)
        - [Plug-ins installed by default](#plug-ins-installed-by-default)
            - [Visualizations](#visualizations)
- [Appendix: Batch Processing from the Command Line](#appendix-batch-processing-from-the-command-line)
- [Appendix: Writing VideoDataStore Plug-Ins](#appendix-writing-videodatastore-plug-ins)
    - [How VDS interacts with plug-ins: An overview](#how-vds-interacts-with-plug-ins-an-overview)
    - [A skeleton plug-in](#a-skeleton-plug-in)
        - [Overview and class-level attributes](#overview-and-class-level-attributes)
        - [The `__init__()` method](#the-init-method)
        - [The `do_processing()` method](#the-do_processing-method)
    - [Examples](#examples)
- [Appendix: Reporting Bugs](#appendix-reporting-bugs)
- [Copyright and Attributions](#copyright-and-attributions)
    - [VideoDataStore program](#videodatastore-program)
    - [User manual](#user-manual)
    - [Third-Party Assets](#third-party-assets)

<!-- END doctoc -->

## Getting Started

### Installation

VideoDataStore (VDS) is a Python program requiring Python version 3.8 or later. If you do not already have a suitable Python version installed on your computer, you can install one from [python.org](python.org), or from your operating system's App Store or other software installation service. 

Once you have installed a suitable version of Python, you should put VideoDataStore in a convenient location where you can easily invoke it. You can download it into such a location from a terminal by using [Git](https://git-scm.com/), for instance by doing something like this (using Linux's `bash` shell as an example):

```bash
mkdir -p ~/bin/VideoDataStore
git clone git@github.com:patrick-brian-mooney/VideoDataStore.git
```

If you prefer to install VDS manually, you can download a `.zip` file into a convenient location, then unzip it.

Run `gui.py` inside the source folder to launch VideoDataStore. You might do this in your operating system by double-clicking on that file, assuming that Python code is properly associated with the Python interpreter in your operating system, or by typing `./gui.py`, or `python3 gui.py`, or `python3.exe gui.py` or something similar in a terminal. Consult [the Python documentation](https://docs.python.org/3/tutorial/interpreter.html) if you need help figuring out how to do this. You may find it helpful to create a launcher in your operating system's main taskbar, launcher, Start menu, or other top-level interface to spare you from having to locate the VDS folder and manually launch the program.

Should you choose, you can also specify a particular database to open on launch from the command line by typing something like:

```bash
./gui.py /mnt/media-server/.metadata.dat
```

... or you can register `gui.py` as the program (or one of the programs) used to handle `.dat` files by your operating system. Consult your OS documentation for details.

Leave the other files and folders in that location alone: they are parts of the VDS program and need to be left where they are for the program to function. (The exception is the file `batch.py`, which advanced users can use to batch-process files that need to be processed. See [Appendix: Batch Processing from the Command Line](#appendix-batch-processing-from-the-command-line), below, for details.)

### Creating a new database

When VideoDataStore is first launched without specifying a database to open, it displays an empty database window. Choose **New** from the **File** menu, or type **Ctrl+N** on your keyboard. VideoDataStore will ask you to choose a directory where the invisible `.metadata.dat` file will be stored. You should choose a directory at (or above) the highest level in the directory (or drive) tree in your file system where files will be stored. For instance, if you store your video files in `/mnt/media-server/TV` and `/mnt/media-server/movies`, then the ideal place to store the database itself is in (or possibly above) `/mnt/media-server`. Choosing `/mnt/media-server` as the directory to store the database in will create a new database at `/mnt/media-server/.metadata.dat`.

Once you have chosen where the database will be stored, VDS will present you with options for conducting an initial scan of the directory where the database is stored and its subdirectories:

![*Options for the initial scan of the directory where metadata is stored*](img/add-files.png)

Checking **Search subdirectories** will not only scan the directory where the database is stored, but also that directory's subdirectories, and *their* subdirectories, recursively to the lowest levels of the file system.

Checking **Include video files** will add any video files found during the scan to the new database. Checking **Include audio files** will add any audio files found during the scan to the new database. Checking **Include other files** will add any non-video, non-audio files found to the new database. Whether VDS considers a file to be a video file or an audio file is determined by the file extensions of individual files it encounters. Which extensions are considered to fall into these categories is configurable and can be changed in its Preferences dialog box. See the [Application Preferences](#application-preferences) section of this manual for more information.

At this point, you can still cancel the creation of the new database by clicking the **Cancel** button. When you click **OK**, VDS will scan through the location where the database was created (and its subdirectories, if you chose *Search subdirectories*) for files of the type(s) you specified.

When the scan has completed, the main window will be populated with the files found in the initial scan. You can later add more directories to the list of directories that VDS tracks; see [Choosing directories that are tracked or ignored](#choosing-directories-that-are-tracked-or-ignored), below. You can also re-scan the directories where VDS found files on its initial scan, and their subdirectories, at any time by choosing **File** > **Re-scan known directories for new files ...** from the main window's menu.

### The main database window

The main database window consists primarily of a list of the files in the database:

![The main database window, showing a view of files available in the database.](img/main-window.png)

Note the **status bar** at the bottom of the main window; it displays information about the current processing action; or about the most recent processing action, if one has recently finished; or about the current selection, if no processing action has recently completed.

You can click on column headings above the file list to choose which is the basis for sorting the file list. Clicking again on the same column heading will reverse the sort order. Right-clicking the file list's column headings allows you to choose which columns are visible and to change the order in which columns are displayed.

The **Quick filter** field above the file list allows you to quickly find information in the file list by eliminating items that do not match a phrase you type. (The exact methodology used for matching can be specified by choosing a methodology from the **Match by** menu.) Items filtered out when you type in the Quick filter are not removed from the database, but merely not displayed while filter text that they don't match is in the field. They will reappear when the field changes or is cleared; you can clear it immediately by typing the **Escape** key on your keyboard while the Quick filter field has keyboard focus.

You can interact with the file list in the main window by clicking on files to select them, then using the program's menus to perform actions on the selected files. You can use standard modifier keys on your operating system, such as Shift and Control, to select multiple files, and can use standard keyboard interactions, such as the arrow keys on your keyboard, to work with the selection.

Double-clicking a file (or hitting the **Enter** or **Return** key on your keyboard) will open all currently selected files in the media player you have configured VDS to use. (See [Application Preferences](#application-preferences) for more information choosing a media player for VDS to use.)

Right-clicking one or more selected items in the main file list provides a contextual menu allowing you to quickly perform common tasks on those files:

![The context menu displayed when right-clicking on the main file list.](img/main-window-context-menu.png)

**Play video(s)** will use your selected media player to open the selected video(s).

**Video info** will show technical information about the selected video or videos, opening multiple windows if multiple windows are selected. See [The file information window](#the-file-information-window) for more information.

The **Open with ...** menu contains an **Add helper application ...** item that allows you to choose programs other than your primary media player that you want to be able to quickly open video files with. Once you choose a program with "Add helper application," its name will appear in the "Open with ..." list. The programs that appear in this list can be managed by choosing **Open with ...** > **View/edit helper applications ...**. This will display a dialog box listing all of the helper applications you have configured VideoDataStore to use. Clear the checkbox next to an application's name and click **OK** to remove it from the "Open with ..." menu.

**Delete video(s)** will remove the selected video or videos from the database. Depending on how you have configured VDS to behave, it may or may not ask for confirmation first, and it may or may not also delete the selected files from disk. See [Application preferences](#application-preferences) for more information. If you remove files from the database but not from disk, they may be added back into the database later if you re-scan the directories for files that are not yet in the database. See [Updating which files the database tracks](#updating-which-files-the-database-tracks) for more information.

**Rename video(s)** will display your operating system's standard "Save as" dialog box, allowing you to rename and/or move the selected file(s). (If multiple files are selected, a separate dialog box will be displayed for each.) The information that VDS is tracking for each file will continue to be associated with the file under its new name and in its new location. To avoid strange behavior, you should not relocate a file to a location in your file system hierarchy that is not in or beneath the directory containing the database file itself, which tracks the information for the files in the database.

**Tag videos ...** allows you to quickly apply one or more tags to all selected videos. See [Tagging files](#tagging-files) later in this manual for more information.

**Clear tags...** will remove all tags that you have applied to the selected file(s), after displaying a confirmation dialog. See [Tagging files](#tagging-files) later in this manual for more information.

**Move to front of incremental tagging queue** will take the selected files and move them to the front of the current list of files waiting to be incrementally tagged. It will move the selected files to the front of the queue of files waiting to be tagged even if they have already been incrementally tagged, and even if they have been skipped on the current incremental tagging pass. You must already be currently engaged in an incremental tagging process for this operation to work. See [Incremental tagging](#incremental-tagging), later in this manual, for more information.

**Create playlist for selected videos...** allows you to create and save a playlist file that refers to the videos currently selected in the main window in one of the variations of the `.m3u` format (understood by most media players). The "playlist type" option in the resulting dialog box allows you to choose between `.m3u` files (in your operating system's default text-encoding format) or `.m3u8` files (which are encoded using Unicode's UTF-8 text format) and whether the playlist created will use "absolute" or "relative" file paths. "Relative" file paths represent the files in the created file list relative to the location where the playlist is created (and *not* relative to the database itself, unless you choose to create the playlist in the same directory where the database is stored!). "Absolute" file paths represent the location of the files in the playlist relative to the root of your file system (or, under Windows, to the root of a drive with a drive letter). Checking the **Open playlist in default player** checkbox will automatically use your default media player after the playlist is saved; you can configure which media player on your system this is in the [Application preferences](#application-preferences). Checking the **Open playlist in helper app** checkbox will allow you to choose one of your configured helper applications in which the playlist will be opened; see the discussion of the **Open with...** menu above for information on how to configure these helper applications.

The **Schedule processing** submenu allows you to schedule processing operations for the selected files that will be applied during the next batch processing run. See [Processing Video Files](#processing-video-files), later in this manual, for more information about these operations.


## Working With Files

VideoDataStore (VDS) stores metadata about a collection of video (and/or other media) files. All of this data is stored in a `.metadata.dat` file that should be at the same, or a higher, level of the file system hierarchy as the files being tracked. It is important that you never move or delete this file from outside of VideoDataStore itself; doing so will destroy its relationship to the files whose information it is tracking. (VDS tracks information for files based on their position in the file system *relative to the database file itself*.)

Similarly, once a video or other media file is tracked in a VDS database, you should only use VDS itself to move or rename that file; moving or renaming it with your operating system's file manager or another program will destroy the relationship between the files and the database.

You can process a file that is in a VDS database using another program, even if it is not invoked directly from the VideoDataStore program, provided that the program you use to process the files doesn't change the file's name. VDS will notice that the file has changed next time it looks at the file.

### The File menu

Commands for manipulating the files contained by the current VideoDataStore database, and for working with the database file itself, are contained in the **File** menu in the main window.

![VideoDataStore's main File menu.](img/file-menu.png)

**File** > **New** allows you to create a new database. If you currently have a database open that contains unsaved changes, you will be prompted to save that database. See [Creating a new database](#creating-a-new-database), above, for more information about this process.

**File** > **Open..** allows you to choose a new database file to open. If you currently have a database open that has unsaved changes, you will be prompted to save those changes before it is closed.

**File** > **Save** commits all changes that you have made to the metadata stored in the database to disk in the database file itself. VDS attempts to automatically save this data to disk after changes are made, but it is currently a piece of alpha software, and (out of an abundance of caution) you should always manually save a database file before closing it or quitting the program.

### Importing and exporting metadata from the database

VideoDataStore allows you to export the metadata tracked in a database to the JSON format, a widely used data-interchange format understood by programs written in many programming languages. See [Export format details](#export-format-details), below, for more information about exactly how this data is structured.

**File** > **Export metadata as JSON ...** allows you to export all of the metadata tracked in VDS database to a JSON file. Choosing this option allows you to select which bits of information tracked by VDS are exported in the resulting file; by default, all boxes are checked, meaning that all of the information VDS tracks will be exported. Deselect some of these boxes if you do not want to export specific types of information. If you export metadata to a location other than the same location where the database itself is located, it will also include a **track files in database relative to export location** option; selecting this option will represent the files in the exported metadata relative to the location where the JSON file is exported, rather than relative to the location of the original database that you are currently working with. Note that choosing this option produces files that VDS itself cannot later import! It might be useful if you are trying to export the file for use with another program, however.

**File** > **Merge exported metadata ...** allows you to take a  JSON file exported by "Export metadata as JSON," described above, and merge its information back into the database you are working with. Not all JSON files can usefully be imported by VDS; they must represent the same type of data using the same data ontology described in [Export format details](#export-format-details), below. Note that VDS also currently cannot import JSON files that it exported with the "track files in database relative to export location" option.

#### Export format details

JSON files exported by VDS represent the data from the database as a JSON key-value store in which the filename (relative to the location of the database, by default, or to the location of the exported file, if that option is chosen during export) is the key. The value stored under that key contains the data associated with the file, in the format that VDS uses internally.

Currently, this is the only export format that VDS supports. If you need other export formats, you can write code to produce them that works with VDS's plug-in system; see [Writing VideoDataStore Plug-Ins](#appendix-writing-videodatastore-plug-ins) for more information. You can also write a VDS patch and contribute it to [the program's repository](https://github.com/patrick-brian-mooney/VideoDataStore), if you believe it to be generally useful.

### Updating which files the database tracks

**File** > **Re-scan known directories for new files ...*** looks for new files in the directories that a database tracks. If it finds any, it examines them and adds them to the database.

**File** > **Prune missing files from database ...*** looks through the database for files that no longer exist on disk. If it finds any, it permanently removes their information from the database. Note that this irrevocably discards information that VideoDataStore has tracked about fie file(s) removed from the database, such as the history of processing that VideoDataStore has performed on the file! This information cannot be recovered once discarded.

**File** > **Rename files in database to clean names ...** provides a utility by which files in a database can have their filenames "cleaned" (i.e., files are renamed to have names that meet certain aesthetic criteria), which is sometimes helpful for files downloaded from online sources or from heterogeneous archives.

![Options in the Rename files in database to clean names dialog box.](img/clean-filenames.png)

Choosing **Remove whitespace from beginning and end of name** will strip leading and trailing spaces, tabs, and other whitespace characters from file names.

Choosing **Remove strip phrases from beginning and end of name** will remove leading and trailing instances of so-called "strip phrases" from file names. "Strip phrases" are phrases that you can configure to automatically remove from phrases when adding files to a database from a *holding directory*. Checking this box in this dialog allows them to be removed from the beginning and end of the names of files that are already in the database, as well. See [Working with a holding directory](#working-with-a-holding-directory), below, for more information about how to configure strip phrases.

Choosing **No extra period before extension** will eliminate multiple periods at the end of filenames, so that a file called (for instance) `graduation...mp4` is renamed to `graduation.mp4`.

Choosing **Extension must be lowercase** will force the letters in the file extension to be lowercase, so that (for instance) `violin recital.MKV` is renamed to `violin recital.mkv`.

Choosing from the **All-caps names** menu gives you choices for how to handle filenames that contain only capital letters while the cleanup process is running. Choosing "Leave all caps" will leave these filenames as they are. Choosing "Make all lowercase" will change these filenames to all-lowercase versions. Choosing "Make title case" will change the filenames so that the first letter of each word is capitalized and the rest of the word is lowercase.

Choosing **Limit filename length** allows you to specify a maximum length tow hich file names will be limited after cleaning. You can also choose whether this limit will be applied at word boundaries only (by choosing "Word" from the **split on** menu), or if you want filenames to be chopped at exactly the specified length even if this is in the middle of a word (by choosing "Character" from the **split on** menu).

When VideoDataStore is renaming files, it is possible that its changes may produce names that duplicate the names of other files in the same directory. You can control how VDS handles this situation with the **Handle filename conflicts by** menu. Choosing "Prompt" will cause VDS to ask you to manually specify a name for the file that needs a new name; choosing "Make new unique name" will cause VDS to find a new, unique name for the file.


### Choosing directories that are tracked or ignored

When you first create a database, VideoDataStore tracks files of the appropriate types in the same directory as the database file itself (and, optionally, subdirectories of that directory.) You can add additional directories to the list of directories tracked in a database with **File** > **Track/ignore directories** > **Track new directory, adding files ...***. Once you've selected a new directory, VDS will scan that directory for files of the media types that the database tracks and add them to the database.

If you want to change which types of files VDS tracks in a database, you can do so from the database information window. See [Displaying information about the database](#displaying-information-about-the-database), below.

If you want to ignore specific directories that are contained within the part of your file system that a database is tracking—for instance, if you have "working" directories used to produce final video files in the folders containing those final video files, and want to ignore these "working" directories—you can use the **File** > **Track/ignore directories** > **Add/remove directories to ignore ...**. That will open a dialog box: 

![Editing the list of directories to ignore.](img/add-remove-ignore-directories.png)

In this dialog box, use the **Add** button to add new directories to the list of directories to ignore. Use the **Delete** button to remove directories from the list of directories to ignore.

<img src="img/icons/Information.svg" align="right" width="48">The **Move up** and **Move down** buttons in this dialog have a minimal impact on how ignore directories function and will be removed in a future version of VideoDataStore.

### Working with a holding directory

A **holding directory** is a directory you designate to hold videos before you move them into the parts of your file system that a VideoDataStore database tracks. Using a holding directory allows you to move videos into your database in a controlled way, organizing them and cleaning their filenames during a controlled import process. A holding directory need not be in the same part of the file system that your database tracks, although it can be if that is more convenient for you. A holding directory is also not automatically ignored during directory scans, as explained in [Choosing directories that are tracked or ignored](choosing-directories-that-are-tracked-or-ignored), above; if you want your designated holding directory to also be ignored during directory scans (perhaps because it is part of the same fileystem hierarchy that contains the files the database tracks), see that section for instructions about adding the holding directory to the list of the directories to ignore.

Note that it is not necessary for files being added to a database to pass through a holding directory; a holding directory is a convenience for a certain type of workflow that you need not use unless it is convenient for you. (You can, for instance, simply add new directories to the database, as specified in [Choosing directories that are tracked or ignored](#choosing-directories-that-are-tracked-or-ignored), above. Or you can move new files directly into a directory that a database is already tracking, then re-scan known directories using the functionality described in [Updating which files the database tracks](#updating-which-files-the-database-tracks), above.)

Specify the directory you want to use as a holding directory with **File** > **Import from holding directory** > **Specify holding directory ...**. You can remove the current holding directory's status as a holding directory by choosing **File** > **Import from holding directory** > **Forget holding directory ...**. Only one directory can be designated as a database's holding directory at a time.

When you move files from your holding directory into your repository, you can specify "strip phrases" to be removed from the beginnings and endings of filenames (this can be useful, for instance, if you are bulk-downloading videos from a website that puts its name into the filenames of the videos you download). You can manually modify the list of strip phrases a database uses with **File** > **Import from holding directory** > **Add/remove phrases to strip from imported file names ...**, which will display a dialog box:

![Dialog box allowing you to add and remove strip phrases](img/add-remove-strip-phrases.png)

To add a new strip phrase, use the **Add** button, then type the phrase you want to add. To delete an existing phrase from the list, click on that phrase in the **Phrases** list and the **Delete** button. You can move a phrase higher or lower in the list by clicking on the phrase and using the **Move Up** or **Move Down** buttons. (Strip phrases are removed in the order that they appear in the list, so the relative position of a phrase can affect the final results.)

If you have a large number of strip phrases that you want a database to import all once, you can use **File** > **Import from holding directory** > **Import phrases to strip from text file ...** and specify a text file containing those phrases, one per line. (The file containing the strip phrases must be saved in Unicode's UTF-8 encoding.)

When you are ready to move files from your holding directory into one of the directories tracked by your database, choose **File** > **Import from holding directory** > **Move files from holding directory to ...**. VideoDataStore will display a dialog box allowing you to choose how the import operation will behave:

![Options dialog for moving files from a holding directory.](img/move-from-holding-directory-dialog.png)

In this dialog box, specify the directory to which the files should be moved in the **Directory to move files to** field, either by typing its path into the text entry field or by using the **Choose** button.

Choose **Auto-generate new filename** if you want VideoDataStore to avoid overwriting existing files by automatically renaming the files you are importing to avoid filename clashes. 

Choose **Remove strip phrases from file names** if you want VDS to automatically remove the phrases you have designated "strip phrases" from the beginning and end of filenames during file import. 

Regardless of whether you have or have not chosen "Auto-generate new filename" and "Remove strip phrases from file names", you can choose to approve each filename as it is moved into the directory by selecting "All" from the **Manually approve file names during move** menu. If you only want to intervene when an imported file would replace an existing file in the same folder, select "Conflicts only" instead. (Note that you will never see a conflict if you have checked the "Auto-generate new filename" checkbox.) You can instead select "None" on the "Manually approve file names during move" menu if you never want to be asked about filenames; note that this may result in some existing files being overwritten if you have not checked the "Auto-generate new filename" checkbox.

Select the **Include video files**, **Include audio files**, and **Include other files** to control which file types are imported while moving files from the holding directory. If you choose a file type that is not yet being stored and tracked in the database—for instance, if you choose to import audio files into a database that currently only stores video files—VDS will ask you to confirm this is really what you want to do. Once you have done so, VDS will include files of the new kind in subsequent directory-update scans.

Select **Incrementally tag files after moving** to begin an incremental tagging process including only the files that have been imported the files have been moved into the database. This will fail if an incremental tagging process is already running at the time you import files from the holding directory. See [Incremental tagging](#incremental-tagging), below, for more information about the incremental tagging process.

Check the **Limit imported files** checkbox to limit the total number of files you import at one time. You can specify the maximum number of imported files in **number of files**. Which order those files are imported in can be controlled by choosing  an option from the **Import order** menu: "By file date" imports the earliest files first; "Alphabetic" imports the files in alphabetical order (or what your operating system thinks of as the default sort order for file names, which is probably approximately, but not quite exactly, the same thing);  "Random" imports the files in a randomly chosen order; "By video play time" imports the shortest videos first; "By file size" imports the videos that take up the least disk space first; and "By video frame size" imports the files with the smallest frame size first. If you want to reverse the import order (to import the newest videos first instead of the oldest, for instance, or the videos with the largest frame size instead of the smallest first), select the **reverse order** box.

Once you have selected your options, click the **OK** button. VideoDataStore will take each media file of the appropriate type that it finds in your holding directory (but not its subdirectories!), up to any limit chosen in the options dialog, in the order you have chosen in the options dialog, and process its name according to the options you have selected, then move it into the directory you have selected as the target directory (with "Directory to move files to" in the options dialog). Once it has moved all of these files into the directory you specified, if you chose "Incrementally tag files after moving," it will give you a chance to apply tags to those files by beginning an incremental tagging process that iterates over only the files that it has imported. See [Incremental tagging](#incremental-tagging), below, for more information about the incremental tagging process.


### Working with the database file

<img src="img/icons/Caution.svg" align="right" width="48">VideoDataStore (VDS) stores metadata about a collection of video (and/or other media) files. All of this data is stored in a `.metadata.dat` file that should be above all of the files being tracked in the file system hierarchy. It is important that you never move or delete this file from outside of VideoDataStore itself; doing so will destroy its relationship to the files whose information it is tracking. (VDS tracks information for files based on their position in the file system *relative to the database file itself*.)

Similarly, once a video or other media file is tracked in a VDS database, you should only use VDS itself to move or rename that  file; moving or renaming it with your operating system's file manager or another program will destroy the relationship between the files and the database. 

<img src="img/icons/Information.svg" align="right" width="48">You can process a file from a VDS database using another program, even if it is not invoked directly from the VideoDataStore program, provided that the program you use to process the files doesn't change the file's name. VDS will notice that the file has changed next time it looks at the file.

#### Displaying information about the database

You can see information about the current database by choosing **File** > **Database info ...**. VideoDataStore will analyze the database and display some basic information about it:

![The database information window](img/database-info-window.png)

**Location** specifies where in your file system the database file itself is located.

**Created** shows the date and time the database was created.

**Files tracked** shows the total number of files the database tracks.

**Queued for processing** shows how many files are currently waiting to be processed. (See [Processing Video Files](#processing-video-files), below, for more information.)

**Incrementally tagged** shows the number of files that have been tagged using the incremental tagging process. (See [Incremental tagging](#incremental-tagging), below, for more information about the incremental tagging process.)

**Unique tags** shows the number of unique tags that have been applied to files in this database.

The **Tracks videos**, **Tracks audio files**, and **Tracks other files** indicates which kinds of files the database tracks. You can select or clear checkboxes to control kinds of files VDS will add on future scans. (Deselecting file types will not cause files that are already added to be removed from the database.)

**Database title**, **Database maintainer**, and **Database description** are free-entry fields that you can use to enter information about the database for your own purposes.

#### Moving a database file

If you need to move a database file to a new location, select **File** > **Move database ...** and select the new location for the database. VideoDataStore will adjust its internal references to the files it tracks and then move the database.

<img src="img/icons/Information.svg" align="right" width="48"> You should *always* use **File** > **Move database ...** from within the VideoDataStore program if you need to relocate a database relative to the files it tracks. Moving the database using your operating system's file manager or another program can destroy the relationship between the database and the files it tracks.

<br clear="both">

<img src="img/icons/clock.svg" align="right" width="48"> Moving a database can be a slow operation, especially if the database contains multiple files or those files are stored on slow media, because VDS needs to adjust the reference to every file it tracks. In general, it is best to think through your data organization when creating the database in the first place so that it is rarely or never necessary to move the database file itself.

<br clear="both">

### The file information window

To display detailed information about a file in the database, right-click on the file and choose **Video info ...** from the context menu. This will display the media information window:

![The media information window for a file in a database.](img/file-info-window.png)

This window will display the location of the folder containing the file (**Full path**); when the file was originally added to the database and when its file-related information was last updated (**Originally cached** and **Cached info updated**), and the amoung of disk space that the file takes to store (**File size**).

Technical information about the media file are displayed in the **Media playtime**, **Media bitrate**, **Total number of streams**, **Number of audio streams**, **Audio sample rate**, **Audio channels**, **Number of video streams**, and **Video dimensions** fields. Depending on the technical details of how an individual piece of media is stored, some of these fields may not apply, and VideoDataStore may be unable to determine these characteristics in some cases.  When either of these is the case, the dialog box will display an indication that VDS cannot display the relevant information instead of displaying the information.

**Recompressed** means that the video has been re-processed by VideoDataStore at some point in the past. See [Processing Video Files](#processing-video-files), below, for more information about this recompressing video files.

The **Tags** field shows the tags that have been applied to the file. Tags are separated by spaces; to include spaces (or tabs or other whitespace) as part of a tag, surround the tag with double quotes. See [Tagging files](#tagging-files), below, for more information about tags and how to apply them. You can directly edit the tags here in the file information window.

The **Parameters** field shows the technical details of how the file will be processed next time a batch processing run of files in the database occurs: it shows the exact parameters that will be passed to the `ffmpeg` program when that program is used to process the file. See [Processing Video Files](#processing-video-files), below, for more information.

There are several buttons at the bottom of the window providing access to more advanced information about the file described by the file information window.

The **FFProbe Info** button shows detailed information about the internal structure of the file being described by the file information window. It obtains this information by analyzing the file with `ffprobe`, a program that is installed as part of the `ffmpeg` package. Pressing the "FFProbe Info" button will display the literal output of ffprobe's analysis 

The **Processing History** button will show you the dates and times when this file was processed by VideoDataStore, and the exact `ffmpeg` command-line that was used to perform the processing. See the `ffmpeg` documentation for help interpreting these parameters.

The **Advanced Processing** button shows constraints that will be applied to this file next time it is processed *aside from* the command-line parameters that will be passed as arguments to `ffmpeg`. See [Processing Video Files](#processing-video-files), below, for more information about these settings.

## The Edit Menu

The Edit menu contains several items that you are likely to expect to find in the Edit menu of an application.

![VideoDataStore's Edit menu.](img/edit-menu.png)

### Copying file metadata to the system clipboard

Choosing **Edit** > **Copy** allows you to copy several different kinds of information about the file(s) selected in the main window to the system clipboard.

Selecting **Edit** > **Copy** > **File name** will copy the filename of the selected file(s) to the system clipboard. If more than one file is selected, the names of all files will be copied, using JSON list syntax: the individual filenames will be surrounded by quotes, with a comma in between items, and the entire list will be enclosed by square brackets.

Selecting **Edit** > **Copy** > **File name with full path** will behave exactly as Edit > Copy > File name, except that each filename will include the full path to the file, beginning at the file system root (or, under Windows, the drive letter on which the file resides).

Selecting **Edit** > **Copy** > **Tags as quoted string** will copy the tags for the selected file(s) in VideoDataStore's "quoted string" format: the list of tags will be copied as a textual string, with spaces in between individual tags; tags that themselves contain spaces, other types of whitespace, or "special characters" (as defined by the implementation of Python on your operating system that you are running; often, this includes backslashes, quotation marks question marks, asterisks, and possibly other characters) will be surrounded by quotation marks to indicate that they are a single tag meant to be interpreted literally.

If you copy tags for multiple entries using this menu item, VideoDataStore will use the JSON key-value object syntax to copy the tags, in which the key for each entry will be an entry's filename, and the value will be the tags for that file, represented as a quoted string.

Selecting **Edit** > **Copy** > **All database info as JSON** will copy absolutely all of the information that VDS has about the selected item(s) using JavaScript's key-value object syntax. If multiple files are selected, each JSON key-value object itself appears as the value of an enclosing object that uses the filename of the item as the key.

### Altering the file selection

In addition to using the keyboard and mouse interactions that are standard in your operating system to interact with the file selection in the main window, there are several menu items in the Edit menu that can alter the selection.

Choosing **Edit** > **Select** > **Select all** will select all items in the main window's file list.

Choosing **Edit** > **Select** > **Select none** will deselect all items in the main window's file list.

Choosing **Edit** > **Select** > **Invert selection** will select every item in the main window's file list that is not selected at the time when the option is chosen, and will deselect every item that is selected at that time.

There are several other ways to affect the selection in VideoDataStore in conjunction with various other parts of the program's functionality. For instance, the [incremental tagging process](#incremental-tagging) will select each file that it asks you to tag while the process is engaged, and the [Tags in Database](#displaying-and-editing-tags-in-the-database) window lets you select files in the main window that are tagged with specific tags. See those sections of the manual for more information about those processes.

### Application preferences

Choose **Edit** > **Preferences ...** to display VideoDataStore's Preferences dialog. The dialog box has multiple panes for displaying options that can be used to configure the program. Click on the tabs along the top of the dialog to switch which pane is displayed.

#### The "file handling" tab

This tab contains options that control how VideoDataStore (VDS) treats files on disk while it performs its various operations.

![The "file handling" tab of the Preferences window](img/prefs-file-handling.png)

If **Confirm before deleting database entry** is selected, VideoDataStore (VDS) will ask you to confirm before it removes an entry from the database.

If **Delete file with database entry deletion** is selected, VDS will also delete the file the database entry represents from disk when it deletes an entry in the database.

If **Confirm file deletion** is selected, VDS will also ask you to explicitly confirm that a file should be deleted from disk before it does so.

If **Auto-play media during tagging** is selected, VDS will automatically play each media file in your selected media player when it begins the incremental tagging process for that file. See [The "file locations" tab](#the-file-locations-tag), below, for information about configuring VDS to use your chosen media player. See [Incremental tagging](#incremental-tagging), below, for more information about the incremental tagging process.

The individual characters entered into the **Characters to strip from right and left of filenames** field will be automatically stripped from the beginnings and endings of files that are imported from a holding directory. See [Working with a holding directory](#working-with-a-holding-directory), above, for more information about using holding directories to clean filenames when moving files into a database.

#### The "file locations" tab

This tab specifies the locations of files and directories that VideoDataStore (VDS) needs to operate. 

![The "file locations" tab of the Preferences window](img/prefs-file-locations.png)

The **location of FFmpeg** field specifies the location of the `ffmpeg` program on your system. VDS relies on `ffmpeg` for many operations, including carrying out processing operations that you specify from within VDS. It tries to determine where you have `ffmpeg` installed when it first runs, but if it is unable to do so, or if you want to use a specific version of `ffmpeg` installed elsewhere on your system, you can specify the exact path to that program by typing the full path, or by clicking the **Choose...** button and navigating to that program in the file dialog that appears.

The **location of FFprobe** field specifies the location of the `ffprobe` program on your system. `ffprobe` is a utility program usually installed with `ffmpeg`, and VDS relies on it for many operations, including determining the technical characteristics of video files. VDS tries to determine where you have `ffprobe` installed when it first runs, but if it is unable to do so, or if you want to use a specific version of `ffprobe` installed elsewhere on your system, you can specify the exact path to that program by typing the full path, or by clicking the **Choose...** button and navigating to that program in the file dialog that appears.

The **location of nice** field specifies the location of the `nice` program on your system. `nice` is a program on Unix-like systems that allows programs to adjust their processor priority; VDS uses it to control how pushy the video processing on your system is on a batch-processing run. It tries to determine where you have `ffmpeg` installed when it first runs, but if it is unable to do so, or if you want to use a specific version of `ffmpeg` installed elsewhere on your system, you can specify the exact path to that program by typing the full path, or by clicking the **Choose...** button and navigating to that program in the file dialog that appears.

If you do not want to adjust the niceness value of video-processing tasks during batch processing, or if you do not have the `nice` program installed (for instance, on a Windows system), you should leave this field blank.

The **plugins directory** field allows you to control where your VideoDataStore plugins are stored on your system. By default, this is the `plugins/` directory inside the directory where VDS itself is installed, but you can specify another directory here. 

See [Working with plug-ins](#working-with-plug-ins), below, for more information about using plug-ins and about plug-ins that come with VideoDataStore. See [Appendix: Writing VideoDataStore plug-ins](#appendix-writing-videodatastore-plug-ins), below, for information about writing new plug-ins for use with VDS.

#### The "media specs" tab

This tab displays lists of characteristics that VideoDataStore (VDS) uses to make determinations about how to handle files. For each of these lists, you can click the list's **Add** button to add a new item (file extension, or codec name) to that list. Similarly, you can click an item on the list, followed by the list's **Delete** button, to remove an item from that list.

<img src="img/icons/Information.svg" align="right" width="48">The **Move Up** and **Move Down** buttons next to each list have minimal to no impact on how VDS processes this information, and will be removed in a future version of the program.

<br clear="both">

![The "media specs" tab in the Preferences dialog](img/prefs-media-specs.png)

The **Known video types** list shows the file extensions of files that VDS will consider to be "video files" when making determinations about what kind of file a given file is. Similarly, **Known audio types** shows the file extensions of files that VDS will consider to be "audio files" when making this type of determination.

The **Types to avoid processing** list contains file extensions that VideoDataStore will never attempt to reprocess during batch processing operations. By default, `.iso` appears on this list because `.iso` files are not true video files; they are disc archives containing a complex layout of multiple files. When they are DVD, Blu-Ray or Video CD images, these archives have their own file system layout and consist of multiple video files. These images are intended to be played by a program (or a hardware decoder, such as a set-top DVD decoder) that can interpret this archiving system. VideoDataStore does not understand this format well enough to do anything other than use your chosen media player to open it, and so it appears on this list to make sure that VDS never attempts to do anything with it during batch-processing runs. (`.iso` also appears by default under "Known video types" as a convenience for people who want DVD images to be easy to add to their video libraries.) If you use other complex container formats that you want to treat as audio or video files but that cannot be transparently processed by `ffmpeg` and analyzed by `ffprobe`, adding them to this list will help VDS to treat them similarly.

The **Deprecated container types** list contains a list of file extensions that VDS will attempt to move data out of (and into your preferred container format) when you choose **Processing** > **Re-containerize deprecated formats ...** from the main window's menu. See [Processing Video Files](#processing-video-files), below, for more information.

The **Deprecated audio codecs** list currently does nothing. A future version of VDS will actively attempt to re-encode audio that it finds in these formats when it is engaged in batch processing.

#### The "compression" tab

This tab allows you to control the specific technical details of how VideoDataStore (VDS) attempts to encode video during a batch-processing run. You should avoid adjusting these parameters unless you know what you are doing: they directly affect the quality and size of the files that VDS creates during processing.

For more information about how VDS processes video files, see [Processing Video Files](#processing-video-files), below.

![The "compression" tab of the Preferences dialog](img/prefs-compression.png)

The **Max. size after recompression** contains a number that affects how VideoDataStore decides whether a given attempt to re-encode a file was successful. Normally, when processing media files, VDS attempts to produce a smaller file than the original. This ratio (expressed as a decimal) sets the maximum size, relative to the original file, that allows the file to be seen as "successfully" recompressed to save space. For instance, if this field is set to 0.95, VideoDataStore will consider a file that is larger than 95% as large as the original to be "too big" to have successfully recompressed. (It will therefore keep the original file instead, on the theory that the reduction in video quality that necessarily goes along with re-encoding video is only worthwhile if it saves space.)

There are multiple ways to get VDS to ignore whether file size increases during processing, if that is what you want to do. You can, for instance, adjust this preference globally using the last few options on this pane ("Ignore video size increase when filtering video", "Ignore audio size increase when filtering audio", and "Allow overall size increase when filtering"). You can also change this setting on a file-by-file basis before processing using the **Advanced processing** button in the **File info** window; see [Processing Video Files](#processing-video-files) for more information.

The **High bitrate threshold** field contains a ratio that controls whether a file is considered to be "high bitrate" when using the **Processing** > **Schedule high-video-bitrate downsizing ...** processing option. If this field is (for instance) 1.25, then the process that schedules "high-bitrate videos" to be recompressed will choose videos that are at least 25% larger than VDS thinks they "should be" (based on their frame size and the value of the "Kush constant", further down in this tab) for recompression.

The **Kush constant** field contains a multiplier used to estimate how much motion (change between frames) VDS should account for when using the so-called Kush formula to determine whether or not a video is "high bitrate." If your library consists of action movies with spaceships flying everywhere or explosions, you should enter a higher number; if your library consists of movies where people are mostly sitting around talking, you should enter a smaller number. A good middle-of-the-road value to start experimenting with is probably 15 or so.

The Kush constant field is also used to determine the bitrate used when VDS is re-encoding videos using a two-pass approach to video encoding. A higher number will result in larger, better quality files. See [Processing Video Files](#processing-video-files), below, for more information. 

The **Factor for video size** field contains an integer that must be a factor of video dimensions. The height and width of every video that VDS processes will be forced to be a multiple of this height and width. For instance, if you enter `2` here, the height and width of every processed video will be forced to be an even number. (Many video codecs require that videos must have an even-numbered height and width.) If you have a special purpose or are experimenting with trying to use unusual codecs from within VDS, you may want to adjust this to some other number.

**Maximum video width** and **Maximum video height** are the default width and height above which a video will be considered "large" when going through the process invoked from **Processing** > **Schedule large-video downsizing**.  (VDS does not enforce these "maximums" under any other circumstances.)

**FFmpeg speed preset** chooses which of `ffmpeg`'s presents to use for trading off processing speed against final file size. (Quality is also affected.) Valid options for a current version of `ffmpeg` at the time of this writing are `ultrafast`, `superfast`, `veryfast`, `faster`, `fast`, `medium`, `slow`, `slower`, `veryslow`, and `placebo`. The earlier items in that list are much faster but produce much larger files; the later options are slower but produce smaller files. The extremes at either end are rarely sensible. Good choices for most people most of the time are probably in the range of `medium` to `veryslow`, assuming that you are processing a collection of files you intend to keep around indefinitely. The options from `veryslow` to `placebo` give very, very small gains for much longer processing. <code>ffmpeg</code>'s own documentation suggests you use the slowest present you have the patience for.

If **Try single-pass encoding first** is selected, VDS will first try a faster single-pass encode (at the CRF value specified in the *Constant rate factor* field) when it is processing videos. This is often successful at producing video file of acceptable size and quality in one processing pass, but the exact output file size is not predictable, and if that file turns out to be too large, VDS will have to use the longer two-pass method for the file, and the time spent on the attempt to perform a single-pass encode will be wasted.

Sometimes VDS *cannot* process a video in just one pass. (This is the case, for instance, if you have specified parameters that only apply to the first or second part of a two-pass encoding in the **Advanced processing** dialog, or if VDS has applied such parameters to a file in order to correct a processing problem for a broken file during an earlier processing run.) If VDS *cannot* use single-pass encoding for a given file scheduled for processing, it uses two-pass encoding without trying single-pass encoding first.

The **Constant rate factor** field specifies a quality value that `ffmpeg` will use when it tries to perform a single-pass video encoding. For this parameter, *lower numbers indicate higher quality* (but a larger file). The *legal* values for the field are 0 to 51 (assuming you are using the `libx264` video codec), but most users on most equipment will not see a visible quality benefit for using numbers much below 18. A sensible range for most users is probably around 18 to 28. You will have to experiment to see what works for you on your equipment.

The **File type after video processing** field indicates your preferred file extension for the video files that VDS creates when it is processing video files. Currently, only `.mp4` (MPEG, Layer 4) and `.mkv` (Matroska Video) containers are tested, but you can try to use other container formats, if you are feeling brave, provided that `ffmpeg` understands the extension you've specified and can write to containers of that type.

Note that not all container types can contain all types of video, audio, subtitle, and other streams, and some codec formats cannot be written into some containers. (Notably, `.mp4` containers can only contain certain types of text-based subtitles, not the image-overlay subtitles that are frequently found in video files ripped from DVDs.) If VDS discovers during processing that it cannot satisfy all of the specified and necessary requirements by placing its content into your chosen container format, it may choose to fall back to a different format on a future attempt to process the file (such as rescheduling processing to result in an`.mkv` file instead of an `.mp4` file if the source contains graphic-overlay subtitles).

If **Try to keep existing container format** is selected, VDS will try to match the source file's container format when processing a file, even if the source file's container format is not in your preferred output format. If VDS cannot satisfy all necessary conditions using the source container's format, it may choose to re-schedule processing for the future using your preferred container format or a different container format that it deems suitable.

The **Default video codec**, **Default audio codec**, and **Default subtitle codec** fields specify the technical names of the codecs that should be used to encode (respectively) video, audio, and subtitles when VDS is re-encoding those streams inside a file. (When no changes are being made to a stream, VDS always tries to simply copy the stream instead of re-encoding it, if doing so is possible.) Currently, the only codecs that have been tested at all extensively with VDS are `libx264` (for video), `aac` (for audio), and `mov_text` (for subtitles). Anything else is highly experimental! (But if you feel like experimenting, you can use the options in the **Processing** > **FFmpeg codec info** menu to see which codecs your installed version of `ffmpeg` supports.)

When processing files that contain only audio, not video, VDS stores them in the container type specified in the **File type for audio files** field, and uses the encoding codec specified in the **Audio codec for audio-only files** field. Currently, only `.mp3` files are tested extensively, and only when being encoded by the `libmp3lame` codec. 

Selecting the **Ignore video size increase when filtering video** option will allow the size of a file's video stream to increase without causing the file to be rejected as too big when the file's video stream is being changed ("filtered") during processing. This is a sensible thing to do if you want to force files that are *actually being changed* to successfully be processed, even if that processing makes them take up more space on disk.

Selecting the **Ignore audio size increase when filtering audio** option will allow the size of a file's audio stream to increase without causing the file to be rejected as too big when the file's audio stream is being changed ("filtered") during processing. This is a sensible thing to do if you want to force files that are *actually being changed* to successfully be processed, even if that processing makes them take up more space on disk.

Selecting the **Allow overall size increase when filtering** does the same thing as the previous two options, but less specifically: it allows the overall file size to increase if any re-processing ("filtering") is occurring, without bothering to assess which of the file's streams is increasing in size.

#### The "batch processing" tab

This tab contains options specifying the technical details of how VideoDataStore (VDS) conducts its batch processing runs.

![The "batch processing" tab of the Preferences window](img/prefs-batch-processing.png)

The **Number of FFmpeg threads** field specifies the number of concurrent program threads that `ffmpeg` should use when processing media files. Up to a point, more is better: having more program threads working on a video file means (approximately) that the file is being processed by more processor cores at the same time. But you should probably keep this number below the number of processor cores your system has: increasing it too much will not give other programs the access to your processors that they need, and increasing it too much may even slow down the video-processing task itself as threads begin to compete with each other for processor access. Choosing `2`, verifying that it works without bogging down your system, and then gradually increasing it until your system begins to slow down, then reducing the count slightly is probably the best way to find an optimal value for most users.

The **Niceness parameter** indicates how much processor time you want `ffmpeg` to yield: a higher number indicates that you want the batch process to be "nicer," yielding more time to other programs (but taking longer itself). Legal values range from `20` (very nice to other programs, but very slow) to `-19` (aggressively seizes processor time from other programs so it can process videos more quickly).

This configuration option does nothing on Windows operating systems, because Windows does not support using `nice` to adjust processor priority. Even on Unix-like systems (such as macOS and Linux), adjusting this parameter may not do anything helpful; this depends on exactly how the `nice` program is implemented on your system. If this option is not effective on your system, you may want to explore other options for limiting a program's access to a your processors, such as the Windows task manager's priority-adjustment options, or the `cpulimit` program under Linux.

The **Max. consecutive batch errors** field allows you to specify the largest number of consecutive batch errors the the batch process can encounter before terminating. Specifying this can help the batch process terminate early if something goes catastrophically wrong during batch processing (for instance, if the drive containing the media files you are processing is accidentally unplugged, or if you have thoughtlessly mass-applied a senseless option to many files). If you specify a number here, VDS will stop processing after that many consecutive errors have occurred during batch processing (regardless of what causes the error). If you do not specify a number, VDS will continue attempting to process the files no matter how many errors it encounters.

#### The "UI" tab

This tab allows you to control some aspects of the user interface that VideoDataStore (VDS) presents to you.

![The "UI" tab of the Preferences dialog](img/prefs-ui.png)

The **Right-click mode** field allows you to control what VDS considers to be "a right-click" on an element of the user interface. Usually, you should leave this set to `0`, which means that VDS should automatically detect what works for the system it is running on. Setting this to `1` forces VDS to respond to clicks on the right mouse button, as is normal under Windows and most Unix-like systems. Setting this to `2` forces VDS to respond to mouse clicks when the option key is held down as if they were right-clicks.

Setting this field to anything other than zero should only be necessary in unusual circumstances, such as on macOS systems that have been hacked to use use window managers other than Apple's default.

The **Statusbar message delay** field specifies how long, in seconds, a message should remain in the status bar of the main window before the status bar returns to displaying its default information about the files that are selected.

The **Quick filter delay** field specifies how long, in milliseconds, the main window will wait after you stop typing in the Quick Filter bar before it uses what you typed to filter the main file list.

The **Tooltip width** specifies how wide, in characters, pop-up tooltips can be. VDS attempts to wrap tooltips so that they are no wider than this.

#### The "windows" tab

This tab shows options that control how windows are handled on your display.

![The "windows" tab of the Preferences window.](img/prefs-windows.png)

The **Window geometry** field specifies a way to control where the main window is displayed on screen. It uses a standard Unix window manager format, which is `W`x`H`+`X`+`Y`, where `W` is the width of the window, `H` is its height, `X` is the distance from the left edge of the screen to the left edge of the window, and `Y` is the distance from the top of the screen to the top of the window.

Usually it is much simpler to simply use your mouse to move the window where you want it to be, but you can set its position this way if that turns out to be convenient for you.

The **Default visualization width** and **Default visualization height** specify the default width and height for visualizations produced by plug-ins in the **Utilities** > **Plug-ins** > **Visualizations** menu.

The **Max. windows to open without warning** sets the maximum windows you can open at once without VDS asking whether you are sure that you really want to open that many windows all at once.

#### The "advanced" tab

This tab contains several VideoDataStore (VDS) options that will not be of interest to most users.

![The "advanced" tab of the Preferences Window](img/prefs-advanced.png)

Select the **Enable debugging menu** option to enable a "debugging" menu that is probably only helpful to the developer of VideoDataStore.

Select **Use tearoff menus** if you want to be able to convert your menus into little floating windows that you can arrange around your screen. (Almost nobody wants this. Almost nobody wanted this in the 1990s, when it was a default option under certain systems' window managers. Nevertheless, if you are one of the people who do want this, you can enable it here.)

<img src="img/icons/Caution.svg" align="right" width="48">The remaining options on this tab have to do with controlling how VideoDataStore writes data to disk. If you want to, and if you are willing to accept the risks associated with doing so, VDS allows you to store its databases in a format based on Python's `pickle` technique. This is substantially faster for saving and loading, especially for large databases; the problem with this format is that it introduces vulnerabilities into the on-disk data representation that someone creating a database could conceivably use to attack your computer! For this reason, you should only enable these options if you only open databases that you create yourself, or that are supplied to you by someone you trust completely. Opening a database in this format supplied by someone else can give them as much access to the system that VDS is running on as the VDS program itself has when you run it. So if you exchange database files with other people, leaving these options deselected is the safest move.

Selecting **Use unsafe save format** will cause VDS to create its database files in this unsafe "pickle" format instead of in the slower, safer format that VDS uses by default. You will not be able to open databases that you have saved in this format unless you also select "Allow loading from unsafe format," below.

Selecting **Allow loading from unsafe format** will allow VDS to load databases that were created using the unsafe `pickle` format, which potentially provides attackers with access to your computer. You should only enable this if you are completely sure that the databases you will open while it is selected were created by you or by someone you trust completely.

The **Pickle version for unsafe saves** field controls the numeric version of the `pickle` format that VDS will use when saving in the unsafe `pickle` format. This number must be legal according to the version of Python that is being used to run VideoDataStore. As of Python 3.14, the legal range is -1 to 5, but if you *must* exchange database files with another person running VDS, you will want to agree on a positive integer that is legal under the Python versions both of you are using to run VDS (probably the largest such integer). If you are not exchanging database files, then you will probably want to leave this set to `-1`, which means "the most recent version possible." (If you need to exchange database files and want to keep your own original file in the quick-but-unsafe `pickle` format, consider instead exporting the database from the system where it is generated and importing it into the machine that needs to receive the copy. See [Importing and exporting metadata from the database](#importing-and-exporing-metadata-from-the-database), above.)

## Processing Video Files

VideoDataStore (VDS) gives you the ability to make certain types of changes to the video files in your collection. All of the changes VDS allows you to make easily are the aimed at making it easy to maintain a collection of video files; VDS does not aim to be a full-featured movie editor or generator. All media processing that VDS does depends on `ffmpeg`; you should ensure you have a recent version installed. 

VDS's basic approach to video processing is to defer all processing until you tell it to process all of the files that you have queued up for processing. This means that when you ask VDS to make a change to a media file, the video will not be processed immediately; you are actually adding that file to a list of files to be processed the next time that you tell VDS to process the videos you have queued up for processing. You can do so by choosing the **Processing** > **Process scheduled files** menu item. 

In summary, the basic process for making changes to videos in video collections that you manage with VDS is that you schedule a set of changes, then allow VDS to make those changes, either periodically as you progress through the files you want to manage, or else all at once when you have made scheduled all of the changes you want to make.

<img src="img/icons/clock.svg" align="right" width="48">Since video processing is a time-consuming task and it is currently not possible to use VideoDataStore for other tasks while it is occurring, it is best to leave a processing task running when you won't otherwise be using VDS. Depending on your system, you may find that VDS's batch-processing run also slows down other tasks on your computer; see [the description of altering batch priority](#the-batch-processing-tab), above, for information about adjusting VDS's process priorities. You may also wish to defer processing runs until you know you will not be using the system that you use to run VDS for other tasks. (Batch processing is admittedly clunky in the current version of VDS, and changing the underlying architecture to make it more convenient is a priority for future versions. Power users may wish to entirely avoid batch processing through VDS's graphical interface and instead conduct this activity from the command line; see [Appendix: Batch Processing from the Command Line](#appendix-batch-processing-from-the-command-line), below, for information about how to do this.)

When you begin a batch-processing run, VDS will attempt to process all files for which processing is currently scheduled. It brings up a window to report on its progress. If it encounters any errors that prevent it from processing a specific file, it prints a message to the status window indicating what went wrong and what it attempted to do about the problem. (Often, VDS can work around a problem on the next batch-processing run by observing what `ffmpeg` said about the problem and adjusting its parameters to compensate. For instance, if you attempt to scale a file to 537 by 537 pixels, but the video codec you are using requires that video measurements be even numbers, it will adjust your scale to 538 by 538 pixels. When it makes such an adjustment, VDS will not try to process the same file again until the next batch-processing run.)

VDS stores two kinds of information about files waiting to be processed: **direct parameters** that VDS will pass to `ffmpeg` when it processes the file, and **constraints** that control how VDS interacts with `ffmpeg` and deals with the file it produces. VDS provides a variety of interfaces that help you avoid having to manually edit the command line used for a particular processing invocation yourself, but you can specify both direct parameters and constraints manually if you want to do so. (Doing so is only recommended for advanced users.) See [Manually specifying parameters and constraints](#manually-specifying-parameters-and-constraints), below, for more information about this.

There are three primary ways to specify tasks that you want VDS to accomplish during a batch processing run: the **Processing** menu in the program's main window (which is mostly useful for scanning the entire database for files that need certain types of processing); the **Schedule processing** submenu of the context (right-click) menu accessible from the file list in the program's main window; and during the incremental tagging process.

### The Processing Menu

The items in the **Processing** menu in the main program window main provide functionality for scanning the whole database for files that need specific types of processing. If you are looking for ways to alter specific files, see [The "Schedule processing" submenu](#the-schedule-processing-submenu), below. If you are looking for ways to schedule processing for the file you are currently examining during the incremental tagging process, see [Incremental tagging](#incremental-tagging), below.

![VideoDataStore's Processing menu.](img/processing-menu.png)

Selecting **Processing** > **Process scheduled files** begins a batch-processing run immediately, without asking for confirmation, and attempts to process all files. If it fails to process a file, it prints a notification saying so in the status window, and attempts to correct the processing parameters used so that the file will be successfully processed on the next run.

Selecting **Processing** > **Show processing queue...** brings up a window showing all of the files that are currently scheduled to be processed:

![The Processing Queue window.](img/processing-queue.png)

This window shows a list of all of the files waiting to be processed. You can select one or more files and click on **Edit** to view and edit the direct parameters and the constraints that will be used when processing that file; see [Manually specifying parameters and constraints](#manually-specifying-parameters-and-constraints), below, for more information. You can use the **View** button to open the media you have selected in your chosen media player. Clicking the **Delete** button will delete all processing-related plans for the selected files(s)—it does *not* delete the files themselves!

Clicking the **Clear queue** button will cancel all processing plans for all files in the database. Clicking **Process files** will confirm that you really want to begin processing the files in the queue, then begins processing them after you confirm.

Selecting **Processing** > **Re-containerize deprecated formats ...** scans through the database for files in what you have designated "deprecated formats." (See [The "media specs" tab](#the-media-specs-tab), above, for information on how to configure which formats meet this definition.) When it finds files in the database of these types, it schedules them to be copied into your preferred media container type on the next processing run. (See [The "compression" tab](#the-compression-tab), above, for information about how to specify your preferred container format.) When these files are processed, VDS will first try to copy the data they contain into the new container without re-encoding them, only re-encoding if this proves impossible. (For instance, if you have old `.3gp` mobile-phone videos in your library that use the H.263 codec to store video information, you will not be able to copy that data directly into an `.mp4` file, because `.mp4` files cannot hold H.263 video data. VDS will have to re-encode the video data to move it to the new container.)

Selecting **Processing** > **Schedule large-video downsizing ...** will scan your database for files that have video frame sizes larger than a size you specify. You will be prompted for how large the largest allowable video frame size should be:

![Specifying the largest allowable video frame size.](img/large-video-downsize.png)

Enter the **maximum width** and **maximum height**, in pixels, into the appropriate fields. Select **even if size goes up** if you want the video size to be reduced *even if this produces a larger file*. Select **even if already recompressed** if you want to reduce the frame size even of files that VDS has previously reprocessed. (You may want to avoid reprocessing files that have previously had their video recompressed by VDS because each time a video is recompressed, some quality loss occurs.)

When you choose **OK** in the dialog box, VDS will scan through the database for video files that have frames with a height and/or width greater than what you have specified, and schedules them to be resized proportionately to fit within the size you specified next time VDS engages in a batch-processing run.

Selecting **Processing** > **Schedule high-video-bitrate downsizing ...** will scan the database for files whose overall bitrate is higher than VDS thinks it "should be," based on the video frame size and the "Kush constant" and "high-bitrate threshold" specified in [the "compression" tab of the Preferences dialog](#the-compression-tab). If the bitrate for a video is higher than the calculation thinks it should be, the video will be scheduled to be recompressed. If you want the video to be recompressed *even if this produces a larger file*, click **even if size goes up** in the confirmation dialog. (This virtually never makes sense, since the primary reason you might want to recompress high-bitrate files is to *reduce* their file size, but VDS gives you the option if you want to do so.)

Selecting **Processing** > **Schedule downsampling for high audio sample rate files...** will scan through your database for files that have an audio sample rate  above what you specify and reduce it below a threshold you specify:

![The audio downsampling parameters dialog.](img/audio-downsample-dialog.png)

Enter the maximum allowable audio bitrate in the **if bitrate is above** field. Files in the database that have an audio bitrate higher than this will have their audio resampled so that its bitrate is at or below what you have entered in the **downsample to no more than** field. (Audio codecs usually do not support arbitrary bitrates; there are a limited number of options. So if you are encoding using the `aac` audio codec, and you enter 50000, which is not a bitrate that codec supports, in the "downsample to no more than" field, VDS will instead encode to 48000 Hz, which *is* a bitrate supported by the `aac` codec.)

Selecting **Processing** > **Schedule extra stream elimination...** will cause VDS to scan through the database for media files that have more than one audio stream and one video stream, or more than two streams total in the file. When it finds such a video, it asks you to confirm which streams you want to keep, and schedules removal of the other streams.

The **Processing** > **FFmpeg codec info...** submenu contains options that you can use to see the codecs that your installed version of `ffmpeg` understands, and what names `ffmpeg` knows them by. This information may help you to find names of codecs to specify in [the "compression" tab of the Preferences dialog](#the-compression-tab) if you want to experiment with audio codecs other than the ones VDS was designed to work with.

### The "Schedule processing" submenu

Right-clicking in the main file list brings up a context menu that allows you to perform actions on the file(s) that are currently selected. The "Schedule processing" submenu in that context menu allows you to schedule a variety of types of processing for the next batch-processing run.

![The "Schdule processing" sub-menu of the main file list's context menu.](img/schedule-processing-submenu.png)

Selecting **Schedule audio removal ...** schedules the total removal of all audio streams from the file(s) selected.

Selecting **Schedule audio downsampling ...** schedules a change in audio sample rate for the file(s) selected. If more than one file is selected, you will be prompted for a new sample rate for each file individually.

Selecting **Schedule video resize ...** allows you to specify a new height and width for the video(s) selected; it then schedules a resizing operation for your next batch-processing run. You may specify any height and width that the encoding codec you are using supports (many codecs require that these be even numbers; some codecs may have more specific constraints). VDS makes no attempt to maintain the video's current aspect ratio or to satisfy other constraints, so check your math carefully to be certain that the numbers you enter will result in a video that is appropriate for what you want it to look like. If more than one file is selected, you will be prompted for a new frame size for each file individually.

The **Rotate and flip** submenu allows you to schedule rotation (in 90° increments) and/or flipping (horizontal and/or vertical) of the video(s) you have selected.

Selecting **Change aspect ratio ...** will allow you to schedule a change in the *aspect ratio* (the ratio of the video frame's width to its height):

![The "Change aspect ratio" dialog box.](img/change-aspect-ratio.png)

Choose a **new aspect ratio** from the menu. If you select the **re-encode video** option, the video will be re-processed, stretching or squeezing it into the new aspect ratio. If you do not select *re-encode video*, the existing video stream will remain untouched, and an "aspect ratio" header is written into the file, telling video players to stretch or squeeze the video during playback. This is much faster and does not involve the loss of quality that necessarily results from re-encoding video, but not all video players honor the header, and those that do will have to work harder to play the video back.

If multiple files are selected in the file list, you will be asked for a new aspect ratio for each of them.

The **Adjust volume** submenu gives you options for changing the volume of the audio stream in a media file.

Choosing **Adjust volume** > **Adjust volume ...** allows you to apply a simple volume change evenly across the entire audio stream:

![The "adjust audio volume" dialog.](img/adjust-audio-volume-dialog.png)

You can specify a positive (louder) or negative (quieter) change to the file's volume, specified either in terms of decibels or as a percentage of the current volume. Increasing the value too much will lead to *clipping*, in which the volume is pushed passed the maximum possible level that the audio stream can encode, flattening the tops of the audio waveform and causing harsh distortion.

You can help to avoid clipping by clicking the **Analyze** button, which analyzes the audio in the file (a relatively slow process) and then fills in the "Maximum volume" and "Average volume" informational fields with their decibel measurements relative to the maximum possible decibel level. It also fills in the **Adjust volume by** field in the dialog box with the absolute maximum possible volume that will technically avoid clipping the audio in the media file. (You may want to reduce the adjustment amount slightly to avoid bumping right up against the maximum possible value.)

The simple volume adjustment that "Adjust volume..." performs is not the same as adjusting the *overall perceived loudness* of a media file. If this is what you want to do, the more complex process described as *normalizing volume* is usually a better choice; "Adjust volume..." is primarily useful for making quick, simple adjustments. It is not recommended to apply "Adjust volume" and "Normalize volume" to the same file at the same time during the same processing run; doing so may result in unexpected results. VDS will try to warn you if it detects that you are attempting to do this.

Choosing **Adjust volume** > **Normalize volume...** allows you to perform the *volume normalization* process, a more complex volume change than simply increasing or decreasing the volume. Volume normalization is a process that can be used to keep the *perceived volumes* of separate media "at the same level"; this is the kind of volume adjustment that is performed on different tracks in the same album, or different clips on a television show, to keep the individual components appropriately loud relative to each other. It attempts to preserve not only "perceived volume" but also the *peak volume* and the *range* of quiet-to-loud volumes in a particular piece of media.

You will see see a dialog box with the top three fields filled in: 

![The "Loudness normalization" dialog box.](img/loudness-normalization-dialog.png)

The default values in the top three fields are based on the European Union standard EBU R128, which is a recommendation for how television content should have its audio normalized. (You may or may not find that this works for you; you are welcome to adjust these parameters to match your needs.) **Loudness target** specifies the (K-weighted and gated) perceived average loudness. **Target peak** is the desired true maximum volume, in decibels, relative to the maximum possible decibel level that can be encoded, that will occur at any point in the output stream. The **Loudness range** is the difference, in decibels, between the loudest and quietest sections of the audio volume (excluding the top 5% and bottom 10% of volume levels) that should be in the resulting file.

The remaining fields in the dialog box (**Measured loudness**, **Measured peak**, **Measured range**, and **Measured threshold**) are technical measurements of the current shape of audio volume distribution. They are optional, but supplying them makes the audio normalization process more accurate. The simplest way to fill them in accurately is to click the **Deep analysis** button; this is a slow process and VDS will be unable to do anything else while it is running. If you already have accurate measurements from some other source, you can fill them in here manually instead of using the "Deep analysis" button. Supplying inaccurate measurements in these fields will produce strange, or at least inaccurate, results.

It is not recommended to apply "Adjust volume" and "Normalize volume" to the same file at the same time during the same processing run; doing so may result in unexpected results. VDS will try to warn you if it detects that you are attempting to do this.

Selecting **Cut beginning of video...** or **Cut end of video...** will allow you to specify a number of seconds that should be cut from the beginning or end of the media file. You will be asked to enter the number of seconds you want trimmed; fractional values are allowed. If multiple files are selected in the mail file window, you will be asked to specify the number of seconds to cut from the beginning or end of each file that is selected.

Selecting **Trim video frame size...** will display a dialog box allowing you to crop the frame size of an entire video:

![The "Set trim size" dialog box.](img/set-trim-size-dialog.png)

A random frame from the video will be displayed in the center of the dialog box to show you partial results for applying your chosen crop to the video; you may click **New thumbnail** to choose a new random frame to display. (Clicking this button repeatedly can also be helpful if you want to check that your chosen crop rectangle works well with other parts of the video besides the one random frame VDS selected.) You can click and drag to draw a crop rectangle over it; the **color** field at the bottom of the dialog box understands around 700 different color names and HTML-style hexadecimal color strings of the form #RRGGBB (and some related forms).

After drawing a selection rectangle, or instead of drawing a selection rectangle, you can enter pixel coordinates for the crop rectangle directly in the **T**, **L**, **B**, and **R** (top, left, bottom, and right) fields.

<img src="img/icons/Information.svg" align="right" width="48">Currently, the **Zoom in** and **Zoom out** buttons in this dialog box are not functional. Making these buttons work is a priority change for future versions of VDS.

Clicking **OK** in this dialog will schedule the trimming of the entire video to the coordinates you have entered.

Choosing **Set raw ffmpeg parameters ...** allows you to enter and edit the exact parameters that will be passed to `ffmpeg` during the next processing run. This is primarily useful to advanced users; entering nonsensical or incorrect parameters here can cause file processing to fail or produce strange results.

**Add raw ffmpeg parameters ...** allows you to add new parameters to any parameters already scheduled to be passed to `ffmpeg` during the next processing run, but it does not affect existing parameters already scheduled. This is primarily useful to advanced users; entering nonsensical or incorrect parameters here can cause file processing to fail or produce strange results.

**Clear scheduled processing ...** completely cancels all plans for processing for a scheduled file; unless new processing instructions are provided, the file will not be touched during the next batch-processing run.

### Processing during the incremental tagging process

When you are incrementally tagging files in your database, you can schedule operations to be performed on the file you are currently examining. See [Incremental tagging](#incremental-tagging), below, for more information about scheduling processing during the incremental tagging process. 

The "Schedule processing" menu available in the Incremental Tagging window is a duplicate of the "Schedule processing" submenu available from the context menu of the main file list, except that the functions there will only apply to the file currently being incrementally tagged, not to every file selected in the main window's file list. See [that section](#the-schedule-processing-submenu), above, for more information about the commands available in that menu.

### Manually specifying parameters and constraints

Recall that the information VideoDataStore (VDS) stores about processing individual files falls into two categories: **parameters** (arguments that VDS passes to `ffmpeg` about how to perform the requested processing) and **constraints** (specifics about how VDS generates the `ffmpeg` parameters it generates, and specifics about how it judges whether the resulting file is acceptable). **Parameters** can further be categorized as **standard parameters**  and **specialty parameters**.

*Standard parameters* are almost everything that VDS passes to `ffmpeg`, including almost everything required to accomplish most processing tasks that can be accomplished via choosing a menu or clicking a button in VDS. These parameters are accumulated as you schedule processing of various types through normal VDS operations, such as scheduling a processing change during incremental tagging, or choosing to scan the database for files that need certain types of changes made via [the **Processing** menu](#the-processing-menu). VDS handles most requests to schedule producess simply by translating the processing requests you make via interacting with it into standard parameters to be passed to `ffmpeg` and keeping track of those options; when you start a batch-processing run, it simply dumps them into the `ffmpeg` command as a lump, with almost no additional oversight or processing beyond what it has already performed up to that point.

*Specialty parameters* are parameters that have to be handled outside of the normal processing workflow. These are largely generated by VDS itself when it detects that it needs to handle something in a specific way. For instance: if you attempt to copy video data from an `.avi` file that has broken timestamps into a Matroska `.mkv` container, the process will fail, because the Matroska format requires valid timestamp information. VDS will then add the arguments `-fflags +genpts` to the *early parameters*, a type of specialty parameter, for the file, so that the next attempt to process the file will reconstruct the timestamps and succeed at copying the video data. 

There are many places in which you can specify or view standard parameters, which are often called simply "parameters"; aside from having them added automatically by VDS when you request that a file be processed, you can directly examine the `ffmpeg` parameters that have been scheduled to be applied to a file on the next processing run in [the file information window](#the-file-information-window) for a file, as well as by choosing **Schedule processing** > **Set raw ffmpeg parameters ...** from the main file list's context menu or the incremental tagging window's menu bar.

*Specialty parameters* can only be seen and edited in one place from VDS's interface: the "Processing parameters" dialog box, accessible by clicking **Advanced Processing**  in a file's [file information window](#the-file-information-window) or by clicking **Edit** in [the Processing Queue window](#processing-video-files):

![The Advanced parameters dialog for file processing](img/advanced-processing-parameters-dialog.png)

This dialog allows you to edit everything that controls how a file will be processed on the next processing run, including all types of parameters and all of the constraints that VDS recognizes.

Standard parameters are listed in the **parameters** field at the top of the dialog box. As with all specifications of command-line parameters, parameters containing spaces, tabs, other whitespace characters, or other special characters should be surrounded by quotation marks.

Select **allow size to increase** if this file's processing should count as successful even if the size of the file on disk goes up. This preference will apply to this file only, overriding any general preferences expressed in the [Application preferences](#application-preferences) dialog about how file size generally affects processing. 

You can force VDS to try to put this file's processing results into an audio or video container type by choosing "force audio" or "force video" from the **output container type** menu. If you choose "force audio," VDS will try to put the result of your scheduled processing into an audio file (probably `.mp3`, depending on how you have configured your [Application preferences](#application-preferences)). Similarly, if you choose "Force video," VDS will try to put the result of your specified processing into a video container (probably Matroska `.mkv` or MPEG's `.mp4`, depending on how you have configured your application preferences dialog box.) This will override all auto-detection of what kind of container VDS should use and try to shove the resulting file into an audio or a video container. Note that this does not alter any other processing parameters! If you are trying to copy video data into an audio container, the operation will probably fail (and VDS will try to correct the specified constraint to something more sensible so it succeeds on the next run). In most cases, leaving this menu set to "(don't force)" is the most sensible choice.

If you want to be even more specific about what kind of file VDS should get `ffmpeg` to produce, put a file extension in the **force container format** field. (For instance, putting `.mkv` in this field will force VDS to ask `ffmpeg` to make a Matroska file.) This will override any selection you have made in the "output container type" menu above. What you enter must be the extension of a file type that your copy of `ffmpeg` understands and can generate.

The rest of the fields in the dialog box allow you to enter various types of specialty parameters. Entering any parameters in the **first pass parameters** or **second pass parameters** will pass those parameters to `ffmpeg` only during the first or second pass, respectively, of two-pass processing. Entering any parameters in either field will force VDS to use two-pass processing only, skipping the single-pass step that it often tries first. (If you simply want to disable the use of single-pass processing for all files, see [the "compression" tab](#the-compression-tab) in the application preferences dialog.)

Specifying anything in the **early parameters** dialog box passes those parameters to `ffmpeg` early in the command line, even before the input files are specified. Most parameters passed to `ffmpeg` cannot be specified in this way, but a few types of parameters do need to come in this position; this field provides an opportunity to see and edit these specialty parameters.

Specifying a value in the **tuning parameter** in the field provides an argument to the `-tune` parameter passed to `ffmpeg`. This can be helpful under certain specific conditions but is not helpful often and, used incorrectly, can reduce the quality of the output file.

<img src="img/icons/Information.svg" align="right" width="48">It is also legal to specify `-tune [a tuning value]` as a standard parameter; using the "tuning parameter" field instead ensures that your tuning value is legal and understood by your installed version of ffmpeg. You should not both specify `-tune` as a standard parameter and also fill in this field; you may get strange results by doing so. (At some point in the future `-tune` arguments specified as standard parameters will start being handled as specialty parameters instead, but this is not yet the case.)


## The Utility Menu

The Utility menu contains several categories of utility functions.

![The Utility menu.](img/utilities-menu.png)

### Tagging files

**Tags** are short bits of text you can apply to individual files in a database for descriptive purposes or to categorize them. VDS does not impose any particular "vocabulary" on the tags you use; you are welcome to develop and deploy any vocabulary you like. (VDS does give you the opportunity to structure tags by using colon-separated tag prefixes, to be discussed later.) Tags should be short, ideally just a single word, when possible; you will need to put single or double quotes around quotes that contain spaces or other whitespace characters. The specific syntactical rules for how quotes must be applied around tags are those applied by the Python language and are similar to those used by command-line shells. In brief:

* Tags that need to be quoted can be surrounded by single quotes (`'`) or double quotes (`"`).
* You must use the same type of quote to close a quoted tag as you used to open it.
* Every opening quote must be matched by a closing quote.
* If you must use a single or double quote inside a tag, you can choose to surround that tag with quotes of the other type (for instance, if you want to use the single-quote character as an apostrophe inside a tag, you can surround that tag with double quotes) or you can preface the single or double quote mark that you want to use in the tag with a backslash character (`\`).

Tags can be gathered into categories by prefixing the category name with a colon, then immediately following the colon with a value that specifies the value within that category. For instance, you might tag a movie file `genre:romance` or a music file with `bpm:92`. (It is worth repeating that you are not obligated to track or evaluate or record either of these characteristics; VDS allows you to tag files using any informational system that you would like to use.) Gathering tags together into categories is helpful in using certain other functionality in VDS; for instance, tags with the same prefix are gathered together in the list of all tags displayed in the [Tags in database window](#displaying-and-editing-tags-in-the-database), discussed below.

VDS does not, itself, care about the order in which tags appear in the list of tags applied to a file, but it does preserve the order in which tags have been added. (You can alter this order by editing tags in various ways, such as in a file's file information window.) However, it is not possible to apply the same tag to a file more than once; VDS only preserves the first instance of a tag when it applies the list of tags to a file.

When VDS displays all of the tags for a file at once, it does so in what this manual calls "quoted string format," which is a format designed to be easy to paste into various tag-related places in VDS dialog boxes. In "quoted string format," all of the tags are listed on a textual line, one after the other, with quotation marks around tags that require quotation marks because they contain whitespace or special characters. This display format can be seen in the **Tags** field of [the file information window](#the-file-information-window), for instance, and all tags for a file can be copied in this format by choosing **Edit** > **Copy** > **Tags as quoted string** from the program's main window.

Tags can be applied to a single file from that file's file information window, or can be applied to multiple files by selecting those files and choosing **Tag video(s) ...** from the context menu that appears when you right-click those selected files.

If you want to gradually work through a database and apply tags to files one at a time, you can use the incremental tagging process, described next.

#### Incremental tagging

**Incremental tagging** is a process that allows you to gradually apply tags to files in a database by going through those files one by one, bringing them up in your selected media player, and showing you a window into which you can enter tags. (You can also schedule processing for the file you are currently tagging from the incremental tagging window.) You need not tag all files in the database in one sitting; you can stop after finishing tagging any single file and resume at some point in the future. (This is why the process is called *incremental* tagging.) VDS tracks which files in a database have already been incrementally tagged and which files you have skipped tagging. (VDS tracks whether a file has been incrementally tagged separately from tracking whether it has tags. If you add tags in some way other than via the incremental tagging process, the file can still appear during the incremental tagging process.) When you have progressed through all the files in a database, it resets the "skipped" status of any files you have skipped and presents them again; or, if you have not skipped any files, ends the process.

If you later add files to the database, you can incrementally tag the newly added files without having to touch the files you have already tagged. You can also begin a smaller version of the incremental tagging process, including just newly imported files, when you import files into a database from a holding directory: check **Incrementally tag files after moving** in the import options dialog when importing files.

To begin an incremental tagging session, choose **Utilities** > **Tagging utilities** > **Incremental tagging ...** from the menu bar in the main window. VDS will present you with a dialog box asking you the order to use to present files to you:

![The incremental tagging options dialog.](img/incremental-tagging-params.png)

Choose an option from the **Video order** menu to select in what order VDS will present the files to you during this tagging session. **By file date** will present the file with the oldest "modified" date on disk first, then files with increasingly newer dates. **Alphabetic** will present all files in alphabetic order by their file names. **Random** will present the files in random order. **Folder by folder** will go through all the folders containing files in your database alphabetically, presenting files within those folders alphabetically. **By video play time** will present the shortest files first, then increasingly longer files. **By video frame size** presents the videos with the smallest frame size first, then increasingly larger frame sizes. 

Select the **Reverse order** checkbox to go backwards through the order you have selected: to choose the latest file date first, for instance, or the alphabetically last files before the alphabetically earlier files.

Click **OK** in the incremental tagging options dialog and VDS will present the incremental tagging window. If you have selected **Auto-play media during tagging** in the "file handling" tab of the application's preferences window, VDS will also play the first file you are tagging in your chosen media player.

![The incremental tagging window with VLC video player playing the video currently being tagged.](img/incremental-tagging.png)

The top line in the incremental tagging window indicates how many files in the current database have been incrementally tagged, how many remain to be tagged, and how many have been temporarily skipped. The next line indicates which file is currently being tagged.

The **Tags** field presents you with the tags applied to the file in the database (or a blank space to type them, if you have not yet applied any tags to the current file). Use the "quoted string" format described above for the tags: separate tags with spaces, putting single or double quotation marks around tags that need to contain spaces or other special characters. When VDS first brings up a file for incremental tagging, it fills in the **Tags** field with any existing tags that have been applied to the file. When you finish with the incremental tagging process for the current file, the text in the "Tags" field will be validated and split into individual tags, then those tags will overwrite any existing tags the database holds for that file. 

Click **Next file** when you have applied all the tags you want to apply to the file currently being displayed. It validates the text of the "Tags" field, splits it into individual tags, stores those tags in the database as the tags for the currently displayed file, marks the currently displayed file as incrementally tagged, and brings the next file up for incremental tagging. VDS will also play that next file in your chosen media player, if you have configured it to do so in [the Application preferences dialog](#application-preferences).

If you have not made any changes at all to the tags in the "Tags" field, clicking the "Next" button will not mark the file as incrementally tagged. Instead, VDS simply treats the "Next" button the same as the "Skip this file" button, described below, in this case. You must add or modify tags in the "Tags" field during the incremental tagging process to mark the file as incrementally tagged.

If VDS is unable to split the text of the "Tags" field into individual tags—for instance, because you used an opening quote mark that wasn't matched by a closing quote mark—it will complain about the problem and refuse to move forward to tagging the next file. You will have to correct the problem (in this example, the unmatched quotation mark) before you can move on with the incremental tagging process.

Click **Skip this file** if you want to avoid tagging this file for now. When you click this button, VDS ignores any tags you have entered in the "Tags" field and makes no changes to the tags stored in the database for the currently displayed file. (It also notes in the database that you have skipped this file, so you will not see it appear for incremental tagging again until every file in the database has either been tagged or skipped, at which point VDS "forgets" which files have been skipped and begins cycling through them again.) VDS will then bring up the next file that needs to be incrementally tagged, displaying it in your chosen media player if you have configured it to do so. (If you have modified the tags in the "Tags" field of the dialog box before clicking "Skip this file," VDS asks you to confirm that you want to abandon the changes you have made before doing so.)

Click the **Done tagging** button when you have finished with the incremental tagging process for now. Assuming you have modified the tags for the currently displayed file, VDS will validate the text you have entered, split that text into individual tags, store those tags in the database as the file's tags, mark the file you have been viewing as incrementally tagged, and remove the incremental tagging data-entry window from your screen. If you have not made any changes to the currently displayed file's tags before clicking the button, it does not mark the file as incrementally tagged or otherwise modify the file's tags; it simply abandons the tagging process and removes the incremental tagging dialog box from the screen.

The incremental tagging window also contains a menu bar giving you options for dealing with the file you are currently processing. One of these is an abbreviated **File** menu.

Choose **File** > **Rename file...** to give the current file a new name (and possibly a new location). Note that it is unwise to give the file a new location higher in the file system tree than the database itself is: the database should always be at the same level as, or above, all of the files about which it stores information.

Choose **File** > **Delete file** to remove the file currently being tagged from the database. (VDS will honor the preferences you have configured in the [preferences dialog](#application-preferences) about whether it should ask for confirmation before doing so and whether it should also delete the file from disk.) Once the file is deleted, VDS will then populate the incremental tagging dialog with information about the next file that needs tagging, and the incremental tagging process will continue.

The **Schedule processing** menu in the incremental tagging window presents the same options as [the "Schedule processing" submenu](#the-schedule-processing-submenu) of the main window's context menu. Selecting an option from this menu will schedule processing only for the file whose information is currently displayed in the incremental tagging dialog box, even if other files are currently selected in the program's main window.


#### Displaying and editing tags in the database

Choose **Utilities** > **Tagging utilities** > **Tags in database ...** to display the tags in a database. VideoDataStore (VDS) will analyze the database and display an informational window:

![The "Tags in database" window.](img/display-tags-in-database.png)

Tags in the database are displayed alphabetically, with a count of the number of files tagged with each tag. Tags that use prefixes are gathered together into collapsed rows; click on the expander arrow to see the tags that use that prefix.

Select one or more tags in the tag list and click the **Rename tag...** button to rename all uses of those tags, everywhere in the database. (This can be a slow operation in large databases using many tags!)

Select one or more tags in the tag list and click the **Delete tag...** button to remove that tag from all files in the database.

Changes you make to tags in other windows (such as by using items from the context menu of the main window's file list, or by finalizing tags for a file in the incremental tagging window) should cause the list of tags in the "Tags in database" window to update on their own. However, if you need to update it manually, the **Refresh** button will do so.

A context menu for the list of tags in this menu is available by right-clicking on the tags list. In addition to duplicating the "Rename tag," "Delete tag," "and "Refresh" buttons, it contains a **Select files with this tag in the main window** item. Choosing this menu item will select, in the main window's file list, all items that are tagged with the tag(s) you have selected in the Tags window. (If other items were already selected before you chose this, they will still be selected afterwards; this menu item adds to, rather than replacing, the current selection. You can choose **Edit** > **Select** > **Select none** from the main window's menu bar first if you want to de-select all files in the main window before you start selecting files based on tags.)

#### Controlling marking as incrementally tagged

There are a few items under **Utilities** > **Tagging utilities** > **Mark files ...** that can mark or unmark files in the database as incrementally tagged or not incrementally tagged. All of these menus operate on all files in the database to which they apply; none of them can be applied to specific files by selecting them.

Select **Utilities** > **Tagging utilities** > **Mark files ...** > **... all files as incrementally tagged** to mark every single file currently in the database as having been incrementally tagged, even if it has no tags.

Select **Utilities** > **Tagging utilities** > **Mark files ...** > **... all files as not incrementally tagged**, to mark every file in the database as not having been incrementally tagged, regardless of whether or not it has any tags applied to it.

Select **Utilities** > **Tagging utilities** > **Mark files ...** > **... all files with any tags as incrementally tagged** to mark every file that has had at least one tag applied to it by any means as being incrementally tagged.

Select **Utilities** > **Tagging utilities** > **Mark files ...** > **... all files without any tags as not incrementally tagged** to make all files that have no tags as not being incrementally tagged.


### Selective file copying

If you need to produce a copy of or a reference to files tracked by your database that have specific tags in a different location, you can use the items in the **Utilities** > **Selective copying** submenu. These menu items way to copy files that have (and/or do not have) specific tags applied to them.

Choosing **Utilities** > **Selective copying** > **Copy selected files to ...** prompts you to specify which files are copied:

![The "Files to copy?" dialog.](img/copy-selected-files-dialog.png)

Type the destination where the files will be copied in the **Destination** field, or use the **Choose...** button to navigate to it. VDS will copy the selected files to the location you have specified when you click the **OK** button.

Specify the files to be copied by the operation by filling in the **Only copy files with these tags** field to restrict the copied files to those that have had the specified tag applied to them in the database and/or by filling in the **Skip files with these tags** field to eliminate files with certain tags from the copying process. It is possible to apply both types of constraints to the same file-copying operation. If you select **Infer tags from file names**, then VDS will treat files that do not have one of the tags you specified in one of the tag-related fields as having that tag, provided that it occurs in the name of the file, and provided that that tag already occurs elsewhere in the database.

If you select the **Copy symlinks as symlinks (not files)** option, then any symbolic links referred to by your database will be copied as symbolic links, instead of copying the files to which they are a reference. (*Symbolic links* are a type of reference to another file that is common in Unix-related file systems.) If this option is not selected, any symbolic links that the copying operation encounters will be replaced by the referent of the symbolic link.

Choosing **Utilities** > **Selective copying** > **Create symlinks to selected files** prompts you to choose a location where the selected files will have a reference to them created, and then creates a **symbolic link** (symlink) to each selected file in that location.

<img src="img/icons/Information.svg" align="right" width="48">Symlinks are relatively common in Unix-descended operating systems, including macOS and Linux, and relatively uncommon under Windows, where they are only supported on drives formatted with the NTFS file system and only if the currently active user account has specifically had the ability to create symlinks enabled. Windows users who are unable to create symbolic links should ensure they are trying to create their symlinks on NTFS drives and ensure that their user accounts are able to create this type of file system object.

All of the options available when using the "Copy selected files to..." option are available when creating selected symlinks, except for the "copy symlinks as symlinks" option, which makes no sense in the context of creating symlinks.

If you are copying many files to a new location, or if the file-copying operation is going to copy the files to a location where writing is slow (such as over a network connection), you may prefer to defer the copying operation until a later time. One way to do this is to create a script that will perform the copying operation at a more convenient time. You can do this by choosing one of the options from the **Utilities** > **Selective copying** > **Create copying script** submenu. Choose **Batch file (Windows)** to create a batch file that can be run under Windows. Choose **.sh script (macOS/Linux/other Unix)** to create a script that will run under the `sh` shell (and its descendants, including `bash` and `dash`) under a Unix-like operating system. Both options will present you with an options dialog allowing you to specify tags to include and tags to ignore, much like the file-copying operation.

### Working with plug-ins

VideoDataStore provides a *plug-in mechanism* by which users can add new functionality to the program by writing bits of Python code, called **plug-ins**, and installing them in the program's plug-in installation folder. These plug-ins then appear in the **Utilities** > **Plug-ins** menu, and invoking them via the menu system allows them to work with the metadata stored in your VDS databases.

This section of the manual discusses the plug-ins included with VideoDataStore and some basic aspects of plug-in functionality, but does not discuss writing plug-ins. See [Appendix: Writing VideoDataStore Plug-Ins](#appendix-writing-videodatastore-plug-ins) for information about plug-in authoring.

#### Plug-in basics

Plug-ins are bits of Python code that can operate on your VDS databases. You install them in a specific folder, which you can specify on [the "file locations" tab](#the-file-locations-tab) of the Preferences dialog. If VDS is running when you install a plug-in, you must quit and restart the program before the new plug-in becomes available. Once you have installed a plug-in, it becomes available in the **Utilities** > **Plug-ins** submenu:

![The Plug-ins menu in a default installation of VideoDataStore.](img/plug-ins-menu.png)

Depending on which plug-ins you (or your system administrator) have installed, your plug-ins menu may have different items. The menu above shows the version of the menu that appears with a default installation of VDS with no additional plug-ins installed.

Some plug-ins only display information about your database; other plug-ins request permission to make changes to it. Whether a plug-in requests permission to make changes to the database is a design decision made by the plug-in author. If a plug-in has been written to ask for permission to operate on your database, you will be prompted to give permission when you select the plug-in from the menu.

<img src="img/icons/Caution.svg" align="right" width="48">If a plug-in has not been written to ask for permission to operate directly on your database, the plug-in will instead be given a copy of your data to work with; any changes it accidentally makes will not propagate to your own data. VDS does this as an attempt to put up guardrails so that plug-ins do not modify your database accidentally, but a malicious plug-in written by someone who is determined to circumvent these guardrails cannot be completely prevented from doing so. For this reason, you should only use plug-ins from sources you trust completely.

Choose **Utilities** > **Plug-ins** > **About plug-ins...** to get an overview of currently installed plug-ins.

Choose items from the **Utilities** > **Plug-ins** > **Visualizations** menu to display one of the  visualizations of the metadata in your database. See [Visualizations](#visualizations), below, for more information about these plug-ins.

There is nothing magical or special about "Visualization" plug-ins; they are written in the same way as any other plug-in. They appear in the **Visualizations** sub-menu because the plug-in is installed in a `Visualizations/` directory inside the plug-in directory you have configured. If you wish, you can organize your installed plug-ins into other folders, and the folder structure you choose will be replicated in the structure of the plug-ins menu that VDS constructs.

#### Plug-ins installed by default

Choose **Utilities** > **Plug-ins** > **Install optional Python modules** to scan the entire VDS program and all of its plug-ins for attempts to use Python expansion modules. Though the main VDS program is itself written only to depend on Python's standard library, which is installed by default with every standard Python installation, plug-ins have no such requirement. If they depend on Python language modules that are not already installed, this plug-in attempts to install them for the copy of Python that is currently running the program, and will pop up a text window describing what it is doing. 

Installing modules to be used by a particular version of Python can be a complex process and this plug-in will not always succeed. In part, this is because some systems install Python in ways in which modules are intentionally made difficult to install; the system installation of Python on some Linux systems, for instance, needs to have extension modules installed by the system package manager instead of by Python's own module-installation process. If you are using this plug-in to try to install Python modules, make sure to examine the output it produces: you may need to retry installing some or all plug-modules manually. (But at least you'll know which modules need to be installed.)

Choose **Utilities** > **Plug-ins** > **URL validator** to  validate any URLs you have gathered in tags by using a prefix to associate URLs with individual files in your database. For instance, if you have tagged your files to indicate the source where a video originated using tags the look like `url:example.com/videos/33127`, then you can  use this plug-in to check whether all of the URLs embedded in these tags are still valid (i.e., point to a real web address that resolves and does not result in an error). Choosing this plug-in asks you to fill in some basic parameters about how the check should occur:

![Choosing parameters for a URL validatation run.](img/url-validator-params.png)

Enter the tag prefix that indicates a tag stores a web address in the **Tag prefix** field. By default, the field contains `url:`, but VDS does not enforce this data ontology: you might just as well prefer to use `source:` or `website:` or some other prefix entirely. VDS will gather all of the tags in the database that begin with the tag prefix you specify, strip the prefix from the tags, and treat the rest of the tag as a URL to verify.

Select **Only domain names** if you only want to verify that the domain name from tags exists. If you do not select this, the plug-in will check the full URL specified. Note that this may increase the amount of validation that needs to be done, perhaps drastically: if all of your videos come from (for instance) youtube.com, then selecting this option means that only youtube.com needs to be verified to exist, whereas not selecting it means that every file with a `url:` tag needs to be verified individually.

Enter a number of seconds in the **seconds between same-domain checks** to make sure that the plug-in doesn't check the same domain too often. This is considered polite (and also may help to keep the server's automated defenses from considering you to be a denial-of-service attack). Choosing this has no effect if "Only domain names" is selected, because in that case the same domain is never visited more than once anyway.

Enter a number of seconds between attempts to verify a site in the **timeout (seconds)** field. Each thread you are using to validate URLs will pause for this long after every determination that a URL is valid or invalid before attempting to validate another URL. Making sure not to produce many validation attempts in rapid succession can help to make sure that your Internet connection does not become swamped, that other programs on your computer can also access the network, and that your ISP does not think you are attempting to conduct a denial-of-service attack.

Select **Treat redirects as valid** if you want the plug-in to follow redirects from the original URL to new URLs, possibly more than once, and validate that the redirected URL is valid. If you do not select this option, any redirect will cause the URL that prompted it to be treated as an invalid URL.

Enter a positive integer in **Max threads** that is at least one but less than (or equal to) the number of processor cores on your system. This is the number of worker threads that will be attempting to validate URLs at the same time. Setting this too high might cause your system to become unresponsive, or your ISP to think you are attacking other systems, but will complete the check sooner. Leaving it at 1 is probably safe but will take longer. On most modern systems, you should safely be able to bump the value at least a little bit above 1.

When you click the **OK** button, the plug-in will begin to check the URLs (either full URLs or domain names) in your database, and will display a window listing the valid and invalid URLs as it finds them. Both lists give you the option to click a **Change tagged URL** button, if you want to edit a URL you see in that list; click that URL and then the button, enter the new tag you would like to replace the current tag with, and the plug-in will replace the relevant tag in any files that have it. (The URL you are editing will disappear from the list in which it appeared, but the new URL to which you have changed it will not appear in either list; that new URL will not be validated until you re-run the plug-in.) Both lists also give you a **Delete tagged URL** button, if you want to delete all tags containing a URL; click the URL in the list, then the button, to do so.

Both lists also provide a context menu that you can bring up by right-clicking on the list to operate on the list's currently selected file(s). In addition to the **Change tagged URL...** and **Delete tagged URL...** opens, which duplicate the functionality of the buttons next to the lists, there are two more options. Choosing **Select files with this tag in main window** will select all titles that are tagged with the highlighted tag(s) in the program's main window. And **Export list** will allow you to export the data the list contains as a JSON file, plain text file, HTML file, or comma-separated values (`.csv`) file.

Selecting **Utilities** > **Plug-ins** > **Validate file metadata** runs a quick pass over all the metadata in the database, ensuring everything that VDS knows about every file can be represented as a Unicode string. VDS stores certain metadata about the internal structure of files based on how those files self-report that information. (For instance, for each audio, video, subtitle or other data stream inside a video file, VDS copies its own description into your VDS database.) If this information is damaged in such a way that it cannot be represented as a Unicode string, VDS will choke on certain types of operations that require processing that data, such as exporting the database to JSON, or displaying the corrupted metadata to you in a dialog box or window.

If "Validate file metadata" finds information that it cannot represent as a Unicode string, it will pop up the [file information window](#the-file-information-window) for all such files. This does not immediately give you a way to solve the problem from within VDS, but it does tell you which files are causing the problem, and gives you a chance to perform surgery on those files using another tool, or to remove them from your VDS database so you can complete the operation that is currently choking on their damaged metadata.

Selecting **Utilities** > **Plug-ins** > **Validate file metadata** ensures that the filenames of each file represented in the database are valid (i.e., can be represented as Unicode strings). Files containing invalid Unicode sequences sometimes occur on Windows and Linux, and can cause similar problems as corrupted metadata that cannot be represented as Unicode. 

This is similar to what "Validate file metadata" does, but limited to file names, as opposed to all metadata stored for the file. Happily, these problems are relatively easy to solve: if the plug-finds an invalid file name, it presents you with a Save As ... dialog box so you can rename that file.


##### Visualizations

Choose **Utilities** > **Plug-ins** > **Visualizations** > **Tag Cloud** to generate a tag cloud from the tags in your database:

![Choosing tag cloud options.](img/tag-cloud-options.png)

Enter the **height** and **width** of the image you want to generate in the appropriate fields. The **scale** parameter makes fine adjustments in how closely together the plug-in attempts to pack individual pieces of text. 

Enter the maximum number of tags you want to see in **maximum tags in cloud**. (The amount of time it takes to generate the cloud and the amount of memory needed to do so increases rapidly with larger numbers of tags. Start with two to three hundred as a maximum and see whether that takes too long for your machine before slowly raising this number.)

You can choose to save the generated tag cloud to a file by selecting **save to disk**, and/or to display the generated tag cloud in a window by selecting **display in window**. (The window that opens to display the tag cloud also has a **File** menu that will allow you to save the file to disk.)

A sample generated tag cloud, based on my tags for videos that appear in my `Photos` folder on my hard drive:

![A sample tag cloud.](img/tag-cloud.png)

## Appendix: Batch Processing from the Command Line

One of the more awkward parts of the current (alpha) version of VideoDataStore (VDS) is the mechanics of how batch-processing runs process scheduled changes to media files. At this time, there is no way to prevent VDS from processing the entire queue of files scheduled, and processing the queue locks up the VDS program for long periods of time, preventing you from using it to do anything else.

These problems will be fixed in a later version of VDS, but in the meanwhile, there is another way that a database's processing queue can be processed from the command-line interface instead of through the graphical interface to your database. This provides more flexibility in how much of the existing processing queue you want to process at a given time, and allows you to continue using the graphical interface to VDS (as long as you are not trying to edit the same database that is being processed). The Python script `batch.py`, in the main VideoDataStore installation directory, can be used for this.

To process videos that a database has queued for processing, you must first schedule those videos for processing using the graphical VDS program. Once you have done so, you can invoke the `batch.py` script from a terminal interface using a command that might look like:

```bash
./batch.py /mnt/media-server/.metadata.dat
```

(Windows users may need to drop the leading `./`.) This simplest possible use of the `batch.py` script simply reads the database into memory and processes all files that are waiting to be processed, then exits. More complex invocations can specify additional parameters on the command line, before the batch file to process:

You can use the `--quit-after N`, `--quit N`, or `-q N` options to help control the running time of the batch processing run. If you specify this parameter, `batch.py` will pause after each video in its queue is processed and check to see if at least N seconds have passed. If at least `N` seconds have passed, it stops processing, leaving the rest of the queue unprocessed at this time. Note that this means that `batch.py` will take *at least* N seconds, **not** that it will take at most `N` seconds! (VDS cannot, in any case, reliably predict in advance how long it will take to process a single video, not does it interrupt video processing in the middle of handling a single video.)

You can use the `--max-success C`, `--max C, or `-m C`options to cause `batch.py` to stop processing after successfully processing `C` media files.

<img src="img/icons/Information.svg" align="right" width="48">If  you specify *both* `--quit-after` and `--max-successes` (or their short forms), `batch.py` will stop processing when *either* condition becomes true, rather than waiting for both conditions to become true.
                       
You can use the `--prune-first`, `--prune`, or `-p` switches to prune missing files from the database before processing.

You can use the `-h` or `--help` switches to print a short help message and exit without processing any files.

You can use the `--version`, `--vers`, or `--ver` switches to display version information and exit without processing any files. 

You can use the `--status` or `--stat` switches to display the batch-processing status for the specified database (such as how many files are waiting to be processed), then quit without doing any processing.


## Appendix: Writing VideoDataStore Plug-Ins

VideoDataStore (VDS) supports extending its functionality by writing plug-in extensions in Python. Since VDS is a Python program itself, your plug-ins can use any of VDS's own code to interact with or display databases, or to display an interface to the user. This appendix describes how to write a plug-in for VDS; it assumes you already understand basic and intermediate Python concepts, including Python's object system.

### How VDS interacts with plug-ins: An overview

All plug-ins that VDS uses must be contained in Python scripts with a specific structure (to be described shortly) and `.py` extension. Each such file can describe only one VDS plug-in that will appear in VDS's plug-ins menu. These files must be inside the `plugins/` directory that the user has configured. When VDS starts up, it scans this folder, parses the `.py` files it finds, and creates the plug-ins described by those files. At the same time, it builds the **Utilities** > **Plug-ins** menu, creating a menu item for each `.py` file it finds that appropriately describes a VDS plug-in.

Each `.py` file describing a VDS plug-in must meet the following requirements:

1. It must import the `plugins` module from `[VDS installation directory]/vds/plugins`, probably by doing something like `import vds.plugins as plugins`;
2. It must define an object class that VDS can create an instance of to implement your plug-in. 
3. The object class that it defines *must* descend from the `BasePlugin` class in `vds.plugins`, which is an abstract superclass specifying methods that your plug-in class is required to implement.
4. Your plug-in class must define a `do_processing` method (discussed in more detail below) that does whatever processing your plug-in is designed to perform and then returns information (in a format to be discussed in more detail below) about any windows it has created while running.
5. Your plug-in class must define a class-level variable called `plugin_name`. It must be set to a string that specifies the name to use as the plug-in name that will be displayed in VDS's plug-ins menu.
6. The `.py` file must define, at the module level, a variable with the name `__PLUGIN_CLASS__`, and must assign the plugin class (not the *name* of the class; the class itself) that you want to appear in the VDS menu to this variable.

### A skeleton plug-in 

This section presents a sample plug-in that does nothing, plus commentary on that plug-in and on the plug-in structure in general.

```python
from typing import Iterable, Optional, Type

import vds.metadata_handling as mh
import vds.plugins as plugins

class SamplePlugIn(plugins.BasePlugin):
    plugin_name = "Sample Plug-In"
    needs_write_access = False

    def __init__(self) -> None:
        """No special initialization needed here.
        """
        pass
    
    def do_processing(self, database: mh.MetadataStore,
                      root_window: Optional[Type[tk.Tk]] = None
                      ) -> Iterable[Tuple[str, Type[tk.Toplevel]]]:
        """Do the actual processing and return an iterable containing 
        information about any windows created during the plug-in's run.
        If no windows are created, simply return an empty iterable.
        """
        return list()

__PLUGIN_CLASS__ = SamplePlugIn
```

#### Overview and class-level attributes

Your plug-in need not use type annotations, even though the sample plug-in presented here does so for the sake of documentary clarity. If your plug-in *does* use type annotations, they should be correct, so that your plug-in runs quickly and correctly in alternative implementations of Python. 

The current version of VDS recognizes and responds to three different class-level attributes in a plug-in class. Of these three, it is only mandatory for individual plug-ins to specify `plugin_name`. `plugin_name` must be a Python string that specifies the display name of the plug-in as that name should be displayed in VDS's plug-ins menu.

If your plug-in needs to be able to make changes to the database the user has loaded, specify `needs_write_access = True` as a class-level attribute. If you specify this, VDS will pass a reference to the database itself in the `database` parameter and a reference to the main program window in the `root_window` parameter when it calls your plug-in's `do_processing` method. (If you do not set `needs_write_access` to `True`, VDS instead passes a deep copy of the database data in the `database` parameter and the value `None` for the `root_window` parameter.)

If you want to prevent your plug-in from being displayed in VDS's plug-ins menu at all, you can see the class-level attribute `hide` to `True`. This may be useful under certain unusual circumstances, such as if you write a plug-in as an abstract base class meant only to be inherited from by other plug-ins.

Your plug-in is of course welcome to define and use other class-level or instance-level variables, or module-level variables, to accomplish what it needs to accomplish.


#### The `__init__()` method

Your plug-in does not have to have an `__init__()` method if it does not have any use for one. If it does have an `__init__()` method, that method will be called during the initialization of the top-level application, which is long, long before the user loads a database, let alone tries to use the plugin to process it in any way. It will never be passed any parameters (aside from the plug-in instance that is being initialized).

If a plug-in needs to do any set-up at this time, it can, though it should not do anything that substantially delays the process of starting the application --        this method, if present, will be run before the main window is even visible! Long processing here would make the application appear to be frozen.

If long precessing at initialization time *really is* absolutely necessary, this method should start an additional thread to perform that initialization in the background and then return quickly from the `__init__()` method, then check to be sure that it's completed before doing any real processing later on. Note that the `__init__()` method for your plug-in is called only once, when the program starts up, and not before each time that the user invokes it. Doing set-up that only needs to happen once, no matter how often the plug-in is called, is probably most efficiently done in the `__init__()` method, or in a thread that it starts.

It's probably easier to do shorter initialization from within the `do_processing()` method, though, which is called when the program has finished starting up, a database has been loaded, and the user is actually trying to use the plug-in.

#### The `do_processing()` method

Your plug-in's `do_processing()` method is called to perform the actual processing that the plug-in does. The `database` parameter passed to `do_processing()` is (by default) a (deep) *copy* of the database being operated on. If the plug-in needs to be able to alter the database, and therefore needs a reference to the database itself instead of to a copy of it, the plugin's class-level `needs_write_access` attribute must be `True`, and the user will be prompted to give write access to the database before `do_processing()` is called.

The `root_window` parameter passed to this method is always `None` if the plug-in's `need_write_access` attribute is `False`; if the plug-in needs access to the root window (which contains a reference to the actual database, and therefore leaks this access), then your plug-in must set `need_write_access` to `True`, in which case a reference will be provided to the window.

What the function returns must be a (possibly empty) list of 2-tuples representing the unclosed windows that the plugin leaves open when this method has finished running: each must be of the form `(window name, window reference)`, where the first (string) element is an identifier that the plugin should assign and must try hard to make as unique as possible among all identifiers used by all windows in the application; the second element is a reference to a window that the plugin created and has not closed. Every window created but not closed must be included in this list.

Windows created need not be Tkinter `Toplevel` windows or a subclass; you can create windows of any type you like. However, if you annotate the method's return value, it should be annotated accurately to ensure that it is performant if the application and its plugins are compiled with Cython or otherwise analyzed.

Plugins should try to create a unique identifier for the string parameter, but must not assume that the identifier will not be further modified: the plugin itself doesn't have enough information to ensure that this is true. The application may need to modify the returned identifier.

The class object will be held in memory between runs and can be used to store data (e.g., default parameters) if necessary.

### Examples

A rather short example plug-in can be found in the `plugins/filename_validator.py` plugin, which implements the "Validate file names" plug-in.

A longer example plug-in, which demonstrates using modules outside the standard library, prompting the user for parameters, and creating a graphic to be displayed in a window, is `plugins/Visualizations/tag_cloud.py`, which implements the Tag Cloud plug-in.

A longer example using a custom-designed window, threading, and network operations can be found in `plugins/url_validator.py`, which implements the URL Validator plug-in.


## Appendix: Reporting Bugs

Every non-trivial piece of software has bugs. VideoDataStore certainly has its fair share. Please report bugs in VideoDataStore, and errors or omissions in this manual, in the project's [GitHub issue tracker](https://github.com/patrick-brian-mooney/VideoDataStore/issues). Feature requests should also be made in the same issue tracker.

## Copyright and Attributions

### VideoDataStore program

VideoDataStore is copyright 2022-26 by Patrick Mooney. It is free software released under the GNU GPL, either version 3 or (at your option) any later version. See the file [LICENSE.md](https://github.com/patrick-brian-mooney/VideoDataStore/blob/master/LICENSE.md) for details.

### User manual

This manual is copyright &copy; 2026 by Patrick Mooney.

This manual, including its text and original graphical illustrations, is dual-licensed. You may redistribute and/or modify it under the terms of either:

* [The Creative Commons Attribution-ShareAlike 4.0 International License](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en) (CC BY-SA 4.0), or
* The GNU General Public License as published by the Free Software Foundation, either [version 3](https://www.gnu.org/licenses/gpl-3.0.txt) of the License, or (at your option) any later version (GPL-3.0-or-later).

You may choose whichever license best suits your use case. When distributing derivative works, you must provide appropriate credit, indicate if changes were made, and distribute your contributions under the same license you chose for the original work.

### Third-Party Assets

While the text and original illustrations of this manual are dual-licensed under CC BY-SA 4.0 OR GPL-3.0-or-later, certain graphical elements incorporate third-party works under their own open-source licenses:

* Caution, adapted from Caution by David Khai from <a href="https://thenounproject.com/browse/icons/term/caution/" target="_blank" title="Caution Icons">Noun Project</a> (CC BY 3.0)
* clock icon, adapted from clock by David Khai from <a href="https://thenounproject.com/browse/icons/term/clock/" target="_blank" title="clock Icons">Noun Project</a> (CC BY 3.0)
* closed icon, adapted from closed by David Khai from <a href="https://thenounproject.com/browse/icons/term/closed/" target="_blank" title="closed Icons">Noun Project</a> (CC BY 3.0)
* Information, adapted from Information by David Khai from <a href="https://thenounproject.com/browse/icons/term/information/" target="_blank" title="Information Icons">Noun Project</a> (CC BY 3.0)
