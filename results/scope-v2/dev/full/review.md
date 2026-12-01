# Python change review

Base commit: 9766185ce243edae97e125d7722de75b1ecb234b
Head commit: 89328d6a620ef31f71ccfd15f7a29551c1b5ce26
Reporting mode: full
Coverage: partial

## Findings

### PY-SHELL-001

    "demo file.py" line 2 at 89328d6a620ef31f71ccfd15f7a29551c1b5ce26
    anchor 2-2, start column 14, changed=False

This subprocess call explicitly enables shell parsing. Its arguments may be interpreted as shell syntax.

Check whether shell features are needed. Prefer an argument list with shell=False.

### PY-SHELL-001

    "demo file.py" line 6 at 89328d6a620ef31f71ccfd15f7a29551c1b5ce26
    anchor 6-6, start column 5, changed=True

This subprocess call explicitly enables shell parsing. Its arguments may be interpreted as shell syntax.

Check whether shell features are needed. Prefer an argument list with shell=False.

### PY-YAML-001

    "loader.py" line 2 at 89328d6a620ef31f71ccfd15f7a29551c1b5ce26
    anchor 2-2, start column 1, changed=True

This call selects PyYAML's unsafe loader, which can construct Python objects.

Use yaml.safe_load for ordinary YAML data and validate the expected structure.


## Coverage

4 analyzed, 1 skipped, 1 error

    "demo file.py" [M] analyzed  759dd393defd295a738e48d301b5f8cb3e742a46
    "invalid.py" [A] error  invalid Python source or encoding
    "loader.py" [A] analyzed  32d520a6b697b6625018bd4fd612ed6fe0846ff0
    "notes.txt" [A] skipped  unsupported extension
    "safe.py" [A] analyzed  60bb37ecce3c4fce164d7875d7d50185df3d7cbe
    "shadow.py" [A] analyzed  058b5a92418648df7248252fde2b88eff6815a3f
