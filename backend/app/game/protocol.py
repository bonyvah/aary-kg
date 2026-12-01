"""The WebSocket protocol, version 1. Every message is a JSON object with `v` (always 1) and `type`.
Keys are camelCase. Spec and examples: docs/protocol.md.

Client -> server messages are parsed with `parse_client`: anything that does not match is rejected.
Server -> client messages are built from the models below, so their shape is fixed in one place.
"""

from typing import Annotated, Any, Literal

from pydantic import Field, TypeAdapter, ValidationError

from app.schemas.base import CamelModel

VERSION = 1
Phase = Literal["lobby", "question", "counts", "leaderboard", "ended"]
Position = Literal[1, 2, 3, 4]


# --- client -> server ---------------------------------------------------------------------------


class _In(CamelModel):
    v: Literal[1]


class Hello(_In):
    """First message of a player: proves who they are with the game-scoped token from /games/join."""

    type: Literal["hello"]
    token: str = Field(max_length=2048)


class Answer(_In):
    type: Literal["answer"]
    position: Position  # the shape tapped: 1 triangle, 2 diamond, 3 circle, 4 square


class Signal(_In):
    """A browser signal. Only a hint for the host's report, never proof."""

    type: Literal["signal"]
    kind: Literal["TAB_BLUR", "WINDOW_BLUR", "FULLSCREEN_EXIT", "PASTE"]


class Pong(_In):
    type: Literal["pong"]
    n: int


class SetCharacter(_In):
    type: Literal["character.set"]
    character: dict[str, Any]  # validated against the fixed lists, not here


class Start(_In):
    type: Literal["start"]


class Next(_In):
    """Host: close the question early, show the leaderboard, go on to the next question or the end."""

    type: Literal["next"]
    # The phase the host was looking at when they pressed the button. If the game has moved on since
    # (a double click, a timer that closed the question first), the press is ignored instead of
    # skipping a screen.
    from_phase: Phase | None = None


class Kick(_In):
    type: Literal["kick"]
    player_id: str = Field(max_length=64)


class End(_In):
    type: Literal["end"]


class Quit(_In):
    """Host: stop the game and keep nothing of it (no record, no report)."""

    type: Literal["quit"]


class Settings(_In):
    """Host, in the lobby: how this game is played. A field left out keeps its value."""

    type: Literal["settings"]
    show_answers: bool | None = None
    scoring: Literal["speed", "flat"] | None = None


Ruling = Literal["kick", "zero", "void_last", "mercy"]


class Rule(_In):
    """Host, on the podium: what to do about a suspected cheater."""

    type: Literal["rule"]
    player_id: str = Field(max_length=64)
    action: Ruling


PlayerMessage = Annotated[Hello | Answer | Signal | Pong | SetCharacter, Field(discriminator="type")]
HostMessage = Annotated[Start | Next | Kick | End | Quit | Rule | Settings, Field(discriminator="type")]

_player = TypeAdapter(PlayerMessage)
_host = TypeAdapter(HostMessage)


def parse_player(data: Any) -> Hello | Answer | Signal | Pong | SetCharacter | None:
    try:
        return _player.validate_python(data)
    except ValidationError:
        return None


def parse_host(data: Any) -> Start | Next | Kick | End | Quit | Rule | Settings | None:
    try:
        return _host.validate_python(data)
    except ValidationError:
        return None


# --- server -> client ---------------------------------------------------------------------------


class _Out(CamelModel):
    v: Literal[1] = 1


class PlayerPublic(CamelModel):
    id: str
    nickname: str
    character: dict[str, str]


class Standing(PlayerPublic):
    score: int
    rank: int


class PlayerQuestion(CamelModel):
    """What a player sees: text and time. No answers, and never the correct one."""

    index: int  # 1-based
    total: int
    text: str
    # The question's image (an id in the bucket), shown with the text on both screens. Left out
    # when the question has none.
    image: str | None = Field(default=None, exclude_if=lambda v: v is None)
    seconds: int
    read_seconds: int  # how long it is read before its answers open: the length of the countdown
    # Which of the four shapes have an answer. A question can have two or three: the rest are not shown.
    positions: list[int] = [1, 2, 3, 4]
    # The four answer texts, only when the host shows them on the players' screens (otherwise the key
    # is not sent at all). Never which one is right.
    answers: list[str] | None = Field(default=None, exclude_if=lambda v: v is None)


class HostQuestion(PlayerQuestion):
    """The host screen also shows the four answer texts (triangle, diamond, circle, square)."""

    answers: list[str]  # pyright: ignore[reportIncompatibleVariableOverride, reportGeneralTypeIssues]


class GameSettings(CamelModel):
    show_answers: bool
    scoring: Literal["speed", "flat"]


