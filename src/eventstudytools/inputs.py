"""Application input (parameter) classes for the eventstudytools API.

Each research app on eventstudytools.com is configured through a JSON
document sent to ``/task/conf``.  The classes below build that document.
"""

from __future__ import annotations

from typing import Dict, List, Optional

#: Benchmark models accepted by the abnormal-return calculator (ARC).
BENCHMARK_MODELS_ARC = {
    "mm": "Market Model",
    "mm-sw": "Scholes/Williams Model",
    "mam": "Market Adjusted Model",
    "cpmam": "Comparison Period Mean Adjusted Model",
    "ff3fm": "Fama-French 3-Factor Model",
    "ffm4fm": "Fama-French-Momentum 4-Factor Model",
    "ff5fm": "Fama-French 5-Factor Model",
    "garch": "GARCH(1,1) Model",
    "egarch": "EGARCH(1,1) Model",
    "capm": "CAPM",
}

#: Benchmark models accepted by the abnormal-volume calculator (AVC).
BENCHMARK_MODELS_AVC = {
    "mm": "Market Model",
    "mm-sw": "Scholes/Williams Model",
    "mam": "Market Adjusted Model",
    "cpmam": "Comparison Period Mean Adjusted Model",
    "cmm": "Constant Mean Model",
}

#: Test statistics accepted by ARC/AVC (per-event and cross-sectional).
ARC_TEST_STATISTICS = {
    "art": "AR t-test",
    "cart": "CAR t-test",
    "aart": "AAR cross-sectional t-test (Csect T)",
    "caart": "CAAR cross-sectional t-test (Csect T)",
    "abhart": "ABHAR t-test",
    "aarptlz": "AAR Patell Z",
    "caarptlz": "CAAR Patell Z",
    "aaraptlz": "AAR Adjusted Patell Z (Kolari/Pynnonen)",
    "caaraptlz": "CAAR Adjusted Patell Z (Kolari/Pynnonen)",
    "aarbmpz": "AAR BMP Z (StdCSect Z)",
    "caarbmpz": "CAAR BMP Z (StdCSect Z)",
    "aarabmpz": "AAR Adjusted BMP Z (Kolari/Pynnonen)",
    "caarabmpz": "CAAR Adjusted BMP Z (Kolari/Pynnonen)",
    "aarskewadjt": "AAR skewness-corrected t-test",
    "caarskewadjt": "CAAR skewness-corrected t-test",
    "abharskewadjt": "ABHAR skewness-corrected t-test",
    "aarrankz": "AAR Rank Z (Corrado)",
    "caarrankz": "CAAR Rank Z (Corrado)",
    "aargrankt": "AAR Generalized Rank T",
    "caargrankt": "CAAR Generalized Rank T",
    "aargrankz": "AAR Generalized Rank Z",
    "caargrankz": "CAAR Generalized Rank Z",
    "aargsignz": "AAR Generalized Sign Z",
    "caargsignz": "CAAR Generalized Sign Z",
}

#: Default test-statistic selection: the six workhorse statistics.
DEFAULT_TEST_STATISTICS = [
    "aart", "caart", "aarptlz", "caarptlz", "aarbmpz", "caarbmpz",
]

RETURN_TYPES = ("log", "simple")
NON_TRADING_DAYS = ("later", "earlier", "keep", "skip")
RESULT_FILE_TYPES = ("csv", "xls", "xlsx", "ods")
DATA_SOURCE_TYPES = ("csv", "csv_zip", "xls", "xls_zip", "xlsx", "xlsx_zip")


class ApplicationInput:
    """Base class: builds the ``/task/conf`` JSON document."""

    #: application key on the API server, e.g. ``"arc"``
    app_key: str = ""
    #: file keys the application expects, in upload order
    file_keys: List[str] = []

    def __init__(self, result_file_type: str = "csv", locale: str = "en",
                 email: Optional[str] = None,
                 data_source_type: str = "csv") -> None:
        if result_file_type not in RESULT_FILE_TYPES:
            raise ValueError(f"result_file_type must be one of {RESULT_FILE_TYPES}")
        if data_source_type not in DATA_SOURCE_TYPES:
            raise ValueError(f"data_source_type must be one of {DATA_SOURCE_TYPES}")
        self.result_file_type = result_file_type
        self.locale = locale
        self.email = email
        self.data_source_type = data_source_type

    def _parameters(self) -> Dict:
        return {"result_file_type": self.result_file_type}

    def to_dict(self) -> Dict:
        task: Dict = {"locale": self.locale}
        if self.email:
            task["email"] = self.email
        return {
            "task": task,
            "application": {
                "key": self.app_key,
                "data_sources": [
                    {"key": k, "type": self.data_source_type, "hash": ""}
                    for k in self.file_keys
                ],
            },
            "parameters": self._parameters(),
        }


class _AxCInput(ApplicationInput):
    """Shared logic of the return/volume/volatility calculators."""

    file_keys = ["request_file", "firm_data", "market_data"]
    benchmark_models: Dict[str, str] = BENCHMARK_MODELS_ARC
    default_benchmark_model = "mm"

    def __init__(self, benchmark_model: Optional[str] = None,
                 return_type: str = "log",
                 non_trading_days: str = "later",
                 test_statistics: Optional[List[str]] = None,
                 regression_method: str = "ols",
                 **kwargs) -> None:
        super().__init__(**kwargs)
        benchmark_model = benchmark_model or self.default_benchmark_model
        if benchmark_model not in self.benchmark_models:
            raise ValueError(
                f"benchmark_model {benchmark_model!r} not in "
                f"{sorted(self.benchmark_models)}")
        if return_type not in RETURN_TYPES:
            raise ValueError(f"return_type must be one of {RETURN_TYPES}")
        if non_trading_days not in NON_TRADING_DAYS:
            raise ValueError(f"non_trading_days must be one of {NON_TRADING_DAYS}")
        test_statistics = list(test_statistics or DEFAULT_TEST_STATISTICS)
        unknown = set(test_statistics) - set(ARC_TEST_STATISTICS)
        if unknown:
            raise ValueError(f"unknown test statistics: {sorted(unknown)}")
        self.benchmark_model = benchmark_model
        self.return_type = return_type
        self.non_trading_days = non_trading_days
        self.test_statistics = test_statistics
        self.regression_method = regression_method

    def _parameters(self) -> Dict:
        p = super()._parameters()
        p.update({
            "return_type": self.return_type,
            "non_trading_days": self.non_trading_days,
            "benchmark_model": self.benchmark_model,
            "regression_method": self.regression_method,
            "test_statistics": self.test_statistics,
        })
        return p


class ARCInput(_AxCInput):
    """Abnormal Return Calculator (ARC) configuration."""

    app_key = "arc"


class AVCInput(_AxCInput):
    """Abnormal Volume Calculator (AVC) configuration."""

    app_key = "avc"
    benchmark_models = BENCHMARK_MODELS_AVC


class AVyCInput(_AxCInput):
    """Abnormal Volatility Calculator (AVyC) configuration."""

    app_key = "avyc"
    benchmark_models = {"garch": "GARCH(1,1) Model"}
    default_benchmark_model = "garch"


class CATAInput(ApplicationInput):
    """Content Analysis Tool (CATA, News Analytics) configuration."""

    app_key = "cata"
    file_keys = ["text_data", "keywords_data"]


class EDIInput(ApplicationInput):
    """Event Date Identification (EDI) configuration."""

    app_key = "edi"
    file_keys = ["text_data"]
