from __future__ import print_function

import sys
import os
import os.path as path
import shlex
import sysconfig

from setuptools import Extension, setup
import numpy as np


def _find_args(pat, env):
    try:
        val = os.environ[env].split(os.pathsep)
    except KeyError:
        val = []
    try:
        k = sys.argv.index(pat)
        val.extend(sys.argv[k + 1].split(os.pathsep))
        del sys.argv[k]
        del sys.argv[k]
    except ValueError:
        pass
    return val


# A Debian based linux distribution might be using libhdf4 (contains netcdf
# routines) or libhdf4-alt (does not contain netcdf routines). This function
# tries to detect if the alt version should be used.
def _use_hdf4alt(libdirs):
    if not sys.platform.startswith("linux"):
        return False
    libdirs.extend(os.environ.get("LD_LIBRARY_PATH", "").split(os.pathsep))
    libdirs.append("/usr/lib/%s" % sysconfig.get_config_var('MULTIARCH'))
    libdirs.append("/usr/lib")
    libdirs.append("/usr/local/lib")
    libdirs.append("/lib")
    for d in libdirs:
        if os.path.exists(os.path.join(d, "libdfalt.so")) and os.path.exists(
            os.path.join(d, "libmfhdfalt.so")
        ):
            return True
    return False


include_dirs = _find_args("-i", "INCLUDE_DIRS")
library_dirs = _find_args("-l", "LIBRARY_DIRS")
szip_installed = "SZIP" in os.environ
compress = "NO_COMPRESS" not in os.environ
extra_link_args = None
if "LINK_ARGS" in os.environ:
    extra_link_args = shlex.split(os.environ["LINK_ARGS"])


msg = (
    "Cannot proceed without the HDF4 library.  Please "
    "export INCLUDE_DIRS and LIBRARY_DIRS as explained"
    "in the INSTALL file."
)

for p in include_dirs + library_dirs:
    if not path.exists(p):
        print("\n******\n%s not found\n******\n\n" % p)
        raise RuntimeError(msg)

def _has_lib(name, libdirs, exts=(".so", ".dylib", ".a", ".lib")):
    for d in libdirs:
        for ext in exts:
            f = name + ext if ext == ".lib" else "lib" + name + ext
            if path.exists(path.join(d, f)):
                return True
    return False


# The HDF4 core library is libdf in autotools builds and libhdf in
# CMake builds; HDF4 4.3 and later also have no separate xdr library.
# Use what is installed, looking in LIBRARY_DIRS first.  Prefer libhdf:
# a directory with both has had a CMake install over an older one.
def _hdf4_core_lib(libdirs, default):
    dirs = libdirs + ["/usr/local/lib", "/opt/homebrew/lib", "/usr/lib64", "/usr/lib"]
    for d in dirs:
        for name in ("hdf", "df"):
            if _has_lib(name, [d]):
                return name
    return default


def _same_dirs(given, found):
    return not given or set(map(path.realpath, given)) & set(map(path.realpath, found))


# CMake builds of HDF4 4.3 and later install hdf.pc; older versions
# do not.  Use it only if it describes the INCLUDE_DIRS and
# LIBRARY_DIRS installation, so headers and libraries match.
def _pkgconfig_hdf4(incdirs, libdirs):
    try:
        import pkgconfig
        if not pkgconfig.exists("hdf"):
            return None
        flags = pkgconfig.parse("hdf")
    except Exception:  # no pkgconfig module or no pkg-config program
        return None
    if _same_dirs(incdirs, flags["include_dirs"]) and _same_dirs(libdirs, flags["library_dirs"]):
        return flags
    return None


hdf4_pc = _pkgconfig_hdf4(include_dirs, library_dirs)
if hdf4_pc:
    # 4.4's hdf.pc lists -lhdf before -lmfhdf (wrong for static linking),
    # and a static-only build lists neither outside Libs.private.
    libraries = sorted(hdf4_pc["libraries"], key=lambda lib: lib != "mfhdf")
    if "mfhdf" not in libraries:
        libraries = ["mfhdf", "hdf"]
    include_dirs = include_dirs or list(hdf4_pc["include_dirs"])
    library_dirs = library_dirs or list(hdf4_pc["library_dirs"])
elif sys.platform == "win32":
    libraries = ["mfhdf", "hdf"]
    if not library_dirs or _has_lib("xdr", library_dirs):
        libraries.append("xdr")
elif _use_hdf4alt(library_dirs):
    libraries = ["mfhdfalt", "dfalt"]
else:
    libraries = ["mfhdf", _hdf4_core_lib(library_dirs, "df")]

if sys.platform.startswith("linux"):
    # libhdf4 header files on most linux distributations
    # (e.g. Debian/Ubuntu, CentOS) are stored in /usr/include/hdf
    d = "/usr/include/hdf/"
    if not include_dirs and os.path.exists(d):
        include_dirs.append(d)

# Name HDF4's own dependencies unless pkg-config found shared libraries,
# which carry them.  (4.4's hdf.pc Libs.private is unusable.)
link_deps = not (hdf4_pc and (sys.platform == "win32" or
                              _has_lib("mfhdf", library_dirs, (".so", ".dylib"))))
if szip_installed:
    extra_compile_args = []
    if link_deps:
        libraries += ["szlib"] if sys.platform == "win32" else ["sz"]
else:
    extra_compile_args = ["-DNOSZIP"]
if link_deps:
    libraries += ["jpeg", "zlib"] if sys.platform == "win32" else ["jpeg", "z"]
if sys.platform == "win32":
    libraries += ["ws2_32"]

if not compress:
    extra_compile_args += ["-DNOCOMPRESS"]


setup(
    ext_modules=[
        Extension(
            name="pyhdf._hdfext",
            sources=["pyhdf/hdfext_wrap.c"],
            include_dirs=[np.get_include()] + include_dirs,
            extra_compile_args=extra_compile_args,
            library_dirs=library_dirs,
            extra_link_args=extra_link_args,
            libraries=libraries,
        ),
    ],
)
