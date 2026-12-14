

from stack import Stack


class UndoRedoManager:
    def __init__(self):
        self.undo_stack = Stack()
        self.redo_stack = Stack()

    def reset(self):
        self.undo_stack.clear()
        self.redo_stack.clear()

    def record(self, snapshot):
        self.undo_stack.push(snapshot)
        self.redo_stack.clear()          # a new move wipes the redo history

    def can_undo(self):
        return not self.undo_stack.is_empty()

    def can_redo(self):
        return not self.redo_stack.is_empty()

    def undo(self, current_snapshot):
        """Return the snapshot to restore; remember `current_snapshot` for Redo."""
        previous = self.undo_stack.pop()
        self.redo_stack.push(current_snapshot)
        return previous

    def redo(self, current_snapshot):
        """Return the snapshot to restore; remember `current_snapshot` for Undo."""
        following = self.redo_stack.pop()
        self.undo_stack.push(current_snapshot)
        return following