class Reveal(CamelModel):
    correct: Position
    points: int


class StateEvent(_Out):
    """Sent to a player right after hello (and so on every reconnect): where the game is now."""

    type: Literal["state"] = "state"
    phase: Phase
    you: Standing
    players: list[PlayerPublic]
    question: PlayerQuestion | None = None
    remaining_ms: int | None = None  # until the question closes, reading time included
    reading_ms: int | None = None  # until the answers open, while the question is being read
    answered: Position | None = None
    reveal: Reveal | None = None
    top: list[Standing] | None = None


class CheaterFlag(CamelModel):
    kind: str
    count: int


class Cheater(CamelModel):
    """A player the server's anti-cheat rules flagged, with the reasons."""

    player_id: str
    nickname: str
    flags: list[CheaterFlag]


class CheatersUpdated(_Out):
    """Host: who is suspected right now (after a question, or after a ruling)."""

    type: Literal["cheaters"] = "cheaters"
    cheaters: list[Cheater]


class HostStateEvent(_Out):
    type: Literal["host.state"] = "host.state"
    game_id: str
    pin: str
    phase: Phase
    settings: GameSettings
    total: int
    players: list[PlayerPublic]
    question: HostQuestion | None = None
    remaining_ms: int | None = None  # until the question closes, reading time included
    reading_ms: int | None = None  # until the answers open, while the question is being read
    answered: int = 0
    counts: list[int] | None = None
    correct: Position | None = None
    standings: list[Standing] | None = None
    cheaters: list[Cheater] | None = None


class SettingsUpdated(_Out):
    type: Literal["settings"] = "settings"
    settings: GameSettings


class LobbyUpdated(_Out):
    type: Literal["lobby.updated"] = "lobby.updated"
    players: list[PlayerPublic]


class QuestionStarted(_Out):
    type: Literal["question.started"] = "question.started"
    question: PlayerQuestion
    reading_ms: int  # the answers open this long after this event: until then, only reading


class HostQuestionStarted(_Out):
    type: Literal["question.started"] = "question.started"
    question: HostQuestion
    reading_ms: int


class AnswerAccepted(_Out):
    type: Literal["answer.accepted"] = "answer.accepted"
    position: Position


class AnswerCount(_Out):
    type: Literal["answer.count"] = "answer.count"
    answered: int
    total: int


class QuestionClosed(_Out):
    type: Literal["question.closed"] = "question.closed"
    reveal: Reveal
    score: int
    rank: int


class HostQuestionClosed(_Out):
    type: Literal["question.closed"] = "question.closed"
    counts: list[int]  # how many tapped triangle, diamond, circle, square
    correct: Position


class Leaderboard(_Out):
    type: Literal["leaderboard"] = "leaderboard"
    top: list[Standing]  # the best five
    you: Standing


class HostLeaderboard(_Out):
    type: Literal["leaderboard"] = "leaderboard"
    standings: list[Standing]


class GameEnded(_Out):
    type: Literal["game.ended"] = "game.ended"
    top: list[Standing]  # the podium: the best three
    you: Standing


class HostGameEnded(_Out):
    type: Literal["game.ended"] = "game.ended"
    game_id: str
    standings: list[Standing]
    cheaters: list[Cheater] = []


class HostAnswer(CamelModel):
    question: str  # id of the question
    position: int  # 1 to 4: the answer the player chose
    correct: bool


class HostAnswersPlayer(PlayerPublic):
    answers: list[HostAnswer]  # only the questions the player answered


class HostAnswersQuestion(CamelModel):
    id: str
    text: str
    answers: list[str]
    correct: int  # 1 to 4: the position of the right answer


class HostAnswers(CamelModel):
    """What the players answered so far, for the host's dialog (GET, not an event). Only questions
    that have closed, and nothing about suspicions: the rulings have their own panel."""

    questions: list[HostAnswersQuestion]
    players: list[HostAnswersPlayer]  # best first


class Ping(_Out):
    type: Literal["ping"] = "ping"
    n: int


class Kicked(_Out):
    type: Literal["kicked"] = "kicked"


class Replaced(_Out):
    """The same player connected somewhere else: this connection is closed."""

    type: Literal["replaced"] = "replaced"


class NextGame(_Out):
    """The host plays another quiz with the same room: the token of this player in the new game."""

    type: Literal["game.next"] = "game.next"
    token: str


class Closed(_Out):
    """The host ended the game before it started, or quit it: there is nothing more to show."""

    type: Literal["game.closed"] = "game.closed"


class ErrorEvent(_Out):
    type: Literal["error"] = "error"
    code: str


def dump(event: _Out) -> dict[str, Any]:
    return event.model_dump(by_alias=True, mode="json")
