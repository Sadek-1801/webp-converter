"""Convert images to WebP using cwebp."""

try:
    from importlib.metadata import version, PackageNotFoundError
    __version__ = version("webp-converter-cli")
except PackageNotFoundError:
    __version__ = "unknown"
