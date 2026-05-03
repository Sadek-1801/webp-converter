# webp-converter-cli

Interactive CLI to convert images to WebP using [cwebp](https://developers.google.com/speed/webp/docs/cwebp).

## Prerequisites

`cwebp` must be installed and available on your PATH.

```sh
# Ubuntu/Debian
sudo apt install webp

# macOS
brew install webp

# Arch
sudo pacman -S libwebp
```

## Install

```sh
pip install webp-converter-cli
```

## Usage

```sh
# Convert a single file
webp-converter image.png

# Convert all images in a folder
webp-converter /path/to/folder

# Recursively convert all images in nested folders
webp-converter -r /path/to/folder

# Overwrite existing .webp files without prompting
webp-converter --overwrite /path/to/folder

# Skip files that already have .webp output
webp-converter --no-overwrite /path/to/folder

# Show version
webp-converter --version
```

The tool lists the files found, then interactively prompts you for cwebp options (quality, preset, lossless, resize, crop, multi-threading, sharpness, metadata, and more). Press Enter to skip any option and use the cwebp default.

### Supported input formats

PNG, JPEG, TIFF, PNM (PGM, PPM, PAM), WebP

## Development

```sh
pip install -e ".[dev]"
pytest -v
```

## License

MIT
