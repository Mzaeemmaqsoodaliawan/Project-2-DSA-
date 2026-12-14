


class Stack:
    def __init__(self):
        self._items = []     # the bottom of the stack is index 0, the top is the end

    def push(self, item):
        """Put an item on top of the stack."""
        self._items.append(item)

    def pop(self):
        """Remove and return the top item.  Raises IndexError when empty."""
        if self.is_empty():
            raise IndexError("pop from an empty stack")
        return self._items.pop()

    def peek(self):
        """Return the top item WITHOUT removing it (None when empty)."""
        if self.is_empty():
            return None
        return self._items[-1]

    def is_empty(self):
        return len(self._items) == 0

    def size(self):
        return len(self._items)

    def clear(self):
        self._items = []

    def to_list(self):
        """Items from bottom to top (a copy, so callers cannot break the stack)."""
        return list(self._items)

    def __len__(self):
        return len(self._items)

    def __iter__(self):
        return iter(self._items)

    def __repr__(self):
        return "Stack(%r)" % (self._items,)
