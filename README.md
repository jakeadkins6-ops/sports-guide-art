# sports-guide-art

Team logos for the large size of the Sports Guide widget: up to 14 games in 2 columns, with a logo at each side of a game, on a see-through background. A scheduled task redraws them each morning.

- `slate.png` has the first 14 games of the day, by start time.
- `slate-1.png` leaves out the first game, `slate-2.png` the first two, and so on. The widget moves on to the next picture as games end.

    pip install pillow
    python3 draw_slate.py data.json slate.png

The positions in `draw_slate.py` match the `SLATE` numbers in the widget's code. Change both or neither.
