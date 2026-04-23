"""
Tracing utils
"""

from __future__ import annotations

from collections.abc import Callable
from collections.abc import Sequence
from typing import Any


_Writer = Callable[[str], object]
_Processor = Callable[[tuple[str, ...], tuple[Any, ...]], object]


class TagTracer:
    def __init__(self) -> None:
        self._tags2proc: dict[tuple[str, ...], _Processor] = {}
        self._writer: _Writer | None = None
        self.indent = 0
        self._stats: dict[tuple[str, ...], int] = {}
        self._stats_enabled: bool = False
        self._history: list[tuple[tuple[str, ...], str]] = []
        self._history_size: int = 0
        self.tag_separator: str = ":"

    def get(self, name: str) -> TagTracerSub:
        return TagTracerSub(self, (name,))

    def _format_tags(self, tags: Sequence[str]) -> str:
        """Format a sequence of tags into a display string.

        Uses the configured tag_separator to join tag components.
        """
        return self.tag_separator.join(tags)

    def _format_message(self, tags: Sequence[str], args: Sequence[object]) -> str:
        if isinstance(args[-1], dict):
            extra = args[-1]
            args = args[:-1]
        else:
            extra = {}

        content = " ".join(map(str, args))
        indent = "  " * self.indent

        lines = [f"{indent}{content} [{self._format_tags(tags)}]\n"]

        for name, value in extra.items():
            lines.append(f"{indent}    {name}: {value}\n")

        return "".join(lines)

    def _processmessage(self, tags: tuple[str, ...], args: tuple[object, ...]) -> None:
        if self._stats_enabled:
            self._stats[tags] = self._stats.get(tags, 0) + 1
        if self._writer is not None and args:
            self._writer(self._format_message(tags, args))
        if self._history_size > 0 and args:
            formatted = self._format_message(tags, args)
            self._history.append((tags, formatted))
            if len(self._history) > self._history_size:
                self._history = self._history[-self._history_size :]
        if processor := self._tags2proc.get(tags):
            processor(tags, args)

    def setwriter(self, writer: _Writer | None) -> None:
        self._writer = writer

    def set_tag_separator(self, separator: str) -> None:
        """Set the separator used when formatting tags in trace output.

        The default separator is ``"."``. The separator is only used
        for display formatting; processor tag matching is unaffected.
        """
        if not separator:
            raise ValueError("tag separator must be a non-empty string")
        self.tag_separator = separator

    def setprocessor(self, tags: str | tuple[str, ...], processor: _Processor) -> None:
        if isinstance(tags, str):
            tags = tuple(tags.split(":"))
        else:
            assert isinstance(tags, tuple)
        self._tags2proc[tags] = processor

    def enable_stats(self) -> None:
        """Enable statistics collection for trace messages."""
        self._stats_enabled = True

    def disable_stats(self) -> None:
        """Disable statistics collection for trace messages."""
        self._stats_enabled = False

    def get_stats(self) -> dict[tuple[str, ...], int]:
        """Return a copy of the current message statistics.

        Returns a dict mapping tag tuples to the number of times
        a message with those tags was processed.
        """
        return dict(self._stats)

    def reset_stats(self) -> None:
        """Reset all collected statistics."""
        self._stats.clear()

    def set_history_size(self, size: int) -> None:
        """Set the maximum number of trace messages to keep in history.

        A size of 0 disables history collection. When the buffer is full,
        the oldest messages are discarded.
        """
        if size < 0:
            raise ValueError("history size must be non-negative")
        self._history_size = size
        if size == 0:
            self._history.clear()
        elif len(self._history) > size:
            self._history = self._history[-size:]

    def get_history(
        self, tags: tuple[str, ...] | None = None
    ) -> list[tuple[tuple[str, ...], str]]:
        """Return the trace message history.

        If tags is given, only return messages matching those exact tags.
        Each entry is a tuple of (tags, formatted_message).
        """
        if tags is None:
            return list(self._history)
        return [(t, msg) for t, msg in self._history if t == tags]

    def clear_history(self) -> None:
        """Clear the trace message history buffer."""
        self._history.clear()


class TagTracerSub:
    def __init__(self, root: TagTracer, tags: tuple[str, ...]) -> None:
        self.root = root
        self.tags = tags

    def __call__(self, *args: object) -> None:
        self.root._processmessage(self.tags, args)

    def get(self, name: str) -> TagTracerSub:
        return self.__class__(self.root, self.tags + (name,))
