import importlib
import sys
import types

import pytest


class _FakeNVMLError(Exception):
    def __init__(self, value, message="NVML Error"):
        super().__init__(message)
        self.value = value


class _FakeNVMLErrorNotSupported(_FakeNVMLError):
    def __init__(self):
        super().__init__(3, "Not Supported")


def _build_fake_pynvml():
    mod = types.ModuleType("pynvml")
    mod.NVMLError = _FakeNVMLError
    mod.NVMLError_NotSupported = _FakeNVMLErrorNotSupported
    mod.NVML_ERROR_NOT_SUPPORTED = 3
    mod.NVML_ERROR_UNKNOWN = 999
    mod.NVML_ERROR_NOT_FOUND = 6
    mod.NVML_BRAND_UNKNOWN = 0
    mod.NVML_BRAND_QUADRO = 1
    mod.NVML_BRAND_TESLA = 2
    mod.NVML_BRAND_NVS = 3
    mod.NVML_BRAND_GRID = 4
    mod.NVML_BRAND_GEFORCE = 5
    mod.NVML_FEATURE_DISABLED = 0
    mod.NVML_PAGE_RETIREMENT_CAUSE_COUNT = 2
    mod.nvmlInit = lambda: None
    mod.nvmlShutdown = lambda: None
    mod.nvmlDeviceGetCount = lambda: 1
    mod.nvmlDeviceGetHandleByIndex = lambda idx: f"handle-{idx}"
    mod.nvmlDeviceGetPciInfo = lambda handle: types.SimpleNamespace(
        busId="0000:00:00.0"
    )
    mod.nvmlDeviceGetSupportedMemoryClocks = lambda handle: []
    mod.nvmlDeviceGetSupportedGraphicsClocks = lambda handle, clock: []
    return mod


@pytest.fixture
def smi_module(monkeypatch):
    try:
        import pynvml  # noqa: F401
    except ImportError:
        fake_pynvml = _build_fake_pynvml()
        monkeypatch.setitem(sys.modules, "pynvml", fake_pynvml)

    if "pynvml_utils.smi" in sys.modules:
        smi = importlib.reload(sys.modules["pynvml_utils.smi"])
    else:
        smi = importlib.import_module("pynvml_utils.smi")

    monkeypatch.setattr(smi, "nvmlInit", lambda: None)
    monkeypatch.setattr(smi, "nvmlShutdown", lambda: None)
    monkeypatch.setattr(smi, "nvmlDeviceGetCount", lambda: 1)
    monkeypatch.setattr(smi, "nvmlDeviceGetHandleByIndex", lambda idx: f"handle-{idx}")
    monkeypatch.setattr(
        smi,
        "nvmlDeviceGetPciInfo",
        lambda handle: types.SimpleNamespace(busId="0000:00:00.0"),
    )

    smi.nvidia_smi._nvidia_smi__instance = None
    smi.nvidia_smi._nvidia_smi__handles = None
    try:
        yield smi
    finally:
        smi.nvidia_smi._nvidia_smi__instance = None
        smi.nvidia_smi._nvidia_smi__handles = None


def test_supported_clocks_handles_nvml_not_supported(smi_module, monkeypatch):
    def raise_not_supported(handle):
        raise smi_module.NVMLError(smi_module.NVML_ERROR_NOT_SUPPORTED)

    monkeypatch.setattr(
        smi_module, "nvmlDeviceGetSupportedMemoryClocks", raise_not_supported
    )

    instance = smi_module.nvidia_smi.getInstance()
    result = instance.DeviceQuery("supported-clocks")

    assert result["gpu"][0]["supported_clocks"] == "N/A"


def test_supported_clocks_handles_nvml_other_error(smi_module, monkeypatch):
    def raise_unknown(handle):
        raise smi_module.NVMLError(smi_module.NVML_ERROR_UNKNOWN)

    monkeypatch.setattr(smi_module, "nvmlDeviceGetSupportedMemoryClocks", raise_unknown)

    instance = smi_module.nvidia_smi.getInstance()
    result = instance.DeviceQuery("supported-clocks")

    assert isinstance(result["gpu"][0]["supported_clocks"], str)
    assert len(result["gpu"][0]["supported_clocks"]) > 0


def test_supported_clocks_success(smi_module, monkeypatch):
    monkeypatch.setattr(
        smi_module, "nvmlDeviceGetSupportedMemoryClocks", lambda handle: [5001]
    )
    monkeypatch.setattr(
        smi_module,
        "nvmlDeviceGetSupportedGraphicsClocks",
        lambda handle, mem_clock: [1500, 1200],
    )

    instance = smi_module.nvidia_smi.getInstance()
    result = instance.DeviceQuery("supported-clocks")

    assert result["gpu"][0]["supported_clocks"] == [
        {
            "current": 5001,
            "unit": "MHz",
            "supported_graphics_clock": [1500, 1200],
        }
    ]
