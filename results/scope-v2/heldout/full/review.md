# Python change review

Base commit: 96849ca6a157bbdd3195118a58a84187915d498d
Head commit: 9fc7105fd6195044f629ad9dfc9f1e3bc20a8cda
Reporting mode: full
Coverage: partial

## Findings

### PY-YAML-001

    "argument.py" line 2 at 9fc7105fd6195044f629ad9dfc9f1e3bc20a8cda
    anchor 2-2, start column 1, changed=False

This call selects PyYAML's unsafe loader, which can construct Python objects.

Use yaml.safe_load for ordinary YAML data and validate the expected structure.

### PY-YAML-001

    "direct.py" line 3 at 9fc7105fd6195044f629ad9dfc9f1e3bc20a8cda
    anchor 3-3, start column 12, changed=True

This call selects PyYAML's unsafe loader, which can construct Python objects.

Use yaml.safe_load for ordinary YAML data and validate the expected structure.

### PY-SHELL-001

    "lines.py" line 5 at 9fc7105fd6195044f629ad9dfc9f1e3bc20a8cda
    anchor 4-6, start column 5, changed=True

This subprocess call explicitly enables shell parsing. Its arguments may be interpreted as shell syntax.

Check whether shell features are needed. Prefer an argument list with shell=False.

### PY-YAML-001

    "old.py" line 3 at 9fc7105fd6195044f629ad9dfc9f1e3bc20a8cda
    anchor 3-3, start column 1, changed=False

This call selects PyYAML's unsafe loader, which can construct Python objects.

Use yaml.safe_load for ordinary YAML data and validate the expected structure.

### PY-SHELL-001

    "old.py" line 4 at 9fc7105fd6195044f629ad9dfc9f1e3bc20a8cda
    anchor 4-4, start column 23, changed=False

This subprocess call explicitly enables shell parsing. Its arguments may be interpreted as shell syntax.

Check whether shell features are needed. Prefer an argument list with shell=False.

### PY-YAML-001

    "parse.py" line 2 at 9fc7105fd6195044f629ad9dfc9f1e3bc20a8cda
    anchor 2-2, start column 10, changed=True

This call selects PyYAML's unsafe loader, which can construct Python objects.

Use yaml.safe_load for ordinary YAML data and validate the expected structure.

### PY-SHELL-001

    "scope.py" line 2 at 9fc7105fd6195044f629ad9dfc9f1e3bc20a8cda
    anchor 2-2, start column 16, changed=True

This subprocess call explicitly enables shell parsing. Its arguments may be interpreted as shell syntax.

Check whether shell features are needed. Prefer an argument list with shell=False.

### PY-SHELL-001

    "service/client calls.py" line 2 at 9fc7105fd6195044f629ad9dfc9f1e3bc20a8cda
    anchor 2-2, start column 13, changed=True

This subprocess call explicitly enables shell parsing. Its arguments may be interpreted as shell syntax.

Check whether shell features are needed. Prefer an argument list with shell=False.


## Coverage

10 analyzed, 3 skipped, 1 error

    "argument.py" [M] analyzed  ba163a72e15279789819d367c7d7a7c402d4209a
    "broken.py" [A] error  invalid Python source or encoding
    "direct.py" [A] analyzed  35e5421c69d44aa4cebe1d31ab4ef039fe32d608
    "lines.py" [M] analyzed  9746786d0c6153e1598877d2e71b49756be83277
    "new name.py" from "old name.py" [R100] skipped  exact-content rename; no changed head lines
    "notes.md" [A] skipped  unsupported extension
    "old.py" [M] analyzed  1292101b1169d1190a097f6f0d88fe99085fa0c5
    "param.py" [A] analyzed  cf16147201165f07b1de22ad0aab46cfe678f2eb
    "parse.py" [M] analyzed  85034c65be7fb5fcc5a337697eff2f413f4af242
    "rebound.py" [A] analyzed  a8c26a0a8cd04caa6e82a0cb28eed94c2a6b3ccb
    "removed.py" [D] skipped  deleted; no head blob
    "safe.py" [A] analyzed  2685c337040da95e47145913c40dba0435d06607
    "scope.py" [A] analyzed  c7302486fb2a66f0dbcd8f0d643d436007f90c13
    "service/client calls.py" [M] analyzed  700e8694d42a191aa6fcc33e91ef9c2b2865a828
