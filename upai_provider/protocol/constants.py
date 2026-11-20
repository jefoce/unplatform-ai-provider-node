"""Protocol bounds shared by shapes, parsers and config. Stdlib only."""

REFERENCE_LABEL_MAX_CHARS = 64

# Wire feature strings, appended only once the matching route or field exists.
FEATURES: tuple[str, ...] = ("tools.v1",)
MAX_RUNNING_DEFAULT = 1
MAX_RUNNING_MIN = 1
MAX_RUNNING_MAX = 8
MIN_FREE_DISK_BYTES = 5 * 1024**3
RESULTS_QUOTA_BYTES = 20 * 1024**3
