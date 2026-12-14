

SUITS = ("hearts", "diamonds", "clubs", "spades")

SUIT_SYMBOLS = {"hearts": "♥", "diamonds": "♦", "clubs": "♣", "spades": "♠"}
SUIT_LETTERS = {"hearts": "H", "diamonds": "D", "clubs": "C", "spades": "S"}
LETTER_TO_SUIT = {letter: suit for suit, letter in SUIT_LETTERS.items()}

RANK_LABELS = {1: "A", 11: "J", 12: "Q", 13: "K"}


class Card:
    """One playing card."""

    __slots__ = ("suit", "rank", "face_up")

    def __init__(self, suit, rank, face_up=False):
        if suit not in SUITS:
            raise ValueError("Unknown suit: %r" % (suit,))
        if not isinstance(rank, int) or not 1 <= rank <= 13:
            raise ValueError("Rank must be an integer from 1 to 13, got %r" % (rank,))
        self.suit = suit
        self.rank = rank
        self.face_up = face_up

    # ---- identity -------------------------------------------------------
    @property
    def id(self):
        """Unique id, e.g. 'H1' or 'S13'."""
        return "%s%d" % (SUIT_LETTERS[self.suit], self.rank)

    @classmethod
    def from_id(cls, card_id, face_up=False):
        """Build a card from an id string such as 'D12'."""
        suit = LETTER_TO_SUIT[card_id[0]]
        return cls(suit, int(card_id[1:]), face_up)

    # ---- appearance -----------------------------------------------------
    @property
    def color(self):
        """'red' for hearts/diamonds, 'black' for clubs/spades."""
        return "red" if self.suit in ("hearts", "diamonds") else "black"

    @property
    def label(self):
        """A, 2..10, J, Q or K."""
        return RANK_LABELS.get(self.rank, str(self.rank))

    @property
    def symbol(self):
        return SUIT_SYMBOLS[self.suit]

    @property
    def name(self):
        """Human readable short name such as '7♥'."""
        return self.label + self.symbol

    # ---- orientation ----------------------------------------------------
    def flip(self):
        self.face_up = not self.face_up

    # ---- serialisation --------------------------------------------------
    def to_dict(self):
        """
        Data sent to the browser.
        A face-down card reveals NOTHING (no id, suit or rank), so the
        player cannot peek at hidden cards by reading the network traffic.
        """
        if not self.face_up:
            return {"face_up": False}
        return {
            "id": self.id,
            "suit": self.suit,
            "rank": self.rank,
            "label": self.label,
            "symbol": self.symbol,
            "color": self.color,
            "face_up": True,
        }

    def __repr__(self):
        return "Card(%s%s)" % (self.label, SUIT_LETTERS[self.suit])
