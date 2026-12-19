"""上传工具文件树/删除边界。"""

from __future__ import annotations

from app.utils.upload_util import UploadUtil
import pytest


def test_get_file_tree(tmp_path) -> None:
    (tmp_path / "a.txt").write_text("x")
    sub = tmp_path / "sub"; sub.mkdir(); (sub / "b.txt").write_text("y")
    tree = UploadUtil.get_file_tree(str(tmp_path))
    assert tree
    names = [n["name"] for n in tree]
    assert "a.txt" in names and "sub" in names


def test_delete_file(tmp_path) -> None:
    p = tmp_path / "x.txt"; p.write_text("x")
    assert UploadUtil.delete_file(p) is True
    assert UploadUtil.delete_file(p) is True

async def test_upload_file_success(tmp_path, monkeypatch) -> None:
    from io import BytesIO
    from fastapi import UploadFile
    from app.utils.upload_util import UploadUtil
    monkeypatch.setattr("app.utils.upload_util.settings.UPLOAD_FILE_PATH", tmp_path)
    monkeypatch.setattr(UploadUtil, "validate_file_content_type", staticmethod(lambda *a: True))
    name, path, url = await UploadUtil.upload_file(UploadFile(filename="a.png", file=BytesIO(b"png")), "http://x", upload_type="file")
    assert name and path.exists() and path.read_text() == "png" and url.startswith("http://x")


async def test_upload_file_resource_path(tmp_path, monkeypatch) -> None:
    from io import BytesIO
    from fastapi import UploadFile
    from app.utils.upload_util import UploadUtil
    monkeypatch.setattr("app.utils.upload_util.settings.UPLOAD_FILE_PATH", tmp_path)
    monkeypatch.setattr(UploadUtil, "validate_file_content_type", staticmethod(lambda *a: True))
    name, path, _ = await UploadUtil.upload_file(UploadFile(filename="b.png", file=BytesIO(b"png")), "http://x", upload_type="resource", target_path="docs")
    assert "resource" in str(path) and "docs" in str(path)


async def test_upload_file_rejects(tmp_path, monkeypatch) -> None:
    from io import BytesIO
    from fastapi import UploadFile
    from app.core.exceptions import CustomException
    from app.utils.upload_util import UploadUtil
    monkeypatch.setattr("app.utils.upload_util.settings.UPLOAD_FILE_PATH", tmp_path)
    with pytest.raises(CustomException):
        await UploadUtil.upload_file(UploadFile(filename="../x.txt", file=BytesIO(b"x")), "http://x")
    with pytest.raises(CustomException):
        await UploadUtil.upload_file(UploadFile(filename="", file=BytesIO(b"x")), "http://x")


def test_upload_validators() -> None:
    from types import SimpleNamespace
    from app.core.exceptions import CustomException
    assert UploadUtil.get_extension_from_filename("a.PNG") == ".png"
    assert UploadUtil.is_dangerous_extension(".exe") is True
    assert UploadUtil.check_path_traversal("a.txt") is True
    assert UploadUtil.check_path_traversal("../a.txt") is False
    assert UploadUtil.sanitize_filename("a b.txt")
    assert UploadUtil.check_file_size(SimpleNamespace(size=1)) is True
    with pytest.raises(CustomException):
        UploadUtil.validate_file_extension(".exe")


def test_content_type_mismatch() -> None:
    from app.core.exceptions import CustomException

    png = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    with pytest.raises(CustomException, match="不匹配"):
        UploadUtil.validate_file_content_type(png, ".jpg")
    assert UploadUtil.validate_file_content_type(png, ".png") is True


def test_content_type_allows_jpeg_alias() -> None:
    jpeg = b"\xff\xd8\xff" + b"0" * 32
    assert UploadUtil.validate_file_content_type(jpeg, ".jpeg") is True
    assert UploadUtil.validate_file_content_type(jpeg, ".jpg") is True


def test_content_type_allows_ole_xls() -> None:
    ole = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"0" * 32
    assert UploadUtil.validate_file_content_type(ole, ".xls") is True


def test_svg_upload_rejected() -> None:
    from app.core.exceptions import CustomException

    with pytest.raises(CustomException):
        UploadUtil.validate_file_extension(".svg")
