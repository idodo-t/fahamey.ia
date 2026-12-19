# Python Course — Chapter 2: Loops

## range and indices
<!-- concepts: OFF_BY_ONE -->
The indices of an n-item list run from 0 to n-1. `range(n)` yields 0, 1, …, n-1: the end bound is excluded. `range(1, n + 1)` yields 1, …, n. To walk a list prefer `for x in items:`, which avoids any bound error.

## While loops and bounds
<!-- concepts: OFF_BY_ONE -->
With `while i < len(items):` the last value of `i` is `len(items) - 1`. With `<=`, `i` reaches `len(items)` and `items[i]` raises an `IndexError`. The last item is `items[-1]`, never `items[len(items)]`. Always test the empty list.

## Do not modify a list while looping over it
<!-- concepts: MOD_ITER -->
The `for` loop advances with an internal counter. If you remove an item during the walk, the following ones shift left and one is skipped. Solutions: iterate over a copy (`for x in items[:]`) or build a new list with a comprehension: `[x for x in items if x != 2]`.
