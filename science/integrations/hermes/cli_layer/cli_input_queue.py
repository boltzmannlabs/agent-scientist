"""Stable identities for pending CLI input; dequeuing revokes editing authority."""

from collections import deque
from queue import Queue
from typing import NamedTuple


class PendingEntry(NamedTuple):
    id: int | str
    value: object


def editable_text(value) -> str | None:
    from cli import _VoiceInputMessage
    from tools.process_registry_notifications import TimelineNotification

    if isinstance(value, TimelineNotification):
        return None
    if isinstance(value, _VoiceInputMessage):
        return value.text
    if isinstance(value, str):
        return value
    if isinstance(value, tuple) and value and isinstance(value[0], str):
        return value[0]
    return None


def replace_text(value, text: str):
    from cli import _VoiceInputMessage

    if editable_text(value) is None:
        raise ValueError("This queue entry is a notification, not an editable message.")
    if isinstance(value, _VoiceInputMessage):
        return _VoiceInputMessage(text)
    if isinstance(value, tuple):
        return (text, *value[1:])
    return text


class PendingInputQueue(Queue):
    def _init(self, maxsize):
        super()._init(maxsize)
        self._entry_ids = deque()
        self._next_id = 0

    def _put(self, item):
        super()._put(item)
        self._next_id += 1
        self._entry_ids.append(self._next_id)

    def _put_front(self, item):
        # Gateway adoption prepends a turn that the owner is already running.
        self.queue.appendleft(item)
        self._next_id += 1
        self._entry_ids.appendleft(self._next_id)

    def _get(self):
        value = super()._get()
        self._entry_ids.popleft()
        return value

    def snapshot(self) -> list[PendingEntry]:
        with self.mutex:
            return [PendingEntry(key, value) for key, value in zip(self._entry_ids, self.queue)]

    def _changed(self):
        self.unfinished_tasks = len(self.queue)
        if self.queue:
            self.not_empty.notify_all()
        self.not_full.notify_all()

    def mutate(self, mutate):
        with self.mutex:
            before = list(self.queue)
            after = list(mutate(list(before)))
            if after != before:
                self.queue.clear()
                self._entry_ids.clear()
                for value in after:
                    self._put(value)
                self._changed()
            return before, after

    def change(self, entry_id: int, expected, text: str | None):
        with self.mutex:
            try:
                index = self._entry_ids.index(entry_id)
            except ValueError:
                raise ValueError("This message has already started or left the queue. It was not changed.") from None
            value = self.queue[index]
            if value is not expected:
                raise ValueError("This message changed. Reopen it before editing again.")
            if editable_text(value) is None:
                raise ValueError("This queue entry cannot be edited or deleted here.")
            if text is None:
                del self.queue[index]
                del self._entry_ids[index]
            else:
                if not text.strip():
                    raise ValueError("A queued message cannot be empty. Use Delete to remove it.")
                self.queue[index] = replace_text(value, text)
            self._changed()
