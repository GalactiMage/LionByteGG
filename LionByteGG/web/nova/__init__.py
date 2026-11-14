"""Nova, the LionByteGG web dashboard, split into one module per area.

app.py imports these modules in order; importing a module registers its routes and hooks.
The order matters (hooks, startup work and background threads run in this order), so add
new modules to the list in app.py rather than importing them from elsewhere.
"""
