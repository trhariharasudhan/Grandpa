"""Typed Windows desktop services: applications, windows, files, power, input.

Intentionally exports nothing. Callers import the concrete module they need
(``grandpa.actions.desktop.control.windows``, ``grandpa.actions.desktop.kernel.risk``, and so
on) and nothing in the tree imports ``grandpa.actions.desktop`` itself, so re-exporting
here would only add import weight -- and ``pc_control`` <-> ``desktop`` is
already the heaviest import cycle in the package.
"""
