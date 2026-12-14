

class Queue:
    def __init__(self):
        self._items = []
        self._head = 0       # index of the front element

    def enqueue(self, item):
        """Add an item at the back."""
        self._items.append(item)

    def dequeue(self):
        """Remove and return the front item.  Raises IndexError when empty."""
        if self.is_empty():
            raise IndexError("dequeue from an empty queue")
        item = self._items[self._head]
        self._items[self._head] = None
        self._head += 1
        # Throw away the dead space at the front once it gets large.
        if self._head > 32 and self._head * 2 > len(self._items):
            self._items = self._items[self._head:]
            self._head = 0
        return item

    def peek(self):
        """Return the front item without removing it (None when empty)."""
        if self.is_empty():
            return None
        return self._items[self._head]

    def is_empty(self):
        return self.size() == 0

    def size(self):
        return len(self._items) - self._head

    def clear(self):
        self._items = []
        self._head = 0

    def to_list(self):
        """Items from front to back (a copy)."""
        return self._items[self._head:]

    def __len__(self):
        return self.size()

    def __iter__(self):
        return iter(self.to_list())

    def __repr__(self):
        return "Queue(%r)" % (self.to_list(),)
