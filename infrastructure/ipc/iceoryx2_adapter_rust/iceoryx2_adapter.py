"""Python wrapper for iceoryx2 zero-copy IPC.

Provides Rust-backed shared memory publisher/subscriber for
sub-microsecond latency message passing.
"""

from iceoryx2_adapter import Iceoryx2Publisher, Iceoryx2Subscriber

__all__ = ["Iceoryx2Publisher", "Iceoryx2Subscriber"]
