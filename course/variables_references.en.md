# Python Course — Chapter 1: Variables and references

## A variable is a label
<!-- concepts: REF_COPY -->
In Python a variable is not a box holding a value: it is a label attached to an object in memory. Writing `b = a` attaches a second label to the same object. For lists, dictionaries and sets (mutable objects), changing the object through `b` changes it for `a` too.

## Copying a list
<!-- concepts: REF_COPY -->
To get an independent object, copy it: `b = a.copy()`, `b = list(a)` or `b = a[:]`. These are shallow copies: inner lists stay shared. For a list of lists use `copy.deepcopy(a)`. Beware of grids: `[[0] * 3] * 3` repeats the same row three times; write `[[0] * 3 for _ in range(3)]`.

## Assignment and equality
<!-- concepts: ASSIGN_EQ -->
The `=` sign stores a value under a name (assignment). The `==` operator asks a question and returns `True` or `False`. In an `if` or `while`, always write `==`. A lone `x == 5` compares but changes nothing.

## The keyboard only gives text
<!-- concepts: TYPE_INPUT -->
`input()` always returns a string. To compute or compare numbers, convert: `n = int(input("n? "))`. Without conversion `'2' + '3'` is `'23'` and `'5' + 1` raises a `TypeError`.

## is or ==?
<!-- concepts: IS_EQ -->
`==` compares values, `is` compares identities (the same object in memory). Write `if word == "yes"`. Keep `is` for `None`: `if x is None`. Two equal lists can be two distinct objects.

## In-place methods and immutable strings
<!-- concepts: INPLACE -->
List methods `sort`, `append`, `reverse` change the list and return `None`: `L = L.sort()` destroys the list. To get a new sorted list write `sorted(L)`. Strings are immutable: `s.upper()` returns a new string that you must assign: `s = s.upper()`.
