"""Python client for the eventstudytools.com research API.

Quickstart::

    from eventstudytools import EventStudyAPI, ARCInput

    api = EventStudyAPI("YOUR_API_KEY")
    results = api.run(
        ARCInput(),
        files={
            "request_file": "01_RequestFile.csv",
            "firm_data": "02_FirmData.csv",
            "market_data": "03_MarketData.csv",
        },
        dest_dir="results",
    )
"""

from .client import EventStudyAPI, EventStudyError, ResultFile
from .inputs import (
    ApplicationInput,
    ARCInput,
    AVCInput,
    AVyCInput,
    CATAInput,
    EDIInput,
    ARC_TEST_STATISTICS,
    BENCHMARK_MODELS_ARC,
    BENCHMARK_MODELS_AVC,
)

__version__ = "0.1.0"

__all__ = [
    "EventStudyAPI",
    "EventStudyError",
    "ResultFile",
    "ApplicationInput",
    "ARCInput",
    "AVCInput",
    "AVyCInput",
    "CATAInput",
    "EDIInput",
    "ARC_TEST_STATISTICS",
    "BENCHMARK_MODELS_ARC",
    "BENCHMARK_MODELS_AVC",
]
