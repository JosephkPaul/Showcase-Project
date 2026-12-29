"""The investigation of one warning. The comparison in `evaluation` chose this way to do it."""

from investigate.graph import build_graph, find_recalls

INVESTIGATION = build_graph(find_recalls)
