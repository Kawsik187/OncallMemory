"""Read-only evidence adapter package (strictly zero writes, zero code/SQL execution)."""
from app.readers.base import (
    ALLOWED_READ_CAPABILITIES,
    ALLOWED_READ_CAPABILITY_SET,
    CAPABILITY_COSTS,
    RawObservation,
    ReadAdapter,
    ReaderResult,
)
from app.readers.gcp_logging import GCPCloudLoggingAdapter
from app.readers.live_demo import LiveDemoAdapter
from app.readers.replay import ReplayBundleAdapter, discover_replay_bundles

__all__ = [
    "ALLOWED_READ_CAPABILITIES",
    "ALLOWED_READ_CAPABILITY_SET",
    "CAPABILITY_COSTS",
    "GCPCloudLoggingAdapter",
    "LiveDemoAdapter",
    "RawObservation",
    "ReadAdapter",
    "ReaderResult",
    "ReplayBundleAdapter",
    "discover_replay_bundles",
]
