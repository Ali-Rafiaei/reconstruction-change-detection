from importlib.metadata import version

import rcd


def test_package_is_installed():
    assert rcd.__doc__
    assert version("rcd")
