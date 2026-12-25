"""Wheel RECORD verification, scope admission and local import witness contract."""

import base64
import csv
import hashlib
import io
import zipfile

import pytest

from quantai.research.package_witness import verify_wheel


def create_wheel(tmp_path, *, corrupt=False, extra=None, duplicate=False):
    files = {"quantai/__init__.py": b"__version__ = '0.0.1'\n",
             "quantai-0.0.1.dist-info/METADATA": b"Metadata-Version: 2.4\nName: quantai\nVersion: 0.0.1\nRequires-Python: >=3.12\n",
             "quantai-0.0.1.dist-info/WHEEL": b"Wheel-Version: 1.0\n"}
    if extra:
        files[extra] = b"fixture"
    records = []
    for path, data in files.items():
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        records.append((path, "sha256="+digest, str(len(data))))
    record_name = "quantai-0.0.1.dist-info/RECORD"
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerows([*records, (record_name, "", "")])
    if corrupt:
        files["quantai/__init__.py"] += b"# changed"
    p = tmp_path / "quantai-0.0.1-py3-none-any.whl"
    with zipfile.ZipFile(p, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
        z.writestr(record_name, stream.getvalue())
        if duplicate:
            with pytest.warns(UserWarning, match="Duplicate"):
                z.writestr("quantai/__init__.py", b"duplicate")
    return p


def test_package_witness_valid(tmp_path):
    result = verify_wheel(create_wheel(tmp_path))
    assert result["record_verified"]
    assert result["python_modules"] == 1 and result["package_name"] == "quantai"


def test_package_record_tamper(tmp_path):
    with pytest.raises(ValueError, match="RECORD hash"):
        verify_wheel(create_wheel(tmp_path, corrupt=True))


@pytest.mark.parametrize("path", ["../escape", "data/raw/private.csv", "quantai/token.json"])
def test_package_scope_rejects_unexpected(tmp_path, path):
    with pytest.raises(ValueError, match="unexpected file"):
        verify_wheel(create_wheel(tmp_path, extra=path))


def test_duplicate_entry_rejected(tmp_path):
    with pytest.raises(ValueError, match="unsafe wheel entry"):
        verify_wheel(create_wheel(tmp_path, duplicate=True))


def test_ordinary_distinfo_license_allowlist(tmp_path):
    assert verify_wheel(create_wheel(tmp_path, extra="quantai-0.0.1.dist-info/licenses/LICENSE"))["record_verified"]
