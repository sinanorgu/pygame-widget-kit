"""A text editing transaction usable by a future on-screen keyboard."""


__all__ = ["TextEditSession"]


class TextEditSession:
    def __init__(self, target):
        self.target = target
        self._snapshot = target._snapshot_state()
        self._undo = list(target._undo_stack)
        self._redo = list(target._redo_stack)

    @property
    def active(self):
        target = self.target
        return (target.edit_session is self and target.visible and target.enabled
                and (target.ui_manager is None or target.ui_manager._is_available(target)))

    def insert_text(self, text):
        if not self.active:
            return False
        self.target.insert_text(text)
        return True

    def backspace(self):
        if not self.active:
            return False
        if self.target.has_selection():
            self.target.delete_selection()
        else:
            self.target._delete_prev_char()
        return True

    def commit(self):
        if not self.active:
            return False
        self.target.end_edit(commit=True)
        return True

    def cancel(self):
        if not self.active:
            return False
        self.target.end_edit(commit=False)
        return True

    def _finish(self, commit):
        if not commit:
            self.target._restore_state(self._snapshot)
            self.target._undo_stack = self._undo
            self.target._redo_stack = self._redo
        self.target.edit_session = None
        self.target.editing = False
