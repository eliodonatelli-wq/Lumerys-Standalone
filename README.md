# LUMERYS Standalone Lab

Experimental standalone deep-sky post-processing application based on the
existing LUMERYS RC12 shared Python engine. This development project
is separate from the Astro Suite Pro and Siril plugins.

## Prototype scope

- Load mono or RGB FITS images without an astronomical host application.
- Preserve the editable node chain and native-resolution floating-point FITS export.
- Load additional FITS reference images and retain Recombine Stars.
- Separate Stars and SyQon are disabled placeholders (Coming Soon).
- Native AI denoise/deconvolution are future work. No external proprietary
  models, astronomical images, credentials, or bundled dependencies are included.

## Developer setup

Use Python 3.12 and create a fresh virtual environment. Install requirements
with `python -m pip install -r requirements.txt`; then launch:

```sh
python standalone_lab.py
# Or provide a FITS file:
python standalone_lab.py /path/to/image.fits
```

The Mac prototype was tested on Apple Silicon. Windows packaging and tests
are outstanding. This is an experimental test build, not a stable release. The shared RC12
numerical code is retained in the private import namespace; only standalone
UI availability and file-host handling have changed.

## License

LUMERYS Standalone is released under the GNU General Public License, version 3
(GPL-3.0-only); see LICENSE. Bundled third-party packages retain their own licenses.
For this experimental release, the corresponding application source and build
workflow are available in this repository. There is no warranty; see the license.
