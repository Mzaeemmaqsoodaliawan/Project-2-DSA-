
from stack import Stack
from linked_list import LinkedList


class TableauPile:
    def __init__(self, index):
        self.index = index
        self.hidden = Stack()
        self.visible = LinkedList(key=lambda card: card.id)

    # ---- set-up ----------------------------------------------------------
    def deal_initial(self, cards):
        """Deal the starting cards: all face-down except the last one."""
        self.clear()
        for card in cards[:-1]:
            card.face_up = False
            self.hidden.push(card)
        last = cards[-1]
        last.face_up = True
        self.visible.insert(last)

    def clear(self):
        self.hidden.clear()
        self.visible.clear()

    # ---- reading ---------------------------------------------------------
    def is_empty(self):
        return self.hidden.is_empty() and self.visible.is_empty()

    def size(self):
        return self.hidden.size() + self.visible.size()

    def top_card(self):
        """The card at the bottom of the fan (the one other cards are placed on)."""
        return self.visible.last()

    def all_cards(self):
        """Every card from the first face-down one to the top card."""
        return self.hidden.to_list() + self.visible.traverse()

    # ---- changing --------------------------------------------------------
    def take_run(self, card_id):
        """Detach the face-up run starting at `card_id` and return it."""
        return self.visible.detach_from(card_id)

    def add_run(self, cards):
        """Append a run of face-up cards to the end of this column."""
        for card in cards:
            card.face_up = True
            self.visible.insert(card)

    def auto_flip(self):
        """
        If the face-up run is empty but face-down cards remain, turn the top
        face-down card over.  Returns that card, or None if nothing happened.
        """
        if self.visible.is_empty() and not self.hidden.is_empty():
            card = self.hidden.pop()
            card.face_up = True
            self.visible.insert(card)
            return card
        return None

    def run_is_valid(self):
        """Safety check: the face-up run must alternate colours and descend by 1."""
        cards = self.visible.traverse()
        for upper, lower in zip(cards, cards[1:]):
            if upper.rank != lower.rank + 1 or upper.color == lower.color:
                return False
        return True
