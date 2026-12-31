"""PyCBC waveform plugin for waveform errors in amplitude and phase."""

# PyCBC loads its waveform plugins (i.e. our entry points) on import of
# pycbc.waveform. Doing that before importing wferrors avoids a circular
# import when this package is imported before pycbc.waveform.
import pycbc.waveform  # noqa: F401

from .wferrors import (
    make_tapered_spline,
    WFModifierFD,
    amplitude_phase_modification_fd,
    amplitude_phase_modification_both_polarization_fd,
    get_fd_waveform_from_td,
)

try:
    from ._version import version as __version__
except ModuleNotFoundError:
    __version__ = "0.0.0"
