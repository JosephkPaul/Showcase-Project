"""The investigation of one warning. The comparison in `evaluation` chose this way to do it."""

from investigate.graph import build_graph, find_recalls, set_aside

INVESTIGATION = build_graph(set_aside, find_recalls)
