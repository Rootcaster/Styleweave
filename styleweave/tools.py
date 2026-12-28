"""What was done, in words. An edit keeps the whole plan as it is after it: going back is immediate."""
from .language import txt
TOOLS = {}; GROUPS = {}       # the shared window opens tools from this table: here, everything is on the right of the views
def describe(op, names=None): return txt(op['what'])
