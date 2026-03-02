import warnings

try:
    # Try to import the native extension
    # This might be named 'iceoryx2_adapter' or 'iceoryx2_adapter.iceoryx2_adapter' depending on build
    from .iceoryx2_adapter import _Iceoryx2Publisher, _Iceoryx2Subscriber  # type: ignore
except ImportError:
    warnings.warn(
        "Could not import compiled iceoryx2_adapter extension. Using Python stubs. "
        "Performance will be degraded and zero-copy features are not available.",
        RuntimeWarning
    )

    class _Iceoryx2Publisher:  # type: ignore
        def __init__(self, service_name: str, topic: str):
            self.service_name = service_name
            self.topic = topic
            print(f"[Stub] Publisher initialized for {service_name}/{topic}")

        def publish(self, data: bytes) -> None:
            # In a real stub, we might want to store this to a queue for the subscriber to read
            pass

        def loan_sample(self, size: int) -> bytes:
            return b"\x00" * size

        def release_sample(self, sample: bytes) -> None:
            pass

    class _Iceoryx2Subscriber:  # type: ignore
        def __init__(self, service_name: str, topic: str):
            self.service_name = service_name
            self.topic = topic
            print(f"[Stub] Subscriber initialized for {service_name}/{topic}")

        def subscribe(self) -> None:
            pass

        def receive(self, timeout_ms: int = 1000) -> bytes | None:
            return None

        def has_data(self) -> bool:
            return False
