#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A sample plugin demonstrating how VideoDataStore plugins must be written.
"""


import tkinter as tk
import typing


import gui_utils as gu
import metadata_handling as mh
import plugins


class WordCloudVisualizer(plugins.BasePlugin):
    plugin_name = "Word Cloud from Tags"

    @gu.TextBoxRedirector
    def __init__(self) -> None:
        """No special initialization needed here.
        """
        for mod in ['wordcloud', 'matplotlib', 'matplotlib.pyplot', 'PIL', 'numpy']:
            if not plugins.ensure_installed(mod):
                self.hide = True

    def do_processing(self, database: mh.MetadataStore) -> typing.Iterable[typing.Tuple[str, tk.Toplevel]]:
        """Do whatever actual processing is needed here. This sample plugin just pops up
        a stupid-looking dialog.
        """
        import wordcloud
        import matplotlib.pyplot as plt
        import PIL
        from PIL import Image
        import numpy as np

        counts = database.all_tags_with_counts()
        wc = wordcloud.WordCloud(width=800, height=600)
        wc.generate_from_frequencies({phrase: float(frequency) for phrase, frequency in counts.items()})        # not sure if we NEED to convert int to float here, but the documentation syas "float," so it gets floats
        wc.to_file('/home/patrick/Desktop/output.png')

        gu.redirect_prints_to_text_box(print, f"There are {len(database)} entries in the database!")
        gu.confirm_prompt("Just letting you know: a plugin is displaying this information!")
        return list()


__PLUGIN_CLASS__ = WordCloudVisualizer     # This variable must be defined and must point to the plugin class.


if __name__ == "__main__":
    print("Sorry, no self-test code here!")
