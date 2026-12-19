# Python Course — Chapter 3: Functions and variable scope

## Local and global variables
<!-- concepts: SCOPE -->
A variable created inside a function is local: it disappears when the call ends. As soon as a function assigns a name (`x = ...` or `x += ...`), Python treats it as local throughout the function; reading the global before that raises `UnboundLocalError`. Good practice: pass values as parameters and return the result. The `global` keyword exists but complicates programs.

## return and print
<!-- concepts: RET_PRINT -->
`print` displays on screen, for a human. `return` gives a value back to the calling code. A function without `return` gives back `None`: `square(4) + 1` fails if `square` only prints. Separate computing (return) from displaying (print outside).

## Default arguments
<!-- concepts: MUT_DEFAULT -->
A parameter's default value is evaluated once, when the function is defined. With `def f(x, l=[])` the same list is shared by every call. Write `def f(x, l=None):` then `if l is None: l = []` in the body.
