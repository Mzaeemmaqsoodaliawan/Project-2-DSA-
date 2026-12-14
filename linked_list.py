


class Node:
   

    def __init__(self, data):
        self.data = data
        self.next = None


class LinkedList:
    def __init__(self, key=None):
        # `key` tells the list how to identify an item (for cards: card.id).
        self._key = key if key is not None else (lambda item: item)
        self.head = None
        self.tail = None
        self._size = 0

    # ---- insert ----------------------------------------------------------
    def insert(self, data, position=None):
        """
        Insert `data` at `position` (0 = front).
        position=None (the default) appends at the end.
        """
        node = Node(data)
        if position is None or position == self._size:      # append at the end
            if self.tail is None:
                self.head = self.tail = node
            else:
                self.tail.next = node
                self.tail = node
        elif position == 0:                                  # new head
            node.next = self.head
            self.head = node
        elif 0 < position < self._size:                      # somewhere inside
            previous = self.head
            for _ in range(position - 1):
                previous = previous.next
            node.next = previous.next
            previous.next = node
        else:
            raise IndexError("insert position out of range")
        self._size += 1

    def extend(self, items):
        """Append several items, keeping their order."""
        for item in items:
            self.insert(item)

    # ---- search ----------------------------------------------------------
    def search(self, key_value):
        """Return the Node whose item has this key, or None."""
        current = self.head
        while current is not None:
            if self._key(current.data) == key_value:
                return current
            current = current.next
        return None

    # ---- delete ----------------------------------------------------------
    def delete(self, key_value):
        """Remove the first node with this key and return its data (None if absent)."""
        previous = None
        current = self.head
        while current is not None:
            if self._key(current.data) == key_value:
                if previous is None:
                    self.head = current.next
                else:
                    previous.next = current.next
                if current is self.tail:
                    self.tail = previous
                self._size -= 1
                return current.data
            previous = current
            current = current.next
        return None

    # ---- traverse --------------------------------------------------------
    def traverse(self):
        """Walk head -> tail and return the items as a Python list."""
        items = []
        current = self.head
        while current is not None:
            items.append(current.data)
            current = current.next
        return items

    def get_from(self, key_value):
        """Items from the node with this key to the end (list is NOT changed)."""
        node = self.search(key_value)
        items = []
        while node is not None:
            items.append(node.data)
            node = node.next
        return items

    def detach_from(self, key_value):
        """
        Cut the chain at the node with this key.
        Returns the cut-off items (that node and everything after it) and
        leaves the front part in the list.  Returns [] if the key is absent.
        """
        previous = None
        current = self.head
        while current is not None and self._key(current.data) != key_value:
            previous = current
            current = current.next
        if current is None:
            return []
        removed = []
        node = current
        while node is not None:
            removed.append(node.data)
            node = node.next
        if previous is None:          # we cut at the head: the list becomes empty
            self.head = None
            self.tail = None
        else:
            previous.next = None
            self.tail = previous
        self._size -= len(removed)
        return removed

    # ---- small helpers ---------------------------------------------------
    def first(self):
        return self.head.data if self.head is not None else None

    def last(self):
        return self.tail.data if self.tail is not None else None

    def is_empty(self):
        return self._size == 0

    def size(self):
        return self._size

    def clear(self):
        self.head = None
        self.tail = None
        self._size = 0

    def __len__(self):
        return self._size

    def __iter__(self):
        return iter(self.traverse())

    def __repr__(self):
        return "LinkedList(%r)" % (self.traverse(),)
