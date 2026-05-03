from __future__ import annotations

import subprocess
from pathlib import Path
from unittest import mock

import pytest

from webp_converter.cli import (
    CwebpNotFoundError,
    NoFilesFoundError,
    PathNotFoundError,
    UnsupportedFileError,
    check_cwebp,
    collect_files,
    convert_file,
    prompt_options,
)


# --- fixtures ---

@pytest.fixture
def sample_dir(tmp_path):
    (tmp_path / "photo.jpg").write_bytes(b"\xff\xd8fake")
    (tmp_path / "image.png").write_bytes(b"\x89PNGfake")
    (tmp_path / "readme.txt").write_text("not an image")
    sub = tmp_path / "nested"
    sub.mkdir()
    (sub / "deep.png").write_bytes(b"\x89PNGfake")
    return tmp_path


@pytest.fixture
def sample_file(tmp_path):
    f = tmp_path / "test.png"
    f.write_bytes(b"\x89PNGfake")
    return f


# --- check_cwebp ---

class TestCheckCwebp:
    def test_found(self):
        with mock.patch("webp_converter.cli.shutil.which", return_value="/usr/bin/cwebp"):
            check_cwebp()

    def test_not_found(self):
        with mock.patch("webp_converter.cli.shutil.which", return_value=None):
            with pytest.raises(CwebpNotFoundError, match="cwebp is not installed"):
                check_cwebp()


# --- collect_files ---

class TestCollectFiles:
    def test_single_supported_file(self, sample_file):
        result = collect_files(sample_file)
        assert result == [sample_file]

    def test_single_unsupported_file(self, tmp_path):
        f = tmp_path / "data.csv"
        f.write_text("a,b,c")
        with pytest.raises(UnsupportedFileError, match=".csv"):
            collect_files(f)

    def test_directory_filters_supported(self, sample_dir):
        result = collect_files(sample_dir)
        names = [f.name for f in result]
        assert "image.png" in names
        assert "photo.jpg" in names
        assert "readme.txt" not in names
        assert "deep.png" not in names  # not recursive

    def test_directory_recursive(self, sample_dir):
        result = collect_files(sample_dir, recursive=True)
        names = [f.name for f in result]
        assert "deep.png" in names
        assert "image.png" in names

    def test_empty_directory(self, tmp_path):
        with pytest.raises(NoFilesFoundError, match="No supported"):
            collect_files(tmp_path)

    def test_nonexistent_path(self, tmp_path):
        with pytest.raises(PathNotFoundError, match="Path not found"):
            collect_files(tmp_path / "nope")

    def test_directory_only_unsupported(self, tmp_path):
        (tmp_path / "notes.txt").write_text("hello")
        with pytest.raises(NoFilesFoundError):
            collect_files(tmp_path)

    def test_sorted_output(self, sample_dir):
        result = collect_files(sample_dir)
        names = [f.name for f in result]
        assert names == sorted(names)


# --- convert_file ---

