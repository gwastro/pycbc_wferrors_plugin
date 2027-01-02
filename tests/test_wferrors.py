"""Tests for the ``wferrors`` and ``wferrors_2p`` approximants (needs the package installed, for the entry points)."""

import subprocess
import sys
import unittest

import numpy as np
from pycbc.waveform import get_fd_waveform, phase_from_frequencyseries

from pycbc_wferrors import make_tapered_spline


PARAMETERS = dict(
    mass1=30.0, mass2=30.0, spin1z=0.3, spin2z=-0.2, distance=400.0, inclination=0.3,
    delta_f=0.25, f_lower=20.0, f_final=1024.0, baseline_approximant="IMRPhenomXAS",
)


def _waveform(approximant, **kwargs):
    hp, hc = get_fd_waveform(approximant=approximant, **(PARAMETERS | kwargs))
    return hp.numpy(), hc.numpy()


class TestWFErrors(unittest.TestCase):
    def setUp(self):
        hp0, hc0 = get_fd_waveform(approximant=PARAMETERS["baseline_approximant"], **PARAMETERS)
        self.hp0, self.hc0 = hp0.numpy(), hc0.numpy()
        self.freqs = hp0.sample_frequencies.numpy()
        self.phase0 = phase_from_frequencyseries(hp0, remove_start_phase=False).numpy()

    def _assert_close(self, h, expected):
        # atol=0 since strains are ~1e-22, far below the default atol
        np.testing.assert_allclose(h, expected, atol=0, rtol=1e-10)

    def test_no_error(self):
        """Make sure zero errors give back the baseline waveform."""
        for error_in_phase in ("absolute", "relative"):
            with self.subTest(error_in_phase=error_in_phase):
                hp, hc = _waveform(
                    "wferrors", modification_type="constant_shift", error_in_phase=error_in_phase,
                    delta_amplitude=0.0, delta_phase=0.0,
                )
                self._assert_close(hp, self.hp0)
                self._assert_close(hc, self.hc0)

    def test_constant_shift(self):
        """Make sure constant absolute and relative errors are applied to both polarizations."""
        hp, hc = _waveform(
            "wferrors", modification_type="constant_shift", error_in_phase="absolute",
            delta_amplitude=0.1, delta_phase=0.5,
        )
        self._assert_close(hp, self.hp0 * 1.1 * np.exp(0.5j))
        self._assert_close(hc, self.hc0 * 1.1 * np.exp(0.5j))

        hp, _ = _waveform(
            "wferrors", modification_type="constant_shift", error_in_phase="relative",
            delta_amplitude=0.1, delta_phase=0.01,
        )
        self._assert_close(hp, self.hp0 * 1.1 * np.exp(0.01j * self.phase0))

    def test_two_polarizations(self):
        """Make sure ``wferrors_2p`` only modifies the polarization the errors are given for."""
        deltas = dict(delta_amplitude_plus=0.1, delta_phase_plus=0.5, delta_amplitude_cross=0.0, delta_phase_cross=0.0)
        hp, hc = _waveform("wferrors_2p", modification_type="constant_shift", error_in_phase="absolute", **deltas)
        self._assert_close(hp, self.hp0 * 1.1 * np.exp(0.5j))
        self._assert_close(hc, self.hc0)

    def test_cubic_spline_nodes(self):
        """Make sure node errors follow the tapered spline through log-spaced nodes."""
        n = 4
        nodes = {f"wferror_{q}_{i}": 0.05 * (-1) ** i for q in ("amplitude", "phase") for i in range(n)}
        hp, _ = _waveform(
            "wferrors", modification_type="cubic_spline_nodes", error_in_phase="absolute",
            n_nodes_wferror=n, f_high_wferror=512.0, **nodes,
        )
        x = np.logspace(np.log10(20.0), np.log10(512.0), n)
        y = [0.05 * (-1) ** i for i in range(n)]
        spline = make_tapered_spline(x, y)(self.freqs)
        self._assert_close(hp, self.hp0 * (1 + spline) * np.exp(1j * spline))

    def test_cubic_spline_from_config(self):
        """Make sure ``cubic_spline`` works with nodes given as strings (as ``static_params`` from a config file)."""
        nodal_points, delta_amplitude, delta_phase = ["20", "100", "500"], ["0.1", "-0.1", "0.05"], ["0.2", "0.0", "-0.2"]
        hp, _ = _waveform(
            "wferrors", modification_type="cubic_spline", error_in_phase="absolute",
            nodal_points=nodal_points, delta_amplitude=delta_amplitude, delta_phase=delta_phase,
        )
        amplitude = make_tapered_spline([20, 100, 500], [0.1, -0.1, 0.05])(self.freqs)
        phase = make_tapered_spline([20, 100, 500], [0.2, 0.0, -0.2])(self.freqs)
        self._assert_close(hp, self.hp0 * (1 + amplitude) * np.exp(1j * phase))

    def test_tapered_spline(self):
        """Make sure the spline goes through the nodes and is zero 5% of the node span outside of them."""
        x, y = [100.0, 150.0, 200.0, 300.0], [0.1, -0.2, 0.3, 0.1]
        spline = make_tapered_spline(x, y)
        np.testing.assert_allclose(spline(np.array(x)), y)
        np.testing.assert_array_equal(spline(np.array([0.0, 89.9, 310.1, 1000.0])), 0.0)
        self.assertNotEqual(spline(95.0), 0.0)

    def test_import_order(self):
        """Make sure importing the package before ``pycbc.waveform`` does not cause a circular import."""
        for code in ("import pycbc_wferrors", "import pycbc.waveform; import pycbc_wferrors"):
            with self.subTest(code=code):
                subprocess.run([sys.executable, "-c", code], check=True)


if __name__ == "__main__":
    unittest.main()
