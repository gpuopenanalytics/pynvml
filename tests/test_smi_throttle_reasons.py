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
    mod.NVML_ERROR_NOT_FOUND = 6
    mod.NVML_BRAND_UNKNOWN = 0
    mod.NVML_BRAND_QUADRO = 1
    mod.NVML_BRAND_TESLA = 2
    mod.NVML_BRAND_NVS = 3
    mod.NVML_BRAND_GRID = 4
    mod.NVML_BRAND_GEFORCE = 5
    mod.NVML_FEATURE_DISABLED = 0
    mod.NVML_PAGE_RETIREMENT_CAUSE_COUNT = 2
    mod.nvmlClocksThrottleReasonNone = 0x0000000000000000
    mod.nvmlClocksThrottleReasonGpuIdle = 0x0000000000000001
    mod.nvmlClocksThrottleReasonApplicationsClocksSetting = 0x0000000000000002
    mod.nvmlClocksThrottleReasonUserDefinedClocks = 0x0000000000000002
    mod.nvmlClocksThrottleReasonSwPowerCap = 0x0000000000000004
    mod.nvmlClocksThrottleReasonHwSlowdown = 0x0000000000000008
    mod.nvmlInit = lambda: None
    mod.nvmlShutdown = lambda: None
    mod.nvmlDeviceGetCount = lambda: 1
    mod.nvmlDeviceGetHandleByIndex = lambda idx: f"handle-{idx}"
    mod.nvmlDeviceGetPciInfo = lambda handle: types.SimpleNamespace(
        busId="0000:00:00.0"
    )
    mod.nvmlDeviceGetSupportedClocksThrottleReasons = lambda handle: 0x1
    mod.nvmlDeviceGetCurrentClocksThrottleReasons = lambda handle: 0x1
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
    monkeypatch.setattr(
        smi, "nvmlDeviceGetSupportedClocksThrottleReasons", lambda handle: 0x1
    )
    monkeypatch.setattr(
        smi, "nvmlDeviceGetCurrentClocksThrottleReasons", lambda handle: 0x1
    )

    smi.nvidia_smi._nvidia_smi__instance = None
    smi.nvidia_smi._nvidia_smi__handles = None
    try:
        yield smi
    finally:
        smi.nvidia_smi._nvidia_smi__instance = None
        smi.nvidia_smi._nvidia_smi__handles = None


def test_device_query_clocks_throttle_reasons(smi_module):
    instance = smi_module.nvidia_smi.getInstance()
    result = instance.DeviceQuery("clocks_throttle_reasons.gpu_idle")

    throttle = result["gpu"][0]["clocks_throttle"]
    assert throttle["clocks_throttle_reason_gpu_idle"] == "Active"
    assert throttle["clocks_throttle_reason_sw_power_cap"] == "N/A"
    assert throttle["clocks_throttle_reason_none"] == "N/A"


def test_xml_device_query_clocks_throttle_reasons(smi_module):
    instance = smi_module.nvidia_smi.getInstance()
    xml = instance.XmlDeviceQuery("clocks_throttle_reasons.gpu_idle")

    expected_idle = (
        "<clocks_throttle_reason_gpu_idle>Active</clocks_throttle_reason_gpu_idle>"
    )
    assert expected_idle in xml
    assert "<clocks_throttle_reason_none>N/A</clocks_throttle_reason_none>" in xml
