"""Tests for the OS name, VM detection and file hash helpers."""

# cspell:ignore Opti

from __future__ import annotations

import hashlib
import subprocess
import sys
from typing import TYPE_CHECKING, Self
from unittest.mock import patch

import pytest
from comic_utils import sys_utils

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


def test_the_hash_is_the_files_sha256(tmp_path: Path) -> None:
    file = tmp_path / "page.jpg"
    file.write_bytes(b"\x00\x01barks")
    assert sys_utils.get_hash_str(file) == hashlib.sha256(b"\x00\x01barks").hexdigest()


class TestGetOsName:
    @pytest.mark.parametrize(
        ("system", "name"),
        [("Windows", "Windows"), ("Darwin", "macOS"), ("SunOS", "Unknown")],
    )
    def test_each_system_by_its_usual_name(self, system: str, name: str) -> None:
        with patch.object(sys_utils.platform, "system", return_value=system):
            assert sys_utils.get_os_name() == name

    def test_linux_is_named_by_its_distribution(self) -> None:
        with (
            patch.object(sys_utils.platform, "system", return_value="Linux"),
            patch.object(sys_utils.distro, "name", return_value=" Ubuntu 26.04 LTS "),
        ):
            assert sys_utils.get_os_name() == "Ubuntu 26.04 LTS"

    def test_a_linux_with_no_distribution_name_is_linux(self) -> None:
        with (
            patch.object(sys_utils.platform, "system", return_value="Linux"),
            patch.object(sys_utils.distro, "name", return_value=""),
        ):
            assert sys_utils.get_os_name() == "Linux"


# Every hypervisor each check knows, written here so that dropping one fails a test.
VM_SIGNATURES = [
    "vmware",
    "virtualbox",
    "qemu",
    "kvm",
    "microsoft corporation",
    "xen",
    "parallels",
    "bhyve",
    "innotek",
    "virtio",
]
# On Windows the maker "Microsoft Corporation" is no sign of one, and a product is.
WINDOWS_VM_SIGNATURES = [
    *[signature for signature in VM_SIGNATURES if signature != "microsoft corporation"],
    "virtual machine",
]


def _detect_virt(returncode: int) -> subprocess.CompletedProcess[bytes]:
    return subprocess.CompletedProcess(args=[], returncode=returncode)


class TestIsVirtualMachineOnLinux:
    @pytest.fixture(autouse=True)
    def linux(self) -> Iterator[None]:
        with patch.object(sys_utils.platform, "system", return_value="Linux"):
            yield

    def test_systemd_detect_virt_answers_by_exit_status(self) -> None:
        """--quiet prints nothing either way: a VM was once read as not one."""
        with patch.object(sys_utils.subprocess, "run", return_value=_detect_virt(0)) as run:
            assert sys_utils.is_virtual_machine() is True
        # --vm leaves containers out: without it a container would count as a VM.
        assert run.call_args.args[0] == ["systemd-detect-virt", "--vm", "--quiet"]
        with patch.object(sys_utils.subprocess, "run", return_value=_detect_virt(1)):
            assert sys_utils.is_virtual_machine() is False

    @pytest.mark.parametrize(
        ("product", "vm"),
        [
            *[(f"{signature.title()} Machine\n", True) for signature in VM_SIGNATURES],
            ("Precision 7865 Tower\n", False),
        ],
    )
    def test_without_systemd_the_dmi_strings_decide(
        self, tmp_path: Path, product: str, vm: bool
    ) -> None:
        (tmp_path / "product_name").write_text(product, encoding="utf-8")
        # The file that cannot be read comes first: it is passed over, not the end.
        dmi_files = (tmp_path / "missing", tmp_path / "product_name")
        with (
            patch.object(sys_utils.subprocess, "run", side_effect=FileNotFoundError),
            patch.object(sys_utils, "DMI_FILES", dmi_files),
        ):
            assert sys_utils.is_virtual_machine() is vm


