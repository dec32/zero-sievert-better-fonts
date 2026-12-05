"""Compile ASCII language-ID regular expressions into small runtime DFA tables.

Search semantics; supports anchors, literals, ., classes/ranges, groups, alternation,
and ?/*/+. Lookarounds, flags, backreferences and counted repeats are rejected.
"""
from __future__ import annotations

import re

ALPHABET = frozenset(range(128))


class Parser:
    def __init__(self, pattern: str):
        try:
            re.compile(pattern, flags=re.ASCII)  # Validate before our subset check.
        except re.error as error:
            raise ValueError("Invalid language expression: " + str(error)) from error
        self.text, self.pos = pattern, 0

    def take(self) -> str:
        if self.pos == len(self.text):
            raise ValueError("Unexpected end of language expression")
        value = self.text[self.pos]
        self.pos += 1
        return value

    def peek(self) -> str:
        return self.text[self.pos:self.pos + 1]

    def expression(self):
        branches = [self.sequence()]
        while self.peek() == "|":
            self.take()
            branches.append(self.sequence())
        return ("alt", branches)

    def sequence(self):
        nodes = []
        while self.peek() and self.peek() not in ")|":
            atom = self.atom()
            if self.peek() and self.peek() in "?*+":
                atom = (self.take(), atom)
            nodes.append(atom)
        return ("seq", nodes)

    def escaped(self):
        ch = self.take()
        if ord(ch) >= 128:
            raise ValueError("Language expressions currently support ASCII only")
        groups = {
            "d": set(range(48, 58)),
            "w": {ord(c) for c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"},
            "s": {9, 10, 11, 12, 13, 32},
        }
        if ch.lower() in groups:
            values = groups[ch.lower()]
            return frozenset(ALPHABET - values if ch.isupper() else values)
        if ch in "tnr":
            return frozenset({{"t": 9, "n": 10, "r": 13}[ch]})
        if ch.isalnum():
            raise ValueError("Unsupported language regex escape: \\" + ch)
        return frozenset({ord(ch)})

    def atom(self):
        ch = self.take()
        if ch == "(":
            if self.text.startswith("?:", self.pos):
                self.pos += 2
            elif self.peek() == "?":
                raise ValueError("Language regex flags and lookarounds are unsupported")
            node = self.expression()
            if self.take() != ")":
                raise ValueError("Unclosed language regex group")
            return node
        if ch == "[":
            negate = self.peek() == "^"
            if negate:
                self.take()
            values = set()
            while self.peek() != "]":
                item = self.class_item()
                if self.peek() == "-" and self.text[self.pos + 1:self.pos + 2] != "]":
                    self.take()
                    end = self.class_item()
                    if len(item) != 1 or len(end) != 1 or min(item) > min(end):
                        raise ValueError("Invalid language regex range")
                    item = range(min(item), min(end) + 1)
                values.update(item)
            self.take()
            values = ALPHABET - values if negate else values
            return ("chars", frozenset(values))
        if ch == ".":
            return ("chars", ALPHABET - {10})
        if ch == "\\":
            return ("chars", self.escaped())
        if ch in "^$":
            return ("anchor", ch)
        if ch in "{}*+?]" or ord(ch) >= 128:
            raise ValueError("Unsupported language regex token: " + ch)
        return ("chars", frozenset({ord(ch)}))

    def class_item(self):
        ch = self.take()
        if ord(ch) >= 128:
            raise ValueError("Language expressions currently support ASCII only")
        return self.escaped() if ch == "\\" else frozenset({ord(ch)})


def compile_matcher(pattern: str) -> dict:
    if not isinstance(pattern, str) or not pattern or len(pattern) > 256:
        raise ValueError("Language expression must contain 1..256 characters")
    parser = Parser(pattern)
    tree = parser.expression()
    if parser.pos != len(parser.text):
        raise ValueError("Unexpected language regex group boundary")
    edges = []

    def state():
        if len(edges) >= 256:
            raise ValueError("Language regex exceeds the NFA state limit")
        edges.append([])
        return len(edges) - 1

    def emit(node, start, end):
        kind, value = node
        if kind == "chars":
            edges[start].append((value, end))
        elif kind == "anchor":
            edges[start].append((value, end))
        elif kind == "seq":
            cursor = start
            for child in value:
                following = state()
                emit(child, cursor, following)
                cursor = following
            edges[cursor].append((None, end))
        elif kind == "alt":
            for child in value:
                emit(child, start, end)
        else:
            left, right = state(), state()
            edges[start].append((None, left))
            emit(value, left, right)
            edges[right].append((None, end))
            if kind in "?*":
                edges[start].append((None, end))
            if kind in "*+":
                edges[right].append((None, left))

    start, end = state(), state()
    left, right = state(), state()
    edges[start].extend([(ALPHABET, start), (None, left)])
    emit(tree, left, right)
    edges[right].append((None, end))
    edges[end].append((ALPHABET, end))

    def closure(seed, beginning=False, ending=False):
        found, stack = set(seed), list(seed)
        while stack:
            for chars, target in edges[stack.pop()]:
                if (chars is None or chars == "^" and beginning or chars == "$" and ending) and target not in found:
                    found.add(target)
                    stack.append(target)
        return frozenset(found)

    def consume(current, codepoint):
        return {target for source in current for chars, target in edges[source]
                if isinstance(chars, frozenset) and codepoint in chars}

    # Keep the initial position distinct even if an expression loops to the same
    # subset. Assertions are zero-width and retain their position within branches.
    first = (closure({start}, beginning=True), frozenset(), True)
    states, indices, transitions, accept = [first], {first: 0}, [], []
    for current, terminal, beginning in states:
        if len(states) > 512:
            raise ValueError("Language regex exceeds the DFA state limit")
        row = []
        for codepoint in range(128):
            normal = closure(consume(current, codepoint))
            # Like Python's $, also permit the position before a final newline.
            # This branch can accept now but never consumes another character.
            trailing = (closure(consume(closure(current, beginning, True), codepoint), ending=True)
                        if codepoint == 10 else frozenset())
            target = (normal, trailing, False)
            if target not in indices:
                indices[target] = len(states)
                states.append(target)
            destination = indices[target]
            if row and row[-1][1] + 1 == codepoint and row[-1][2] == destination:
                row[-1][1] = codepoint
            else:
                row.append([codepoint, codepoint, destination])
        transitions.append(row)
        accept.append(end in closure(current, beginning, True) or end in terminal)
    literal = re.fullmatch(r"\^([A-Za-z0-9_-]+)\$", pattern)
    exact = literal[1] if literal else ""
    return {"exact": exact, "accept": accept, "transitions": transitions}


def advance(machine: dict, state: int, character: int) -> int:
    return next((target for lo, hi, target in machine["transitions"][state]
                 if lo <= character <= hi), -1)


def matches(machine: dict, value: str) -> bool:
    state = 0
    for character in value:
        state = advance(machine, state, ord(character))
        if state < 0:
            return False
    return machine["accept"][state]


def select_rule(machines: dict, language_id: str) -> str | None:
    """Resolve an actual ID; hypothetical intersections do not reject rules."""
    hits = [key for key, machine in machines.items() if matches(machine, language_id)]
    exact = [key for key in hits if machines[key]["exact"] == language_id]
    if len(exact or hits) > 1:
        raise ValueError(f"Ambiguous font rules for language {language_id!r}: {hits!r}")
    return next(iter(exact or hits), None)


def font_declaration(entry: dict) -> dict:
    if not isinstance(entry, dict) or set(entry) - {"family", "weight", "style", "metrics"}:
        raise ValueError("Language rules accept font fields and metrics only")
    return {key: value for key, value in entry.items() if key in {"family", "weight", "style"}}


def resolve_rule(declarations: dict, language_id: str) -> tuple[str, dict]:
    if not isinstance(language_id, str) or not language_id:
        raise ValueError("Language ID must be a nonempty string")
    machines = {key: compile_matcher(key) for key in declarations}
    key = select_rule(machines, language_id)
    if key is None:
        raise ValueError("Expected one font rule for language: " + language_id)
    return key, declarations[key]
