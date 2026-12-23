"""Loaded by the sandbox's Python at start (on its PYTHONPATH). The WebAssembly
build has no zlib, so zip files (an .xlsx) are written uncompressed here; ai-os
compresses them again when it takes the file."""

import zipfile

if zipfile.zlib is None:  # type: ignore[attr-defined]
    _init = zipfile.ZipFile.__init__
    _writestr = zipfile.ZipFile.writestr
    _open = zipfile.ZipFile.open

    def _stored_init(self, file, mode="r", compression=zipfile.ZIP_STORED, *args, **kwargs):  # type: ignore[no-untyped-def]
        _init(self, file, mode, zipfile.ZIP_STORED, *args, **kwargs)

    def _stored_writestr(self, zinfo_or_arcname, data, compress_type=None, compresslevel=None):  # type: ignore[no-untyped-def]
        if isinstance(zinfo_or_arcname, zipfile.ZipInfo):
            zinfo_or_arcname.compress_type = zipfile.ZIP_STORED
        return _writestr(self, zinfo_or_arcname, data, zipfile.ZIP_STORED)

    def _stored_open(self, name, mode="r", pwd=None, *, force_zip64=False):  # type: ignore[no-untyped-def]
        if mode == "w" and isinstance(name, zipfile.ZipInfo):
            name.compress_type = zipfile.ZIP_STORED
        return _open(self, name, mode, pwd, force_zip64=force_zip64)

    zipfile.ZipFile.__init__ = _stored_init  # type: ignore[method-assign]
    zipfile.ZipFile.writestr = _stored_writestr  # type: ignore[method-assign]
    zipfile.ZipFile.open = _stored_open  # type: ignore[method-assign]
