

import random

from card import Card, SUITS


class Deck:
    """A list of cards that can be shuffled and dealt."""

    def __init__(self, cards=None):
        self.cards = []          # <-- the Array/List data structure
        if cards is None:
            self.build()
        else:
            self.cards = list(cards)

    def build(self):
        """Create the ordered standard 52-card deck."""
        self.cards = []
        for suit in SUITS:                 # 4 suits
            for rank in range(1, 14):      # Ace .. King
                self.cards.append(Card(suit, rank))

    def shuffle(self, rng=None):
        rng = rng or random.Random()
        for i in range(len(self.cards) - 1, 0, -1):
            j = rng.randint(0, i)
            self.cards[i], self.cards[j] = self.cards[j], self.cards[i]

    def deal_card(self):
        """Remove and return one card from the deck."""
        if not self.cards:
            raise IndexError("The deck is empty")
        return self.cards.pop()

    def size(self):
        return len(self.cards)

    def is_empty(self):
        return len(self.cards) == 0

    def order(self):
        """List of card ids in the current deck order (used for Restart)."""
        return [card.id for card in self.cards]

    @classmethod
    def from_order(cls, ids):
        """Rebuild a fresh deck in exactly the given order."""
        return cls([Card.from_id(card_id) for card_id in ids])
