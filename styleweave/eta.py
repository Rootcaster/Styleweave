"""Wall-clock forecasts based on completed work and recent successful runs."""
from .language import txt
from statistics import median
from time import localtime, strftime


def duration(seconds):
    minutes, seconds = divmod(int(seconds), 60)
    return f'{minutes:02}:{seconds:02}'


class Estimate:
    def __init__(self, history, initial=None):
        self.total = median(history) if history else initial
        self.fraction = 0.

    def update(self, elapsed, fraction, now):
        if fraction > self.fraction:
            self.fraction = fraction
            if elapsed >= 2 and fraction >= .12:
                projected = elapsed / fraction
                weight = .35 + .6*fraction
                self.total = (self.total*(1-weight) + projected*weight
                              if self.total else projected)
        if not self.total:
            return txt('Estimating…')
        remaining = round(self.total - elapsed)
        if remaining <= 0:
            return txt('Taking longer than expected · still working')
        end = strftime('%H:%M:%S', localtime(now + remaining))
        return txt('Time left ≈ {left}    ·    Estimated finish {end}', left=duration(remaining), end=end)