class TestIsVirtualMachineOnWindows:
    @pytest.fixture(autouse=True)
    def windows(self) -> Iterator[None]:
        with patch.object(sys_utils.platform, "system", return_value="Windows"):
            yield

    @pytest.mark.parametrize(
        ("names", "vm"),
        [
            *[([f"{signature.title()} Thing"], True) for signature in WINDOWS_VM_SIGNATURES],
            # As read on the machines themselves, 2026-12-05.
            (
                ["VirtualBox", "innotek GmbH", "VirtualBox", "innotek GmbH", "Oracle Corporation"],
                True,
            ),
            (["OptiPlex 7050", "Dell Inc.", "Dell Inc."], False),
            # What Hyper-V calls a guest, and the same maker's own hardware.
            (["Virtual Machine", "Microsoft Corporation", "Microsoft Corporation"], True),
            (["Surface Laptop 5", "Microsoft Corporation", "Microsoft Corporation"], False),
            ([], False),
        ],
    )
    def test_the_names_from_the_firmware_decide(self, names: list[str], vm: bool) -> None:
        with patch.object(sys_utils, "windows_firmware_names", return_value=names):
            assert sys_utils.is_virtual_machine() is vm

    def test_no_command_is_run_to_find_out(self) -> None:
        """The systeminfo command took four seconds, at every boot of the app."""
        with (
            patch.object(sys_utils, "windows_firmware_names", return_value=["VirtualBox"]),
            patch.object(sys_utils.subprocess, "run") as run,
            patch.object(sys_utils.subprocess, "check_output") as check_output,
        ):
            sys_utils.is_virtual_machine()

        run.assert_not_called()
        check_output.assert_not_called()


class _Key(dict[str, str]):
    """An opened registry key: its values by name, closed by leaving its ``with``."""

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_exc: object) -> None:
        return None


class _Registry:
    """A stand-in for ``winreg``: the keys given, each with the values it has."""

    HKEY_LOCAL_MACHINE = "the machine's keys"

    def __init__(self, keys: dict[str, dict[str, str]]) -> None:
        self._keys = keys

    def OpenKey(self, root: str, path: str) -> _Key:  # noqa: N802
        assert root == self.HKEY_LOCAL_MACHINE
        if path not in self._keys:
            raise FileNotFoundError(path)  # as winreg does: at the call, not in the with
        return _Key(self._keys[path])

    @staticmethod
    def QueryValueEx(key: _Key, name: str) -> tuple[str, int]:  # noqa: N802
        if name not in key:
            raise FileNotFoundError(name)
        return key[name], 1


class TestWindowsFirmwareNames:
    def test_each_key_is_read_for_the_names_it_has(self) -> None:
        """A VirtualBox guest's BIOS key is empty, and another has no board's maker."""
        system_information, hardware_config, bios = sys_utils.WINDOWS_FIRMWARE_KEYS
        registry = _Registry(
            {
                system_information: {
                    "SystemManufacturer": "innotek GmbH",
                    "SystemProductName": "VirtualBox",
                    "BIOSVersion": "VirtualBox",
                },
                hardware_config: {"BaseBoardManufacturer": "Oracle Corporation"},
                bios: {},
            }
        )
        with (
            patch.object(sys_utils.sys, "platform", "win32"),
            patch.dict(sys.modules, {"winreg": registry}),
        ):
            names = sys_utils.windows_firmware_names()

        assert names == ["VirtualBox", "innotek GmbH", "Oracle Corporation"]

    def test_a_key_this_windows_does_not_have_is_passed_over(self) -> None:
        *_others, bios = sys_utils.WINDOWS_FIRMWARE_KEYS
        registry = _Registry({bios: {"SystemProductName": "OptiPlex 7050"}})
        with (
            patch.object(sys_utils.sys, "platform", "win32"),
            patch.dict(sys.modules, {"winreg": registry}),
        ):
            assert sys_utils.windows_firmware_names() == ["OptiPlex 7050"]

    def test_there_are_none_where_there_is_no_registry(self) -> None:
        with patch.object(sys_utils.sys, "platform", "linux"):
            assert sys_utils.windows_firmware_names() == []


class TestIsVirtualMachineElsewhere:
    @pytest.mark.parametrize(
        ("output", "vm"),
        [
            ("machdep.cpu.brand_string: VMware Virtual Platform", True),
            ("machdep.cpu.brand_string: VirtualBox", True),
            ("machdep.cpu.brand_string: Apple M2", False),
        ],
    )
    def test_a_macs_processor_names_the_hypervisor(self, output: str, vm: bool) -> None:
        with (
            patch.object(sys_utils.platform, "system", return_value="Darwin"),
            patch.object(sys_utils.subprocess, "check_output", return_value=output),
        ):
            assert sys_utils.is_virtual_machine() is vm

    def test_a_mac_that_cannot_be_asked_is_not_a_vm(self) -> None:
        with (
            patch.object(sys_utils.platform, "system", return_value="Darwin"),
            patch.object(sys_utils.subprocess, "check_output", side_effect=OSError),
        ):
            assert sys_utils.is_virtual_machine() is False

    def test_an_unknown_system_is_not_a_vm(self) -> None:
        with patch.object(sys_utils.platform, "system", return_value="SunOS"):
            assert sys_utils.is_virtual_machine() is False
