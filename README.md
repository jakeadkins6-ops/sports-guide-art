# sports-guide-art

`slate.png` holds the team logos for the large size of the Sports Guide widget: up to 14 games in 2 columns, with a logo at each side of a game, on a see-through background. A scheduled task redraws it each morning.

    pip install pillow
    python3 draw_slate.py data.json slate.png

The positions in `draw_slate.py` match the `SLATE` numbers in the widget's code. Change both or neither.