class TestConvertFile:
    def test_success(self, sample_file):
        with mock.patch("webp_converter.cli.subprocess.run") as mock_run:
            mock_run.return_value = mock.Mock(returncode=0)
            result = convert_file(sample_file, ["-q", "80"], quiet=True)
        assert result == "ok"
        cmd = mock_run.call_args[0][0]
        assert cmd[0] == "cwebp"
        assert "-q" in cmd
        assert str(sample_file) in cmd
        assert cmd[-1] == str(sample_file.with_suffix(".webp"))

    def test_failure(self, sample_file):
        with mock.patch("webp_converter.cli.subprocess.run") as mock_run:
            mock_run.return_value = mock.Mock(returncode=1, stderr="encode error")
            result = convert_file(sample_file, [], quiet=True)
        assert result == "failed"

    def test_cwebp_missing_at_runtime(self, sample_file):
        with mock.patch("webp_converter.cli.subprocess.run", side_effect=FileNotFoundError):
            result = convert_file(sample_file, [], quiet=True)
        assert result == "failed"

    def test_permission_error(self, sample_file):
        with mock.patch("webp_converter.cli.subprocess.run", side_effect=PermissionError):
            result = convert_file(sample_file, [], quiet=True)
        assert result == "failed"

    def test_skip_existing_no_overwrite(self, sample_file):
        output = sample_file.with_suffix(".webp")
        output.write_bytes(b"existing")
        result = convert_file(sample_file, [], overwrite=False, quiet=True)
        assert result == "skipped"

    def test_overwrite_existing(self, sample_file):
        output = sample_file.with_suffix(".webp")
        output.write_bytes(b"existing")
        with mock.patch("webp_converter.cli.subprocess.run") as mock_run:
            mock_run.return_value = mock.Mock(returncode=0)
            result = convert_file(sample_file, [], overwrite=True, quiet=True)
        assert result == "ok"

    def test_prompt_overwrite_yes(self, sample_file):
        output = sample_file.with_suffix(".webp")
        output.write_bytes(b"existing")
        with mock.patch("webp_converter.cli.subprocess.run") as mock_run, \
             mock.patch("builtins.input", return_value="y"):
            mock_run.return_value = mock.Mock(returncode=0)
            result = convert_file(sample_file, [], overwrite=None, quiet=False)
        assert result == "ok"

    def test_prompt_overwrite_no(self, sample_file):
        output = sample_file.with_suffix(".webp")
        output.write_bytes(b"existing")
        with mock.patch("builtins.input", return_value="n"):
            result = convert_file(sample_file, [], overwrite=None, quiet=False)
        assert result == "skipped"

    def test_no_read_permission(self, sample_file):
        with mock.patch("webp_converter.cli.os.access", return_value=False):
            result = convert_file(sample_file, [], quiet=True)
        assert result == "failed"


# --- prompt_options ---

class TestPromptOptions:
    def test_all_defaults_skipped(self):
        with mock.patch("builtins.input", return_value=""):
            opts = prompt_options()
        assert opts == []

    def test_quality_and_lossless(self):
        responses = iter([
            "",        # preset
            "80",      # quality
            "",        # alpha_q
            "y",       # lossless
            "",        # near-lossless
            "",        # z level
            "",        # method
            "",        # resize
            "",        # crop
            "",        # mt
            "",        # sharp_yuv
            "",        # sns
            "",        # f_strength
            "",        # sharpness
            "",        # alpha_filter
            "",        # noalpha
            "",        # hint
            "",        # metadata
            "",        # passes
            "",        # size_target
            "",        # low_mem
            "",        # exact
            "",        # extra
        ])
        with mock.patch("builtins.input", side_effect=responses):
            opts = prompt_options()
        assert "-q" in opts
        assert "80.0" in opts or "80" in opts
        assert "-lossless" in opts

    def test_preset_photo(self):
        responses = iter([
            "photo",   # preset
            "",        # quality
            "",        # alpha_q
            "n",       # lossless
            "",        # method
            "",        # resize
            "",        # crop
            "",        # mt
            "",        # sharp_yuv
            "",        # sns
            "",        # f_strength
            "",        # sharpness
            "",        # alpha_filter
            "",        # noalpha
            "",        # hint
            "",        # metadata
            "",        # passes
            "",        # size_target
            "",        # low_mem
            "",        # exact
            "",        # extra
        ])
        with mock.patch("builtins.input", side_effect=responses):
            opts = prompt_options()
        assert opts == ["-preset", "photo"]


# --- CLI integration ---

class TestCLI:
    def test_version_flag(self):
        result = subprocess.run(
            ["python", "-m", "webp_converter.cli", "--version"],
            capture_output=True, text=True,
        )
        assert result.returncode == 0
        assert "webp-converter" in result.stdout

    def test_help_flag(self):
        result = subprocess.run(
            ["python", "-m", "webp_converter.cli", "--help"],
            capture_output=True, text=True,
        )
        assert result.returncode == 0
        assert "Convert images to WebP" in result.stdout

    def test_nonexistent_path(self):
        result = subprocess.run(
            ["python", "-m", "webp_converter.cli", "/tmp/nonexistent_dir_xyz"],
            capture_output=True, text=True,
        )
        assert result.returncode == 1
        assert "Path not found" in result.stderr or "Error" in result.stderr
